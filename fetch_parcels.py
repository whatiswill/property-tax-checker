"""Download parcel attributes from Minnesota's statewide open parcel service.

"Parcels, Compiled from Opt-In Open Data Counties" (MnGeo) holds the 50-odd
counties that publish their parcel data openly, mapped to the state parcel
standard (EMV_TOTAL, SALE_VALUE, FIN_SQ_FT ...). This pages through the
service's query endpoint, one county at a time, with only a rough parcel centre for location, and writes
one JSON-lines file per county. No owner names are requested.

    python fetch_parcels.py --out raw            # every county in the service
    python fetch_parcels.py --out raw --counties Dakota,Clay,Becker
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

SERVICE = ("https://enterprise.gisdata.mn.gov/aghost/rest/services/"
           "us_mn_state_mngeo/plan_parcels_open/MapServer/0")
WANT = ["COUNTY_PIN", "ANUMBER", "ST_PRE_DIR", "ST_NAME", "ST_POS_TYP", "ST_POS_DIR", "SUB_ID1", "CTU_NAME", "POSTCOMM", "ZIP", "CO_NAME",
        "EMV_TOTAL", "TOTAL_TAX", "FIN_SQ_FT", "YEAR_BUILT", "USECLASS1", "DWELL_TYPE",
        "SALE_DATE", "SALE_VALUE", "HOMESTEAD"]
UA = {"User-Agent": "property-tax-checker data robot"}


def get_json(url: str, params: dict | None = None, tries: int = 4) -> dict:
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                data = json.load(r)
            if "error" in data:
                raise RuntimeError(data["error"])
            return data
        except Exception as e:  # network blips: back off and retry
            if i == tries - 1:
                raise
            print(f"  retry {i + 1} after {e}")
            time.sleep(5 * (i + 1))
    return {}


def field_map(service: str) -> dict[str, str]:
    """The service may spell fields in lower case; map standard names to real ones."""
    info = get_json(service, {"f": "json"})
    real = {f["name"].upper(): f["name"] for f in info.get("fields", [])}
    return {w: real[w] for w in WANT if w in real}


def counties(service: str, co: str) -> list[str]:
    data = get_json(service + "/query", {"where": "1=1", "outFields": co, "returnDistinctValues": "true",
                                         "returnGeometry": "false", "f": "json"})
    return sorted({(f["attributes"][co] or "").strip() for f in data.get("features", [])} - {""})


def center(geom: dict | None) -> tuple[float, float] | None:
    """Rough middle of a parcel (average of its outline points), or the point itself."""
    if not geom:
        return None
    if "x" in geom and "y" in geom:
        return round(geom["x"], 5), round(geom["y"], 5)
    pts = [p for ring in geom.get("rings", []) for p in ring]
    if not pts:
        return None
    return round(sum(p[0] for p in pts) / len(pts), 5), round(sum(p[1] for p in pts) / len(pts), 5)


def fetch_county(service: str, fields: dict[str, str], county: str, out: Path, page: int = 2000) -> int:
    co = fields["CO_NAME"]
    out_fields = ",".join(fields.values())
    back = {v: k for k, v in fields.items()}
    n, offset = 0, 0
    with out.open("w") as fh:
        while True:
            data = get_json(service + "/query", {
                "where": f"{co}='{county}'", "outFields": out_fields, "returnGeometry": "true",
                "outSR": 4326, "geometryPrecision": 5, "maxAllowableOffset": 0.001,
                "orderByFields": fields.get("COUNTY_PIN", co), "resultOffset": offset,
                "resultRecordCount": page, "f": "json"})
            feats = data.get("features", [])
            for f in feats:
                rec = {back[k]: v for k, v in f["attributes"].items() if k in back}
                pt = center(f.get("geometry"))
                if pt:
                    rec["LON"], rec["LAT"] = pt
                fh.write(json.dumps(rec) + "\n")
            n += len(feats)
            offset += len(feats)
            if not feats or not data.get("exceededTransferLimit"):
                break
    return n


# Some cities publish home sizes themselves when their county does not send them to the
# state. Each source is a public ArcGIS table; only address, size, year built and (where the
# city is also the assessor) its current value are read.
EXTRAS = {
    "Hennepin": [{
        "city": "Minneapolis",
        "url": "https://services.arcgis.com/afSMGVsC7QlRK1kZ/arcgis/rest/services/"
               "Assessing_Department_Parcel_Data_2026/FeatureServer/0",
        "addr": "ADDRESSFORMATTED", "sqft": "ABOVEGROUNDAREA", "year": "YEARBUILT", "emv": "TOTALVALUE",
        "order": "ObjectId"}],
    "Clay": [{
        "city": "Moorhead",
        "url": "https://services.arcgis.com/t2tplTEKxuL7eSvF/arcgis/rest/services/Cadastral_AGOL/FeatureServer/0",
        "addr": "Land_Address", "sqft": "Total_Living_Area_SqFt", "year": "Year_Built", "order": "OBJECTID"}],
}


def fetch_extra(src: dict, fh, page: int = 1000) -> int:
    """Append one city's address, size and year-built rows to an open file."""
    n, offset = 0, 0
    while True:
        data = get_json(src["url"] + "/query", {
            "where": f"{src['sqft']} > 0", "outFields": ",".join(src[k] for k in ("addr", "sqft", "year", "emv") if k in src),
            "returnGeometry": "false", "orderByFields": src["order"], "resultOffset": offset,
            "resultRecordCount": page, "f": "json"})
        feats = data.get("features", [])
        for f in feats:
            a = f["attributes"]
            fh.write(json.dumps({"CITY": src["city"], "ADDR": a.get(src["addr"]), "FIN_SQ_FT": a.get(src["sqft"]),
                                 "YEAR_BUILT": a.get(src["year"]), "EMV_TOTAL": a.get(src.get("emv"))}) + "\n")
        n += len(feats)
        offset += len(feats)
        if not feats or not data.get("exceededTransferLimit"):
            break
    return n


def file_stem(county: str) -> str:
    return county.lower().replace(" ", "-")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("raw"))
    ap.add_argument("--counties", default="all")
    ap.add_argument("--service", default=SERVICE)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    fields = field_map(args.service)
    missing = [w for w in WANT if w not in fields]
    print("Fields missing from service:", missing or "none")
    names = counties(args.service, fields["CO_NAME"]) if args.counties == "all" else \
        [c.strip() for c in args.counties.split(",") if c.strip()]
    print(f"{len(names)} counties:", ", ".join(names))
    for c in names:
        n = fetch_county(args.service, fields, c, args.out / f"{file_stem(c)}.jsonl")
        print(f"{c}: {n} parcels")
        if c in EXTRAS:
            (args.out / "extra").mkdir(exist_ok=True)
            with (args.out / "extra" / f"{file_stem(c)}.jsonl").open("w") as fh:
                for src in EXTRAS[c]:
                    print(f"  {src['city']} home sizes: {fetch_extra(src, fh)} rows")


if __name__ == "__main__":
    main()
