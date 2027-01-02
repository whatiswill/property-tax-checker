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

import tax_rates

# Field names from the Minnesota parcel data standard used by the metro dataset.
FIELDS = {
    "pin": "COUNTY_PIN",
    "num": "ANUMBER",
    "pre": "ST_PRE_DIR",
    "street": "ST_NAME",
    "suffix": "ST_POS_TYP",
    "post_dir": "ST_POS_DIR",
    "city": "CTU_NAME",
    "post": "POSTCOMM",
    "zip": "ZIP",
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
    "full": "ADDR_FULL",
    "lat": "LAT",
    "lon": "LON",
    "vy": "VALUE_YEAR",  # assessment year the value is for (January 1 or 2 of that year), where the source says
    "land": "EMV_LAND",  # the land part of EMV_TOTAL, where the source splits land from building
    "acres": "ACRES",  # lot size in acres, where the source gives it
    "cond": "COND_SCALE",  # condition, 1 (very poor) to 7 (excellent): fetch_parcels.cond_num
    "grade": "GRADE_SCALE",  # build quality, 3 per letter (E=3 ... A=15): fetch_parcels.grade_num
    "eff": "EFF_YEAR",  # effective year: the later of year built and the county's remodel or effective year
}

# Houses and townhomes only; apartments, farms and commercial land use other rules.
RES_USE = re.compile(r"res|condo|town|^1\d\d\b", re.I)  # some counties publish class codes (100 = residential)
SKIP_USE = re.compile(r"apart|commercial|industrial|agri|vacant|exempt", re.I)


# Some counties publish no city names, only ZIP codes. A visitor then picks their ZIP,
# shown with its post office name where we know it (St. Louis County's are listed here).
ZIP_NAMES = {
    "55602": "Brimson", "55616": "Two Harbors", "55702": "Alborn", "55703": "Angora", "55705": "Aurora",
    "55706": "Babbitt", "55708": "Biwabik", "55710": "Britt", "55711": "Brookston", "55713": "Buhl",
    "55717": "Canyon", "55719": "Chisholm", "55720": "Cloquet", "55723": "Cook", "55724": "Cotton",
    "55725": "Crane Lake", "55731": "Ely", "55732": "Embarrass", "55733": "Esko", "55734": "Eveleth",
    "55736": "Floodwood", "55738": "Forbes", "55741": "Gilbert", "55746": "Hibbing", "55750": "Hoyt Lakes",
    "55751": "Iron", "55758": "Kinney", "55763": "Makinen", "55765": "Meadowlands", "55768": "Mountain Iron",
    "55771": "Orr", "55779": "Saginaw", "55782": "Soudan", "55790": "Tower", "55792": "Virginia",
    "55802": "Duluth", "55803": "Duluth", "55804": "Duluth", "55805": "Duluth", "55806": "Duluth",
    "55807": "Duluth", "55808": "Duluth", "55810": "Duluth / Proctor", "55811": "Duluth / Hermantown",
    # Fairfield County, Ohio
    "43130": "Lancaster", "43147": "Pickerington", "43110": "Canal Winchester", "43112": "Carroll", "43105": "Baltimore",
    "43046": "Millersport", "43107": "Bremen", "43148": "Pleasantville", "43154": "Stoutsville", "43155": "Sugar Grove",
    "43157": "Thurston", "43102": "Amanda", "43136": "Lithopolis", "43150": "Rushville", "43068": "Reynoldsburg",
    "43062": "Pataskala", "43076": "Thornville", "43113": "Circleville", "43138": "Logan",
    "55812": "Duluth", "55781": "Side Lake", "55796": "Winton", "55798": "Wright", "56669": "Kabetogama",
}


def zip_area(value) -> str:
    """'55811-1234' or 55811 -> 'Duluth / Hermantown (55811)'; unknown ZIPs -> 'ZIP 55xxx'; junk -> ''."""
    m = re.match(r"\s*(\d{5})", str(value if value is not None else ""))
    if not m or m.group(1) == "00000":
        return ""
    z = m.group(1)
    return f"{ZIP_NAMES[z]} ({z})" if z in ZIP_NAMES else f"ZIP {z}"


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


def acres_of(value) -> float:
    try:
        a = float(value or 0)
    except (TypeError, ValueError):
        return 0
    return 0 if not 0 < a < 100_000 else round(a, 4) if a < 1 else round(a, 2)


