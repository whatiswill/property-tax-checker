"""Build the checker's data files from the Twin Cities metro parcel dataset.

The MetroGIS "Metro Regional Parcel Dataset" (free, from the Minnesota
Geospatial Commons) holds every parcel in the seven metro counties with the
county's estimated market value, the last sale, year built and finished square
feet. Its GeoPackage download is a SQLite file, so the standard library reads
it without any GIS tools.

Run (in GitHub Actions, which can reach the state's download server):
    python taxcheck/build_data.py --gpkg parcels.gpkg --county Dakota --out site/data

Writes one small JSON file per city plus an index, so the page only downloads
the city a visitor types. No names of owners are written: only the address and
the numbers the county publishes.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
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
}

# Houses and townhomes only; apartments, farms and commercial land use other rules.
RES_USE = re.compile(r"res", re.I)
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
    text = str(value or "").strip()
    m = re.match(r"(\d{4})-?(\d{2})-?(\d{2})", text)
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else ""


def find_table(con: sqlite3.Connection) -> str:
    """The parcel layer is the feature table that has an EMV_TOTAL column."""
    rows = con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    for (name,) in rows:
        if name.startswith(("gpkg_", "rtree_", "sqlite_")):
            continue
        cols = {r[1].upper() for r in con.execute(f'PRAGMA table_info("{name}")')}
        if "EMV_TOTAL" in cols and "CTU_NAME" in cols:
            return name
    raise SystemExit("No parcel table with EMV_TOTAL found in the GeoPackage")


def read_homes(gpkg: Path, county: str) -> list[dict]:
    con = sqlite3.connect(str(gpkg))
    table = find_table(con)
    cols = {r[1].upper(): r[1] for r in con.execute(f'PRAGMA table_info("{table}")')}
    pick = {k: cols.get(v) for k, v in FIELDS.items()}
    select = ", ".join(f'"{c}"' if c else "NULL" for c in pick.values())
    homes = []
    for row in con.execute(f'SELECT {select} FROM "{table}"'):
        r = dict(zip(pick.keys(), row))
        if county and str(r["county"] or "").strip().lower() != county.lower():
            continue
        use = str(r["use"] or "")
        if not RES_USE.search(use) or SKIP_USE.search(use):
            continue
        emv, sqft, num = to_int(r["emv"]), to_int(r["sqft"]), to_int(r["num"])
        if emv < 20_000 or sqft < 300 or not num or not r["street"]:
            continue
        street = " ".join(str(p).strip() for p in (r["pre"], r["street"], r["suffix"]) if p and str(p).strip())
        homes.append({
            "pin": str(r["pin"] or ""),
            "addr": f"{num} {street}".upper(),
            "city": str(r["city"] or "").strip().title(),
            "sqft": sqft,
            "year": to_int(r["year"]),
            "emv": emv,
            "tax": to_int(r["tax"]),
            "type": str(r["dwell"] or "").strip().lower()[:24],
            "sale": sale_iso(r["sale_date"]),
            "price": to_int(r["sale_value"]),
        })
    con.close()
    return homes


ROW = ["pin", "addr", "sqft", "year", "emv", "tax", "type", "sale", "price"]


def write_site_data(homes: list[dict], out: Path, county: str) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    by_city: dict[str, list[dict]] = {}
    for h in homes:
        by_city.setdefault(h["city"], []).append(h)
    index = {"county": county, "built": date.today().isoformat(), "fields": ROW, "cities": []}
    for city, rows in sorted(by_city.items()):
        rows.sort(key=lambda h: h["addr"])
        name = slug(city)
        (out / f"{name}.json").write_text(
            json.dumps([[h[k] for k in ROW] for h in rows], separators=(",", ":")))
        index["cities"].append({"name": city, "file": f"{name}.json", "homes": len(rows)})
    (out / "index.json").write_text(json.dumps(index, indent=1))
    return index


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gpkg", type=Path, required=True)
    ap.add_argument("--county", default="Dakota")
    ap.add_argument("--out", type=Path, default=Path("site/data"))
    args = ap.parse_args()
    homes = read_homes(args.gpkg, args.county)
    index = write_site_data(homes, args.out / slug(args.county), args.county)
    print(f"{len(homes)} homes in {len(index['cities'])} cities written to {args.out}")


if __name__ == "__main__":
    main()
