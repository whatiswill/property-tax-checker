"""Build the checker's data files from parcel rows saved by fetch_parcels.py.

Reads raw/<county>.jsonl, keeps houses and townhomes, checks that the county
publishes enough of what the comparison needs (size and year built), and writes
site/data/<county>/<city>.json plus site/data/index.json. The page downloads only
the city a visitor picks. No owner names are written.

    python build_data.py --raw raw --out site/data
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

# Field names from the Minnesota parcel data standard used by the metro dataset.
FIELDS = {
    "pin": "COUNTY_PIN",
    "num": "ANUMBER",
    "pre": "ST_PRE_DIR",
    "street": "ST_NAME",
    "suffix": "ST_POS_TYP",
    "city": "CTU_NAME",
    "post": "POSTCOMM",
    "county": "CO_NAME",
    "emv": "EMV_TOTAL",
    "tax": "TOTAL_TAX",
    "sqft": "FIN_SQ_FT",
    "year": "YEAR_BUILT",
    "use": "USECLASS1",
    "dwell": "DWELL_TYPE",
    "sale_date": "SALE_DATE",
    "sale_value": "SALE_VALUE",
    "homestead": "HOMESTEAD",
    "lat": "LAT",
    "lon": "LON",
}

# Houses and townhomes only; apartments, farms and commercial land use other rules.
RES_USE = re.compile(r"res|condo|town|^1\d\d\b", re.I)  # some counties publish class codes (100 = residential)
SKIP_USE = re.compile(r"apart|commercial|industrial|agri|vacant|exempt", re.I)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def to_int(value) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def sale_iso(value) -> str:
    """Sale dates come as 'YYYY-MM-DD', 'YYYYMMDD' or a datetime string."""
    if isinstance(value, (int, float)) and value > 1e11:  # ArcGIS dates are epoch milliseconds
        from datetime import datetime, timezone
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc).date().isoformat()
    text = str(value or "").strip()
    m = re.match(r"(\d{4})-?(\d{2})-?(\d{2})", text)
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else ""


def clean_home(r: dict) -> dict | None:
    """One parcel row (standard field names) -> a home record, or None if it isn't a usable house."""
    use = str(r.get("use") or "")
    if not RES_USE.search(use) or SKIP_USE.search(use):
        return None
    emv, sqft, num = to_int(r.get("emv")), to_int(r.get("sqft")), to_int(r.get("num"))
    if emv < 20_000 or not num or not r.get("street"):
        return None
    street = " ".join(str(r[p]).strip() for p in ("pre", "street", "suffix") if r.get(p) and str(r[p]).strip())
    return {
        "pin": str(r.get("pin") or ""),
        "addr": f"{num} {street}".upper(),
        "city": str(r.get("city") or r.get("post") or "").strip().title(),
        "sqft": sqft,
        "year": to_int(r.get("year")),
        "emv": emv,
        "tax": to_int(r.get("tax")),
        "type": str(r.get("dwell") or "").strip().lower()[:24],
        "sale": sale_iso(r.get("sale_date")),
        "price": to_int(r.get("sale_value")),
        "lat": round(float(r.get("lat") or 0), 4),
        "lon": round(float(r.get("lon") or 0), 4),
    }


def read_jsonl(path: Path) -> list[dict]:
    """Rows written by fetch_parcels.py use the state standard's field names."""
    std = {v: k for k, v in FIELDS.items()}
    homes = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        raw = json.loads(line)
        h = clean_home({std[k]: v for k, v in raw.items() if k in std})
        if h:
            homes.append(h)
    return homes


def raw_report(path: Path) -> dict:
    """What a county's raw rows look like, to explain why it was skipped."""
    from collections import Counter
    n = 0
    use: Counter = Counter()
    have: Counter = Counter()
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        n += 1
        use[str(r.get("USECLASS1") or "")[:40]] += 1
        for k in ("EMV_TOTAL", "ANUMBER", "ST_NAME", "FIN_SQ_FT", "YEAR_BUILT", "SALE_VALUE", "CTU_NAME", "POSTCOMM", "LAT"):
            if r.get(k) not in (None, "", 0, "0"):
                have[k] += 1
    return {"rows": n, "useclass_top": use.most_common(8), "filled": {k: round(v / (n or 1), 2) for k, v in have.items()}}


def quality(homes: list[dict]) -> dict:
    """Share of houses with the numbers the comparison needs."""
    n = len(homes) or 1
    return {
        "homes": len(homes),
        "with_size": round(sum(1 for h in homes if h["sqft"] >= 300 and h["year"] > 1800) / n, 3),
        "with_sale": round(sum(1 for h in homes if h["price"] > 0 and h["sale"]) / n, 3),
    }