def clean_home(r: dict) -> dict | None:
    """One parcel row (standard field names) -> a home record, or None if it isn't a usable house."""
    use = str(r.get("use") or "")
    if not RES_USE.search(use) or SKIP_USE.search(use):
        return None
    emv, sqft, num = to_int(r.get("emv")), to_int(r.get("sqft")), to_int(r.get("num"))
    if emv < 20_000 or not num or not r.get("street"):
        return None
    street = " ".join(str(r[p]).strip() for p in ("pre", "street", "suffix", "post_dir") if r.get(p) and str(r[p]).strip())
    full = re.match(r"\s*(\d+)\s+(\S.*)", str(r.get("full") or ""))
    if full and int(full.group(1)) == num:
        street = " ".join(full.group(2).split())
    sub = ""
    hy = re.match(r"\s*(\d+)(-\d+)\s+(\S.*)", str(r.get("full") or ""))  # Queens: "83-28 268 ST"
    if hy and int(hy.group(1)) == num:
        sub, street = hy.group(2), " ".join(hy.group(3).split())
    return {
        "pin": str(r.get("pin") or ""),
        "addr": f"{num}{sub} {street}".upper(),
        "city": re.sub(r"\bMc([a-z])", lambda m: "Mc" + m.group(1).upper(), str(r.get("city") or r.get("post") or "").strip().title()) or zip_area(r.get("zip")),
        "sqft": sqft,
        "year": to_int(r.get("year")),
        "emv": emv,
        "tax": to_int(r.get("tax")),
        "type": str(r.get("dwell") or "").strip().lower()[:24],
        "sale": sale_iso(r.get("sale_date")),
        "price": to_int(r.get("sale_value")),
        "lat": round(float(r.get("lat") or 0), 4),
        "lon": round(float(r.get("lon") or 0), 4),
        "vy": to_int(r.get("vy")),
        # Land value only where it is a real part of the total; lot size to 0.01 acre (0.0001 under one acre).
        "land": land if 0 < (land := to_int(r.get("land"))) < emv else 0,
        "acres": acres_of(r.get("acres")),
        "cond": c if 1 <= (c := to_int(r.get("cond"))) <= 7 else 0,
        "grade": g if 1 <= (g := to_int(r.get("grade"))) <= 21 else 0,
        # Only kept where it is later than the year built (a remodel); otherwise the year built already says it.
        "eff": e if 1800 < (e := to_int(r.get("eff"))) <= date.today().year + 1 and e > to_int(r.get("year")) else 0,
    }


STREET_WORDS = {
    "AVENUE": "AVE", "AV": "AVE", "STREET": "ST", "STR": "ST", "DRIVE": "DR", "LANE": "LN", "ROAD": "RD",
    "COURT": "CT", "CIRCLE": "CIR", "PLACE": "PL", "BOULEVARD": "BLVD", "PARKWAY": "PKWY", "TERRACE": "TER",
    "TRAIL": "TRL", "HIGHWAY": "HWY", "NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W",
    "NORTHEAST": "NE", "NORTHWEST": "NW", "SOUTHEAST": "SE", "SOUTHWEST": "SW",
}


def addr_key(text) -> str:
    """'3194 11th Avenue S' and '3194 11 AVE S' -> the same key, so two sources can be matched."""
    words = re.sub(r"[^A-Z0-9 ]", " ", str(text or "").upper()).split()
    if not words or not words[0].isdigit():
        return ""
    words = [re.sub(r"^(\d+)(ST|ND|RD|TH)$", r"\1", STREET_WORDS.get(w, w)) for w in words]
    return " ".join([str(int(words[0]))] + sorted(words[1:]))


def pin_key(value) -> str:
    """'03.0525.000' and '030525000' -> the same key."""
    return re.sub(r"[^0-9A-Z]", "", str(value or "").upper())


def load_extra(path: Path) -> dict:
    """Home facts a city or county publishes itself, keyed by ("PIN", parcel number) or
    (CITY, address key). Each value is the source row.

    A key that appears twice (condo units, two houses on a lot) is left out.
    """
    found: dict = {}
    if not path.exists():
        return found
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        key = ("PIN", pin_key(r["PIN"])) if r.get("PIN") else (str(r.get("CITY") or "").upper(), addr_key(r.get("ADDR")))
        if key[1]:
            found[key] = None if key in found else r
    return {k: v for k, v in found.items() if v}


DIRECTIONS = {"N", "S", "E", "W", "NE", "NW", "SE", "SW"}


def fill_size(raw: dict, extra: dict) -> None:
    """Where the state row has no home size, take it from the local source: by parcel number
    when the source has one, otherwise by address.

    Units in a shared building are left alone: the city's row at that address may be the whole building.
    """
    if not extra or to_int(raw.get("FIN_SQ_FT")) > 0:
        return
    year = to_int(raw.get("YEAR_BUILT"))
    hit = extra.get(("PIN", pin_key(raw.get("COUNTY_PIN"))))
    if not hit and not str(raw.get("SUB_ID1") or "").strip():
        addr = " ".join(str(raw.get(k) or "") for k in ("ANUMBER", "ST_PRE_DIR", "ST_NAME", "ST_POS_TYP", "ST_POS_DIR"))
        key = addr_key(addr)
        # Some city tables leave the quadrant off ("2959 LINCOLN ST" for Lincoln St NE). Accept that
        # looser match only when both sources agree on the year the house was built.
        loose = " ".join(w for w in key.split() if w not in DIRECTIONS)
        for city in (raw.get("CTU_NAME"), raw.get("POSTCOMM")) if key else ():
            city = str(city or "").strip().upper()
            hit = extra.get((city, key))
            if not hit and loose != key:
                hit = extra.get((city, loose))
                hit = hit if hit and year and to_int(hit.get("YEAR_BUILT")) == year else None
            if hit:
                break
    if not hit:
        return
    raw["FIN_SQ_FT"] = to_int(hit.get("FIN_SQ_FT"))
    raw["YEAR_BUILT"] = year or to_int(hit.get("YEAR_BUILT"))
    if to_int(hit.get("EMV_TOTAL")):  # the source's own current value, and its year where the source gives one
        raw["EMV_TOTAL"] = hit["EMV_TOTAL"]
        raw["VALUE_YEAR"], raw["MKT_YEAR"], raw["TAX_YEAR"] = hit.get("VALUE_YEAR"), None, None
    if hit.get("SALE_DATE") and not raw.get("SALE_VALUE"):
        raw["SALE_DATE"], raw["SALE_VALUE"] = hit["SALE_DATE"], hit.get("SALE_VALUE")
    for k in ("CTU_NAME", "DWELL_TYPE", "TOTAL_TAX"):
        if hit.get(k) and not raw.get(k):
            raw[k] = hit[k]
    if hit.get("PIN") and hit.get("ADDR"):  # the county's own spelling of the address
        raw["ADDR_FULL"] = hit["ADDR"]


def row_value_year(raw: dict) -> int:
    """The assessment year a row's value is for (its January 1 or 2 valuation date), or 0 if the row doesn't say.
    Minnesota's standard has MKT_YEAR (that year) and TAX_YEAR (the year the taxes are paid, one later)."""
    for k, back in (("VALUE_YEAR", 0), ("MKT_YEAR", 0), ("TAX_YEAR", 1)):
        y = to_int(raw.get(k))
        if 1990 < y < 2100:
            return y - back
    return 0


def read_jsonl(path: Path) -> list[dict]:
    """Rows written by fetch_parcels.py use the state standard's field names."""
    std = {v: k for k, v in FIELDS.items()}
    extra = load_extra(path.parent / "extra" / path.name)
    homes = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        raw = json.loads(line)
        fill_size(raw, extra)
        raw["VALUE_YEAR"] = row_value_year(raw)
        h = clean_home({std[k]: v for k, v in raw.items() if k in std})
        if h:
            homes.append(h)
    return drop_copies(homes)


def drop_copies(homes: list[dict]) -> list[dict]:
    """Some county files list one home more than once (a parcel drawn as several shapes, or repeated building
    lines). Copies would fill the 25 nearest similar homes with the same house, so each parcel, address, size,
    year and value is kept once, preferring the copy with a sale."""
    best: dict[tuple, dict] = {}
    for h in homes:
        k = (h["pin"], h["addr"], h["sqft"], h["year"], h["emv"])
        old = best.get(k)
        if old is None or (not (old["price"] and old["sale"]) and h["price"] and h["sale"]):
            best[k] = h
    return list(best.values())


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
        for k in ("EMV_TOTAL", "ANUMBER", "ST_NAME", "FIN_SQ_FT", "YEAR_BUILT", "SALE_VALUE", "CTU_NAME", "POSTCOMM", "ZIP", "LAT"):
            if r.get(k) not in (None, "", 0, "0"):
                have[k] += 1
    return {"rows": n, "useclass_top": use.most_common(8), "filled": {k: round(v / (n or 1), 2) for k, v in have.items()}}


def quality(homes: list[dict]) -> dict:
    """Share of houses with the numbers the comparison needs."""
    n = len(homes) or 1
    return {
        "homes": len(homes),
        "with_size": round(sum(1 for h in homes if sized(h)) / n, 3),
        "with_sale": round(sum(1 for h in homes if h["price"] > 0 and h["sale"]) / n, 3),
    }


ROW = ["pin", "addr", "sqft", "year", "emv", "tax", "type", "sale", "price", "lat", "lon", "land", "acres", "cond", "grade", "eff"]