ROW = ["pin", "addr", "sqft", "year", "emv", "tax", "type", "sale", "price", "lat", "lon"]


def write_county(homes: list[dict], out: Path) -> list[dict]:
    """One file per city for homes that have size and age; returns the city list."""
    out.mkdir(parents=True, exist_ok=True)
    by_city: dict[str, list[dict]] = {}
    for h in homes:
        if h["sqft"] >= 300 and h["year"] > 1800 and h["city"]:
            by_city.setdefault(h["city"], []).append(h)
    cities = []
    for city, rows in sorted(by_city.items()):
        rows.sort(key=lambda h: h["addr"])
        (out / f"{slug(city)}.json").write_text(json.dumps([[h[k] for k in ROW] for h in rows], separators=(",", ":")))
        cities.append({"name": city, "file": f"{slug(city)}.json", "homes": len(rows)})
    return cities


FIND_BUCKETS = 1000  # address finder: one small file per (house number % 1000)


def write_finder(out: Path, index: dict) -> int:
    """Address finder for the site's single search box.

    Reads the published city files and writes out/find/<house number % 1000>.json as
    {"k": ["<county slug>/<city file>|<City>|<County>", ...], "r": [[address, k index], ...]}.
    The page fetches one bucket once the visitor has typed a house number.
    """
    buckets: dict[int, dict] = {}
    for county in index["counties"]:
        for city in county["cities"]:
            path = out / county["slug"] / city["file"]
            if not path.exists():
                continue
            key = f"{county['slug']}/{city['file']}|{city['name']}|{county['name']}"
            for row in json.loads(path.read_text()):
                addr = row[1]
                digits = addr.split(" ", 1)[0]
                digits = "".join(ch for ch in digits if ch.isdigit())
                if not digits:
                    continue
                b = buckets.setdefault(int(digits) % FIND_BUCKETS, {"k": [], "ki": {}, "r": []})
                if key not in b["ki"]:
                    b["ki"][key] = len(b["k"])
                    b["k"].append(key)
                b["r"].append([addr, b["ki"][key]])
    find = out / "find"
    find.mkdir(parents=True, exist_ok=True)
    for old in find.glob("*.json"):
        old.unlink()
    for n, b in buckets.items():
        b["r"].sort()
        (find / f"{n}.json").write_text(json.dumps({"k": b["k"], "r": b["r"]}, separators=(",", ":")))
    return sum(len(b["r"]) for b in buckets.values())


MIN_WITH_SIZE = 0.6  # publish a county only if most houses have size and year built


def build(raw: Path, out: Path) -> dict:
    index = {"built": date.today().isoformat(), "fields": ROW, "counties": [], "skipped": []}
    report_path = Path("data_report.json")
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    for path in sorted(raw.glob("*.jsonl")):
        homes = read_jsonl(path)
        q = quality(homes)
        report[path.stem] = {**raw_report(path), **q}
        name = path.stem.replace("-", " ").title()
        if q["homes"] < 500 or q["with_size"] < MIN_WITH_SIZE:
            index["skipped"].append({"name": name, **q})
            print(f"skip {name}: {q}")
            continue
        cities = write_county(homes, out / path.stem)
        if not cities:
            index["skipped"].append({"name": name, **q})
            continue
        index["counties"].append({"name": name, "slug": path.stem, "cities": cities, **q})
        print(f"ok   {name}: {q}, {len(cities)} cities")
    # A run over only some counties keeps the others it published before.
    out.mkdir(parents=True, exist_ok=True)
    done = {p.stem for p in raw.glob("*.jsonl")}
    old = out / "index.json"
    if old.exists():
        prev = json.loads(old.read_text())
        index["counties"] += [c for c in prev.get("counties", []) if c["slug"] not in done]
        index["skipped"] += [c for c in prev.get("skipped", [])
                             if c["name"].lower().replace(" ", "-") not in done]
        index["counties"].sort(key=lambda c: c["name"])
    index["find_buckets"] = FIND_BUCKETS
    old.write_text(json.dumps(index, indent=1))
    write_finder(out, index)
    report_path.write_text(json.dumps(report, indent=1, sort_keys=True))
    return index


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=Path("raw"))
    ap.add_argument("--out", type=Path, default=Path("site/data"))
    args = ap.parse_args()
    index = build(args.raw, args.out)
    print(f"{len(index['counties'])} counties published, {len(index['skipped'])} skipped")


if __name__ == "__main__":
    main()