def row_of(h: dict) -> list:
    """One home as a list in ROW order. Condition, grade and effective year are left off where all are unknown
    (most places), which keeps those files the size they were; the site reads missing columns as 0."""
    row = [h.get(k, 0) for k in ROW]
    while len(row) > ROW.index("cond") and not row[-1]:
        row.pop()
    return row


def sized(h: dict) -> bool:
    return h["sqft"] >= 300 and h["year"] > 1800


def covered_cities(homes: list[dict]) -> set[str]:
    """Cities where most houses have a size, for a county that as a whole does not."""
    total: dict[str, int] = {}
    good: dict[str, int] = {}
    for h in homes:
        total[h["city"]] = total.get(h["city"], 0) + 1
        good[h["city"]] = good.get(h["city"], 0) + sized(h)
    return {c for c in total if c and good[c] >= 500 and good[c] / total[c] >= MIN_WITH_SIZE}


def uncovered_cities(homes: list[dict]) -> set[str]:
    """Large cities with almost no home sizes (a city that keeps its own records, like St. Cloud)."""
    total: dict[str, int] = {}
    good: dict[str, int] = {}
    for h in homes:
        total[h["city"]] = total.get(h["city"], 0) + 1
        good[h["city"]] = good.get(h["city"], 0) + sized(h)
    return {c for c in total if c and total[c] >= 1000 and good[c] / total[c] < 0.2}


def write_county(homes: list[dict], out: Path) -> list[dict]:
    """One file per city for homes that have size and age; returns the city list."""
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.json"):  # a city that dropped out must not linger
        old.unlink()
    by_city: dict[str, list[dict]] = {}
    for h in homes:
        if sized(h) and h["city"]:
            by_city.setdefault(h["city"], []).append(h)
    cities = []
    # A handful of homes under a misspelt city ("Detoit Lakes") join the city they meant.
    import difflib
    big = [c for c, rows in by_city.items() if len(rows) >= 50]
    for city in [c for c, rows in by_city.items() if len(rows) < 5]:
        near = difflib.get_close_matches(city, big, n=1, cutoff=0.85)
        if near:
            for h in by_city.pop(city):
                h["city"] = near[0]
                by_city[near[0]].append(h)
    for city, rows in sorted(by_city.items()):
        rows.sort(key=lambda h: h["addr"])
        (out / f"{slug(city)}.json").write_text(json.dumps([row_of(h) for h in rows], separators=(",", ":")))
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
                lead = re.match(r"\d+", addr)  # the first number: "83-28 268 ST" is filed under 83, as the page looks it up
                if not lead:
                    continue
                digits = lead.group(0)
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


def write_boxes(out: Path, index: dict) -> int:
    """Where each city file's homes lie, so the checker can compare a home with neighbours across a town line.

    Writes out/boxes/<county slug>.json as {"<city file>": [min lat, min lon, max lat, max lon, group, name]}.
    The box leaves out the 0.5% of homes furthest to each side, so one misplaced map point does not stretch it.
    group says which files share an assessor: the county, except in Massachusetts and Connecticut, where each
    town assesses its own homes (Boston's ZIP files share one group). Files with no map points are left out.
    """
    boxes_dir = out / "boxes"
    boxes_dir.mkdir(parents=True, exist_ok=True)
    for old in boxes_dir.glob("*.json"):
        old.unlink()
    lat_i, lon_i = ROW.index("lat"), ROW.index("lon")
    written = 0
    for county in index["counties"]:
        state = county.get("state", "MN")
        boxes = {}
        for city in county["cities"]:
            path = out / county["slug"] / city["file"]
            if not path.exists():
                continue
            pts = [(r[lat_i], r[lon_i]) for r in json.loads(path.read_text())
                   if len(r) > lon_i and r[lat_i] and r[lon_i]]
            if not pts:
                continue
            lats, lons = sorted(p[0] for p in pts), sorted(p[1] for p in pts)
            cut = int(len(pts) * 0.005)
            lo, hi = cut, len(pts) - 1 - cut
            place = re.sub(r"\s*\(\d{5}\)$", "", city["name"])
            group = slug(place) if state in ("MA", "CT") else county["slug"]
            boxes[city["file"]] = [round(lats[lo], 4), round(lons[lo], 4), round(lats[hi], 4), round(lons[hi], 4),
                                   group, city["name"]]
        if boxes:
            (boxes_dir / f"{county['slug']}.json").write_text(json.dumps(boxes, separators=(",", ":")))
            written += 1
    return written


# Counties whose public data has no tax amounts: a county-wide rate (yearly tax / market value) stands in, so the
# "about $X a year" line is not far off. Fairfield: 35% x the median Class 1 effective rate on the Treasurer's
# tax year 2025 sheet, less the non-business credit. Licking and Summit: the middle of the rates measured in the
# Ohio counties that do publish tax amounts (1.6% to 2.2%).
COUNTY_TAX_RATE = {"ashtabula-oh": 0.016, "clark-oh": 0.016, "richland-oh": 0.017, "fairfield-oh": 0.0134, "licking-oh": 0.017, "summit-oh": 0.017, "clermont-oh": 0.017,
                   "allegheny-pa": 0.025, "montgomery-pa": 0.05, "berks-pa": 0.04, "york-pa": 0.03,
                   "erie-ny": 0.017, "oswego-ny": 0.027, "oakland-mi": 0.014}  # Allegheny: county + municipal + school millage on 2012 base-year values
STATES = {"oh": "OH", "ma": "MA", "ct": "CT", "il": "IL", "tx": "TX", "fl": "FL", "nc": "NC", "va": "VA", "wa": "WA", "co": "CO", "pa": "PA", "az": "AZ", "ut": "UT", "or": "OR", "nv": "NV", "wi": "WI", "mi": "MI", "md": "MD", "ne": "NE", "ny": "NY", "dc": "DC", "tn": "TN", "mo": "MO", "ok": "OK", "sc": "SC", "ga": "GA", "ia": "IA", "mt": "MT", "id": "ID"}  # a raw file named <county>-<state>.jsonl is outside Minnesota, e.g. franklin-oh
# States whose public file has no tax amounts: a statewide rate stands in until town rates are added. Massachusetts:
# the state's fiscal 2026 average single-family bill ($8,113) over the average value ($742,986).
# Connecticut: town mill rates run from about 15 to 45 on a 70% assessment; 2% of market value is the middle.
# Rough stand-ins until local rates are added: Cook County's typical home pays about 2.1% of its market value a year;
# Texas about 1.8%; Florida homesteads about 0.9%.
LOCAL_RATES = tax_rates.load()
STATE_TAX_RATE = {"MA": 0.0109, "CT": 0.02, "IL": 0.021, "TX": 0.018, "FL": 0.009, "NC": 0.008, "VA": 0.0089, "WA": 0.009, "CO": 0.0055, "PA": 0.014, "AZ": 0.006, "UT": 0.0055, "OR": 0.01, "NV": 0.01, "WI": 0.018, "MI": 0.02, "MD": 0.011, "NE": 0.017, "NY": 0.008, "DC": 0.0085, "TN": 0.0078, "MO": 0.0135, "OK": 0.011, "SC": 0.006, "GA": 0.009, "IA": 0.015, "MT": 0.0075, "ID": 0.006}  # AZ: billed on the capped limited value; about 0.6% of full cash value


def county_name(stem: str) -> tuple[str, str]:
    """'st.-louis' -> ('St. Louis', 'MN'); 'franklin-oh' -> ('Franklin', 'OH')."""
    head, _, tail = stem.rpartition("-")
    if head and tail in STATES:
        name = head.replace("-", " ").title()
        return {"Miami Dade": "Miami-Dade", "Desoto": "DeSoto", "Prince Georges": "Prince George's", "Queen Annes": "Queen Anne's", "St. Marys": "St. Mary's", "Lewis And Clark": "Lewis and Clark", "Mccone": "McCone"}.get(name, name), STATES[tail]
    return stem.replace("-", " ").title(), "MN"


MIN_WITH_SIZE = 0.6  # publish a county only if most houses have size and year built


# Shown with every result in the county, where the size is worked out rather than published as one number.
SIZE_NOTES = {
    "delaware-oh": "Delaware County values here are the county's proposed 2026 values until its final 2026 roll is posted. "
                   "Check the number against the county's notice.",
    "summit-oh": "Summit County values here come from the county's December 2026 appraisal file, after its 2026 "
                 "reappraisal. Check the number against the county's notice.",
    "cuyahoga-oh": "Cuyahoga County publishes each home's age rather than the year it was built, "
                   "so the year shown can be off by one.",
    "hamilton-oh": "Hamilton County's public file can show last year's value until the county posts its 2026 update "
                   "(expected in December). Check the number against your Value Change Notice.",
    "stearns": "Stearns County publishes each home's first-floor area and number of stories. "
               "Sizes here are first floor times stories, so they can differ a little from the county's record card.",
}


# Where a county's file carries no year, or carries one that needs reading, the year we confirmed for it.
# Each entry: (assessment year, how we know). A county missing here with no year in its rows shows
# "year not stated" on the site and its packet leaves the county value for the owner to copy in.
VALUE_YEARS = {
    "franklin-oh": (2026, "The Auditor's nightly parcel file has no year column. It is the current roll, posted after "
                          "the tax year 2026 values were set."),
    "summit-oh": (2026, "The Fiscal Office's file labels its values tax year 2027, the year it is now working on. They "
                        "were set in the 2026 reappraisal; homes recalculated after September 2026 are left out."),
    "jackson-oh": (2026, "The Auditor's spreadsheet, sent in December 2026, labels every value tax year 2026."),
    "butler-oh": (2026, "The Auditor's data export, read in December 2026, labels every parcel and value tax year 2026, the year of the county's reappraisal."),
    "darke-oh": (2025, "The Auditor's export, downloaded in December 2026, names 2025 as its current parcel tax year."),
    "lucas-oh": (2024, "The Auditor's database has no year column. Lucas County last reset home values in its 2024 "
                       "reappraisal, and the state schedules no county-wide change there for 2026."),
    "union-oh": (2026, "The Auditor's parcel layer has no year column. It is the current roll, read after the tax year "
                       "2026 values were set."),
}
# Ohio counties with no county-wide reappraisal or update for tax year 2026 (the state's schedule: reappraised 2024,
# next update 2027, or reappraised or updated 2025). Their files may label values an earlier year, or no year; that
# value carries forward and is the one a tax year 2026 complaint is about, unless the auditor changed that one home.
# The site says "carried into 2026" rather than calling it a 2026 value, and the packet tells the owner to confirm it.
CARRIED_INTO = {slug: 2026 for slug in (
    "lorain-oh", "erie-oh", "muskingum-oh", "ottawa-oh", "brown-oh", "fayette-oh", "williams-oh",  # reappraised 2024
    "clark-oh", "logan-oh", "carroll-oh", "fairfield-oh", "medina-oh", "holmes-oh",
    "lucas-oh")}  # Lucas: reappraised 2024; the state's January 2026 schedule change put its next update after 2026  # reappraised or updated 2025
# Counties still billing on an old base-year value: slug -> the tax year the values are used for.
BASE_YEAR = {"allegheny-pa": 2027, "montgomery-pa": 2027, "berks-pa": 2027, "york-pa": 2027, "cumberland-pa": 2027}
# Who published the values, as a homeowner would name them.
SOURCES = {"summit-oh": "Summit County Fiscal Office", "ramsey": "Ramsey County", "goodhue": "Goodhue County", "becker": "Becker County"}


def source_name(stem: str, name: str, state: str) -> str:
    if stem in SOURCES:
        return SOURCES[stem]
    if state == "OH":
        return f"{name} County Auditor"
    if state == "MA":
        return "Your city or town's assessors, via the State of Massachusetts' parcel file (MassGIS)"
    if state == "CT":
        return "Your town's assessor, via the State of Connecticut's parcel file"
    if state == "IL":
        return f"{name} County Assessor's Office"
    if state == "TX":
        return f"{name} County appraisal district"
    if state == "NC":
        return f"{name} County Assessor's Office"
    if state == "WA":
        return f"{name} County Assessor"
    if state == "CO":
        if name in ("El Paso", "Teller"):
            return f"{name} County Assessor data, via the Pikes Peak Area Council of Governments"
        if name == "Broomfield":
            return "City and County of Broomfield Assessor"
        return "City and County of Denver Assessor's Office" if name == "Denver" else f"{name} County Assessor"
    if state == "TN":
        if name == "Davidson":
            return "Metro Nashville and Davidson County Assessor of Property"
        if name == "Wilson":
            return "Wilson County Assessor of Property, via the City of Mt. Juliet's parcel map"
        return f"{name} County Assessor of Property"
    if state == "OK":
        return f"{name} County Assessor"
    if state == "MO":
        if name == "St. Louis City":
            return "City of St. Louis Assessor's Office"
        return f"{name} County Assessment Department"
    if state == "DC":
        return "DC Office of Tax and Revenue, via DC GIS"
    if state == "NY":
        if name == "Erie":
            return "City of Buffalo Department of Assessment and Taxation"
        if name == "Oswego":
            return "Oswego County Real Property Tax Services, from the town and city assessors' rolls"
        if name not in ("Bronx", "Kings", "New York", "Queens", "Richmond"):
            return "Town and city assessors' rolls, via the NYS Tax Parcels open data from the New York State GIS Program Office"
        return "New York City Department of Finance, with City Planning's PLUTO file"
    if state == "ID":
        return f"{name} County Assessor"
    if state == "MT":
        return "Montana Department of Revenue, via the Montana State Library"
    if state == "IA":
        return "Iowa City Assessor" if name == "Johnson" else f"{name} County Assessor"
    if state == "MD":
        return "Maryland State Department of Assessments and Taxation"
    if state == "NE":
        return f"{name} County Assessor" if name == "Lancaster" else f"{name} County Assessor, via the State of Nebraska's parcel layer"
    if state == "MI":
        if name == "Oakland":
            return "Oakland County Equalization (parcel values), with SEMCOG's regional building file for year built"
        return "City of Detroit Office of the Assessor"
    if state == "WI":
        if name == "Kenosha":
            return "Kenosha County's municipal assessment rolls, scaled to full value with the Wisconsin DOR's 2026 equalized values"
        return "City of Milwaukee Assessor's Office" if name == "Milwaukee" else "City of Madison Assessor's Office"
    if state == "SC":
        return f"{name} County Assessor"
    if state == "GA":
        return f"{name} County Board of Assessors"
    if state == "OR":
        if name in ("Deschutes", "Jackson", "Josephine", "Crook"):
            return f"{name} County Assessor's Office"
        return f"{name} County Assessment and Taxation, via Metro's RLIS tax lot data"
    if state == "UT":
        return f"{name} County Assessor, via the Utah Geospatial Resource Center's parcel data"
    if state == "NV":
        return f"{name} County Assessor"
    if state == "AZ":
        return f"{name} County Assessor's Office"
    if state == "PA":
        return "Philadelphia Office of Property Assessment" if name == "Philadelphia" else "Montgomery County Board of Assessment Appeals, via PASDA" if name == "Montgomery" else "Berks County Assessment Office" if name == "Berks" else "York County Assessment Office, via the York County Planning Commission" if name == "York" else f"{name} County Office of Property Assessments"
    if state == "VA":
        if name.endswith(" City") and name not in ("James City", "Charles City"):
            return f"City of {name[:-5]} Real Estate Assessments"
        return f"{name} County Real Estate Assessments"
    if state == "FL":
        return f"{name} County Property Appraiser, via the Florida Department of Revenue's tax roll file"
    return f"{name} County, via the State of Minnesota's parcel data"


def same_year(stem: str, homes: list[dict]) -> tuple[list[dict], dict]:
    """Keep only homes valued for the county's main year, so a home is never compared with values from another year.
    Returns the homes kept and the county's year facts for index.json."""
    from collections import Counter
    years = Counter(h["vy"] for h in homes if h["vy"])
    if not years:
        if stem in VALUE_YEARS:
            y, why = VALUE_YEARS[stem]
            return homes, {"value_year": y, "year_basis": why}
        return homes, {}
    y, n = years.most_common(1)[0]
    kept = [h for h in homes if h["vy"] in (0, y)]
    facts = {"other_year_dropped": len(homes) - len(kept)} if len(kept) < len(homes) else {}
    if n / max(len(kept), 1) >= 0.9:  # nearly every home kept states the year
        facts.update(value_year=y, year_basis="Stated in the county's file.")
    if stem in VALUE_YEARS:  # a year we checked by hand wins over the file's own label
        facts.update(value_year=VALUE_YEARS[stem][0], year_basis=VALUE_YEARS[stem][1])
    return kept, facts


# Massachusetts values are set town by town and the state's file can lag: a town whose newest values there are older
# than this assessment year (2024 = fiscal year 2025) is held back rather than shown as if current.
MA_OLDEST = 2024
# Connecticut towns revalue every five years. A town's year (vy) is its last revaluation in the state's file; a town
# due to revalue for the October 1, CT_GRAND_LIST list has new values on its notices that the file does not hold yet,
# and is marked rv so the site asks the owner for the new value instead of showing the old one as current.
CT_GRAND_LIST = 2026


def town_years(homes: list[dict], oldest: int) -> tuple[list[dict], dict[str, int], dict[str, int]]:
    """For a state that values town by town: keep each town's main year only, so a home is never compared with
    values from another year. Returns the homes kept, {town: its year} and {town held back as too old: its year}."""
    from collections import Counter
    by_town: dict[str, Counter] = {}
    for h in homes:
        by_town.setdefault(h["city"], Counter())[h["vy"]] += 1
    main = {town: years.most_common(1)[0][0] for town, years in by_town.items()}
    held = {town: y for town, y in main.items() if y < oldest}
    kept = [h for h in homes if h["city"] not in held and h["vy"] == main[h["city"]]]
    return kept, {t: y for t, y in main.items() if t not in held}, held


def build(raw: Path, out: Path) -> dict:
    index = {"built": date.today().isoformat(), "fields": ROW, "counties": [], "skipped": []}
    report_path = Path("data_report.json")
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    for path in sorted(raw.glob("*.jsonl")):
        name, state = county_name(path.stem)
        town_year: dict[str, int] = {}
        held: dict[str, int] = {}
        if state in ("MA", "CT"):
            homes, town_year, held = town_years(read_jsonl(path), MA_OLDEST if state == "MA" else 0)
            years: dict = {}
        else:
            homes, years = same_year(path.stem, read_jsonl(path))
        rate = COUNTY_TAX_RATE.get(path.stem) or STATE_TAX_RATE.get(state)
        if state == "NY" and not COUNTY_TAX_RATE.get(path.stem) and path.stem.split("-")[0] not in ("bronx", "kings", "new", "queens", "richmond"):
            rate = 0.025  # upstate and suburban NY: county + town + school taxes run roughly 2-3% of full value
        billed = [h["tax"] / h["emv"] for h in homes if h["tax"] and h["emv"]]
        if len(billed) >= len(homes) / 2 and len(billed) < len(homes):  # most homes have a bill: the rest get the median
            billed.sort()
            rate = rate or round(billed[len(billed) // 2], 5)
        for h in homes:  # no bill on file: the town's or county's own rate (tax_rates.json), else the stand-in
            if not h["tax"]:
                r = tax_rates.rate_for(LOCAL_RATES, path.stem, h["city"]) or rate
                if r:
                    h["tax"] = round(h["emv"] * r)
        q = quality(homes)
        report[path.stem] = {**raw_report(path), **q}
        # A county that is well covered apart from one or two big cities is published without them.
        skip = uncovered_cities(homes)
        rest = [h for h in homes if h["city"] not in skip]
        if skip and len(skip) <= 3 and len(rest) >= 500 and quality(rest)["with_size"] >= 0.8:
            homes, q = rest, quality(rest)
        else:
            skip = set()
        partial = q["homes"] < 500 or q["with_size"] < MIN_WITH_SIZE
        if partial:  # the county as a whole is too thin; some of its cities may still be fine
            keep = covered_cities(homes)
            homes = [h for h in homes if h["city"] in keep]
        cities = write_county(homes, out / path.stem) if homes else []
        for c in cities:  # the year of each town's values, where the state sets them town by town
            if town_year.get(c["name"]):
                c["vy"] = town_year[c["name"]]
                if state == "CT" and c["vy"] + 5 == CT_GRAND_LIST:
                    c["rv"] = CT_GRAND_LIST
        if held:
            report[path.stem]["held_back_older_values"] = dict(sorted(held.items()))
            skip = skip | set(held)
        if not cities:
            index["skipped"].append({"name": name, "slug": path.stem, **q})
            print(f"skip {name}: {q}")
            continue
        if years.get("value_year"):
            # A year's value sets the next year's taxes in most states; Texas and Florida bill the same year's value
            # in the autumn (due by January 31 and March 31 of the next year).
            years["pay_year"] = years["value_year"] + (0 if state in ("TX", "FL", "NC", "VA", "AZ", "UT", "OR", "NV", "WI", "MI", "MD", "DC", "TN", "OK", "SC", "GA", "MT", "ID") else 1)
            if path.stem in BASE_YEAR:  # still billed on an old base-year value
                years["pay_year"], years["base_year"] = BASE_YEAR[path.stem], years["value_year"]
        if path.stem in CARRIED_INTO and years.get("value_year", 0) <= CARRIED_INTO[path.stem]:
            years["carried_into"] = CARRIED_INTO[path.stem]
        years["source"] = source_name(path.stem, name, state)
        report[path.stem].update(years)
        index["counties"].append({"name": name, "slug": path.stem, "state": state, "cities": cities, **q, **years,
                                  **({"partial": True} if partial else {}),
                                  **({"except": sorted(skip)} if skip else {}),
                                  **({"size_note": SIZE_NOTES[path.stem]} if path.stem in SIZE_NOTES else {})})
        print(f"ok   {name}: {q}, {len(cities)} cities")
    # A run over only some counties keeps the others it published before.
    out.mkdir(parents=True, exist_ok=True)
    done = {p.stem for p in raw.glob("*.jsonl")}
    old = out / "index.json"
    if old.exists():
        prev = json.loads(old.read_text())
        index["counties"] += [c for c in prev.get("counties", []) if c["slug"] not in done]
        index["skipped"] += [c for c in prev.get("skipped", [])
                             if c.get("slug", c["name"].lower().replace(" ", "-")) not in done]
        for c in index["counties"]:
            c.setdefault("state", "MN")
        index["counties"].sort(key=lambda c: c["name"])
    index["find_buckets"] = FIND_BUCKETS
    old.write_text(json.dumps(index, indent=1))
    write_finder(out, index)
    write_boxes(out, index)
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
