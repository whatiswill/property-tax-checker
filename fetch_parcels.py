"""Download parcel attributes from Minnesota's statewide open parcel service.

"Parcels, Compiled from Opt-In Open Data Counties" (MnGeo) holds the 50-odd
counties that publish their parcel data openly, mapped to the state parcel
standard (EMV_TOTAL, SALE_VALUE, FIN_SQ_FT ...). This pages through the
service's query endpoint, one county at a time, with only a rough parcel centre for location, and writes
one JSON-lines file per county. No owner names are requested.

    python fetch_parcels.py --out raw            # every county in the service
    python fetch_parcels.py --out raw --counties Dakota,Clay,Becker,Stearns,Isanti
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

SERVICE = ("https://enterprise.gisdata.mn.gov/aghost/rest/services/"
           "us_mn_state_mngeo/plan_parcels_open/MapServer/0")
WANT = ["COUNTY_PIN", "ANUMBER", "ST_PRE_DIR", "ST_NAME", "ST_POS_TYP", "ST_POS_DIR", "SUB_ID1", "CTU_NAME", "POSTCOMM", "ZIP", "CO_NAME",
        "EMV_TOTAL", "TOTAL_TAX", "FIN_SQ_FT", "YEAR_BUILT", "USECLASS1", "DWELL_TYPE",
        "SALE_DATE", "SALE_VALUE", "HOMESTEAD",
        # MKT_YEAR: the assessment year the value is for. TAX_YEAR: the year its taxes are paid (MKT_YEAR + 1).
        "MKT_YEAR", "TAX_YEAR"]
UA = {"User-Agent": "property-tax-checker data robot"}


def get_json(url: str, params: dict | None = None, tries: int = 4, timeout: int = 120) -> dict:
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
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
        "value_year": 2026,  # the table's name carries the assessment year: update both each spring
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
                                 "YEAR_BUILT": a.get(src["year"]), "EMV_TOTAL": a.get(src.get("emv")),
                                 "VALUE_YEAR": src.get("value_year") if src.get("emv") else None}) + "\n")
        n += len(feats)
        offset += len(feats)
        if not feats or not data.get("exceededTransferLimit"):
            break
    return n


BECKER_DB = "https://gis-server.co.becker.mn.us/data/gis/BeckerParcels.zip"


def mdb_rows(db: Path, table: str):
    """Rows of one table of an Access database, read with mdbtools' mdb-export."""
    import csv
    import subprocess
    proc = subprocess.Popen(["mdb-export", str(db), table], stdout=subprocess.PIPE, text=True, errors="replace")
    yield from csv.DictReader(proc.stdout)
    proc.wait()


def becker_rows(db: Path) -> list[dict]:
    """Becker County posts its whole parcel database. One row per parcel with a single house:
    size, year built, style, newest good sale, city, address, current value and tax. Owner names are never read out."""
    from datetime import datetime
    houses: dict[str, list] = {}
    for r in mdb_rows(db, "CAMA_ResBldg"):
        try:
            area = int(float(r.get("Area") or 0))
        except ValueError:
            area = 0
        if area > 0:
            houses.setdefault(r["PIN"], []).append((area, r.get("YearBuilt"), r.get("Style")))
    sales: dict[str, tuple] = {}
    for r in mdb_rows(db, "Sales_Info"):
        try:
            when = datetime.strptime((r.get("Sale_Date") or "")[:8], "%m/%d/%y").date().isoformat()
            price = int(float(r.get("Sale_Price") or 0))
        except ValueError:
            continue
        good = (r.get("NUT_WWW_Descr") or "").strip().lower() == "good sale" and (r.get("Multi_Sale") or "0") in ("0", "")
        if good and price > 0 and when > sales.get(r["PIN"], ("",))[0]:
            sales[r["PIN"]] = (when, price)
    info = {r["PIN2"]: ((r.get("SACity") or "").strip().title(), (r.get("SAAddress") or "").strip())
            for r in mdb_rows(db, "GeneralInfo")}
    values: dict[str, tuple] = {}  # newest tax year's value: the current assessment
    for r in mdb_rows(db, "CAMA_Values"):
        try:
            year, total = int(r["Tax_Year"]), int(float(r.get("Val_Total") or 0))
        except ValueError:
            continue
        if total > 0 and year > values.get(r["PIN"], (0,))[0]:
            values[r["PIN"]] = (year, total)
    newest = max((v[0] for v in values.values()), default=0)
    taxes: dict[str, tuple] = {}
    for r in mdb_rows(db, "TaxInfo"):
        try:
            year, tax = int(r["TaxYear"]), int(float(r.get("TaxAmtLevied") or 0))
        except ValueError:
            continue
        if tax > 0 and year > taxes.get(r["PIN2"], (0,))[0]:
            taxes[r["PIN2"]] = (year, tax)
    out = []
    for pin, blds in houses.items():
        if len(blds) != 1:  # two houses on one parcel cannot be compared per square foot
            continue
        area, year, style = blds[0]
        when, price = sales.get(pin, (None, None))
        city, addr = info.get(pin, ("", ""))
        val = values.get(pin, (0, 0))
        out.append({"PIN": pin, "FIN_SQ_FT": area, "YEAR_BUILT": year, "DWELL_TYPE": style, "SALE_DATE": when,
                    "SALE_VALUE": price, "CTU_NAME": city or None, "ADDR": addr or None,
                    "EMV_TOTAL": val[1] if val[0] == newest else None, "TOTAL_TAX": taxes.get(pin, (0, None))[1],
                    # Becker's Tax_Year is the year taxes are paid: tax year 2027 holds the 2026 assessment.
                    "VALUE_YEAR": newest - 1 if val[0] == newest and newest else None})
    return out


def fetch_becker(fh) -> int:
    import io
    import tempfile
    import zipfile
    with urllib.request.urlopen(urllib.request.Request(BECKER_DB, headers={"User-Agent": "Mozilla/5.0 " + UA["User-Agent"]}),
                                timeout=600) as r:
        blob = r.read()
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(io.BytesIO(blob)).extractall(tmp)
        rows = becker_rows(next(Path(tmp).glob("*.mdb")))
    for row in rows:
        fh.write(json.dumps(row) + "\n")
    return len(rows)


# ---- Minnesota counties that sent their assessment file in answer to a records request. Only the columns the checker
# needs were copied into the repository (received/<county>-mn/homes.csv); owner and mailing columns were left out.
# The state parcel file gives each home's map point; these rows add size, year built, the county's value and last sale.
RECEIVED_MN = {}  # county -> the assessment year of the values in its file (none at present)


def received_mn(county: str, fh) -> int:
    import csv
    n = 0
    with open(Path(__file__).parent / "received" / (file_stem(county) + "-mn") / "homes.csv", newline="") as f:
        for r in csv.DictReader(f):
            fh.write(json.dumps({"PIN": r["PIN"], "ADDR": r["ADDR"] or None, "CTU_NAME": r["CITY"] or None,
                                 "FIN_SQ_FT": int(r["FIN_SQ_FT"]), "YEAR_BUILT": int(r["YEAR_BUILT"] or 0) or None,
                                 "EMV_TOTAL": int(r["EMV_TOTAL"]), "VALUE_YEAR": RECEIVED_MN[county],
                                 "SALE_DATE": r["SALE_DATE"] or None, "SALE_VALUE": int(r["SALE_VALUE"] or 0) or None}) + "\n")
            n += 1
    return n


STEARNS = "https://gis.stearnscountymn.gov/arcgis/rest/services/DataFi/DataFi_Tables/MapServer/"
STEARNS_TYPES = {"SINGLE FAMILY", "SINGLE FAMILY AGRICULTURAL", "SEASONAL REC"}


def table_rows(url: str, fields: list[str], where: str = "1=1", oid: str = "OBJECTID", page: int = 2000, geom: bool = False):
    """Every row of a public ArcGIS table, paged by object id (works where offsets are not supported).
    With geom, each row also carries "_pt": the rough middle of its parcel as (lon, lat)."""
    last = -1
    shape = {"returnGeometry": "true", "outSR": 4326, "geometryPrecision": 5, "maxAllowableOffset": 0.001} if geom \
        else {"returnGeometry": "false"}
    while True:
        data = get_json(url + "/query", {"where": f"({where}) AND {oid} > {last}", "outFields": ",".join(fields + [oid]),
                                         "orderByFields": oid, "resultRecordCount": page, "f": "json", **shape})
        feats = data.get("features", [])
        for f in feats:
            if geom:
                f["attributes"]["_pt"] = center(f.get("geometry"))
            yield f["attributes"]
        if not feats:
            return
        last = feats[-1]["attributes"][oid]


def dollars(text) -> int:
    try:
        return int(float(re.sub(r"[^0-9.]", "", str(text or "")) or 0))
    except ValueError:
        return 0


def stearns_rows(buildings, addresses, values, sales) -> list[dict]:
    """Stearns County publishes each house's first-floor area and story count, not a total.
    Size here is first floor x stories (a 1.5-story house counts half its upper floor), the
    usual above-ground measure. One row per parcel with a single house. Owner names are never read."""
    from datetime import datetime
    houses: dict[str, list] = {}
    for r in buildings:
        houses.setdefault(r.get("PRDISP"), []).append(r)
    addr: dict[str, tuple | None] = {}
    for r in addresses:
        pin, a = r.get("PIN"), (str(r.get("StreetAddress") or "").strip(), str(r.get("City") or "").strip().title())
        if a[0]:
            addr[pin] = a if addr.get(pin, a) == a else None  # two addresses on one parcel: leave it out
    val: dict[str, tuple] = {}
    for r in values:
        year, total = int(r.get("TaxYear") or 0), dollars(r.get("TotalEmv"))
        if total > 0 and year > val.get(r.get("Pin"), (0,))[0]:
            val[r.get("Pin")] = (year, total)
    newest = max((v[0] for v in val.values()), default=0)
    sold: dict[str, tuple] = {}
    for r in sales:
        try:
            when = datetime.strptime(str(r.get("SALEDATE") or "").split(" ")[0], "%m/%d/%Y").date().isoformat()
        except ValueError:
            continue
        price = dollars(r.get("SALEPRICE"))
        if price > 0 and when <= datetime.now().date().isoformat() and when > sold.get(r.get("PARCEL"), ("",))[0]:
            sold[r.get("PARCEL")] = (when, price)
    out = []
    for pin, blds in houses.items():
        b = blds[0]
        if not pin or len(blds) != 1 or b.get("BLDGTYPE") not in STEARNS_TYPES:
            continue
        first, stories = b.get("FIRSTFLOOR") or 0, b.get("BL_STY") or 0
        if first <= 0 or not 1 <= stories <= 3:
            continue
        a = addr.get(pin) or ("", "")
        when, price = sold.get(pin, (None, None))
        v = val.get(pin, (0, 0))
        out.append({"PIN": pin, "FIN_SQ_FT": round(first * stories), "YEAR_BUILT": b.get("YEARBUILT"),
                    "DWELL_TYPE": f"{stories:g} story", "SALE_DATE": when, "SALE_VALUE": price,
                    "CTU_NAME": a[1] or None, "ADDR": a[0] or None, "EMV_TOTAL": v[1] if v[0] == newest else None})
    return out


def fetch_stearns(fh) -> int:
    rows = stearns_rows(
        table_rows(STEARNS + "31", ["PRDISP", "BLDGTYPE", "FIRSTFLOOR", "BL_STY", "YEARBUILT"]),
        table_rows(STEARNS + "8", ["PIN", "StreetAddress", "City"]),
        table_rows(STEARNS + "20", ["Pin", "TaxYear", "TotalEmv"], "TaxYear >= %d" % (date.today().year)),
        table_rows(STEARNS + "17", ["PARCEL", "SALEDATE", "SALEPRICE"], "MKTVALID = '00' AND QU = 'G'"))
    for row in rows:
        fh.write(json.dumps(row) + "\n")
    return len(rows)


ISANTI = "https://wfs.schneidercorp.com/arcgis/rest/services/IsantiCountyMN_WFS/MapServer/0"
STEELE = "https://gis.steele.mn/server/rest/services/Tax_Parcel_Sales/MapServer/0"


def us_date(text) -> str | None:
    """'10/27/2014' -> '2014-10-27'."""
    from datetime import datetime
    try:
        return datetime.strptime(str(text or "").split(" ")[0], "%m/%d/%Y").date().isoformat()
    except ValueError:
        return None


def isanti_rows(rows) -> list[dict]:
    """Isanti County's public parcel layer carries the assessor's home size, year built and last sale."""
    out = []
    for r in rows:
        size, when, price = int(r.get("FIN_SQ_FT") or 0), us_date(r.get("SALE_DATE")), int(r.get("SALE_VALUE") or 0)
        if size > 0 and r.get("PIN"):
            out.append({"PIN": r["PIN"], "FIN_SQ_FT": size, "YEAR_BUILT": r.get("YEAR_BUILT"),
                        "SALE_DATE": when if price > 0 else None, "SALE_VALUE": price if when and price > 0 else None,
                        "CTU_NAME": str(r.get("City") or "").strip().title() or None,
                        "ADDR": " ".join(str(r.get("PropertyAddress") or "").split()) or None})
    return out


def steele_rows(rows) -> list[dict]:
    """Steele County publishes home size only on its sales layer: one row per sale, each carrying the
    home's current size and year built. So a home appears here once it has changed hands at least once.
    Size comes from the newest row; the sale shown is the newest one the county did not reject."""
    from datetime import datetime, timezone
    best: dict[str, dict] = {}
    for r in sorted(rows, key=lambda r: r.get("SALE_DATE") or 0):
        pin = r.get("PIN")
        if not pin:
            continue
        h = best.setdefault(pin, {"PIN": pin, "FIN_SQ_FT": 0, "YEAR_BUILT": None, "SALE_DATE": None, "SALE_VALUE": None, "ADDR": None})
        size = int(r.get("TOTAL_LIVING_AREA") or 0)
        if size > 0:
            h["FIN_SQ_FT"], h["YEAR_BUILT"] = size, r.get("YEARBUILT")
        if " ".join(str(r.get("PROPERTY_ADDRESS") or "").split()):
            h["ADDR"] = " ".join(str(r["PROPERTY_ADDRESS"]).split())
        price = int(r.get("ADJUSTED_SALE_AMOUNT") or 0)
        if price > 0 and r.get("SALE_DATE") and not str(r.get("COUNTY_REJECT_CODE") or "").strip():
            h["SALE_DATE"] = datetime.fromtimestamp(r["SALE_DATE"] / 1000, timezone.utc).date().isoformat()
            h["SALE_VALUE"] = price
    return [h for h in best.values() if h["FIN_SQ_FT"] > 0]


def fetch_layer(fh, url: str, fields: list[str], where: str, shape) -> int:
    meta = get_json(url, {"f": "json"})
    oid = meta.get("objectIdField") or next(
        (f["name"] for f in meta.get("fields", []) if f.get("type") == "esriFieldTypeOID"), "OBJECTID")
    rows = shape(table_rows(url, fields, where, oid))
    for row in rows:
        fh.write(json.dumps(row) + "\n")
    return len(rows)


# Counties whose own public layer fills in home size, joined to the state rows by parcel number.
COUNTY_LAYERS = {
    "Isanti": (ISANTI, ["PIN", "FIN_SQ_FT", "YEAR_BUILT", "SALE_DATE", "SALE_VALUE", "City", "PropertyAddress"],
               "FIN_SQ_FT > 0", isanti_rows),
    "Steele": (STEELE, ["PIN", "SALE_DATE", "ADJUSTED_SALE_AMOUNT", "COUNTY_REJECT_CODE", "YEARBUILT",
                        "TOTAL_LIVING_AREA", "PROPERTY_ADDRESS"], "1=1", steele_rows),
}


GOODHUE_PARCELS = "https://maps.co.goodhue.mn.us/server/rest/services/CountyDataGC/ParcelsAGOL/MapServer/0"
GOODHUE_APPRAISAL = ("https://services8.arcgis.com/81iGvYZfKpMfrgYJ/arcgis/rest/services/"
                     "Soft_Parcels_City_of_RedWing_WFL1/FeatureServer/14")


def goodhue_rows(parcels, appraisal) -> list[dict]:
    """Goodhue County is not in the state parcel file. Its own parcel layer gives each address and
    location; the county appraisal table (published through the City of Red Wing's map) gives value,
    class, home size and year built. Rows come out in the state file's field names.
    A parcel with two houses is left out. Owner names are never read."""
    from datetime import datetime
    homes: dict[str, list] = {}
    for r in appraisal:
        if int(r.get("LIVE_SQ_FT") or 0) > 0:
            homes.setdefault(pin_text(r.get("APPRCL")), []).append(r)
    out = []
    for p in parcels:
        a = homes.get(pin_text(p.get("PIN")), [])
        if len(a) != 1 or not str(p.get("C0HSENO1") or "").strip():
            continue
        a = a[0]
        try:
            when = datetime.strptime(str(p.get("C0SALEDT") or "").title(), "%d-%b-%Y").date().isoformat()
        except ValueError:
            when = None
        price = int(p.get("C0SALPRC") or 0)
        pt = p.get("_pt") or (None, None)
        stories = a.get("STORIES") or 0
        out.append({"COUNTY_PIN": pin_text(p["PIN"]), "ANUMBER": str(p["C0HSENO1"]).strip(), "ST_NAME": p.get("C0STRNM"),
                    "ST_POS_TYP": p.get("C0STRTP"), "ST_POS_DIR": p.get("C0STRDIR"),
                    "CTU_NAME": str(p.get("C0CITY") or "").strip().title(), "ZIP": p.get("C0ZIP"), "CO_NAME": "Goodhue",
                    "EMV_TOTAL": a.get("ESTTOTVAL"), "FIN_SQ_FT": a.get("LIVE_SQ_FT"), "YEAR_BUILT": a.get("YR_BUILT"),
                    "USECLASS1": a.get("TPCLS1_DSC"), "DWELL_TYPE": f"{stories:g} story" if stories else None,
                    "SALE_DATE": when if price > 0 else None, "SALE_VALUE": price if when and price > 0 else None,
                    "LON": pt[0], "LAT": pt[1]})
    return out


def pin_text(value) -> str:
    return re.sub(r"\.0$", "", str(value if value is not None else "")).strip()


def fetch_goodhue(out: Path) -> int:
    rows = goodhue_rows(
        table_rows(GOODHUE_PARCELS, ["PIN", "C0HSENO1", "C0STRNM", "C0STRTP", "C0STRDIR", "C0CITY", "C0ZIP", "C0SALEDT", "C0SALPRC"],
                   "C0HSENO1 IS NOT NULL", geom=True),
        table_rows(GOODHUE_APPRAISAL, ["APPRCL", "LIVE_SQ_FT", "YR_BUILT", "ESTTOTVAL", "TPCLS1_DSC", "STORIES"], "LIVE_SQ_FT > 0"))
    with out.open("w") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    return len(rows)


# Franklin County, Ohio (Columbus). The county auditor publishes every parcel nightly as a shapefile whose
# table already carries address, class, appraised value, finished living area, year built, last sale and a
# State Plane point. Only the table is read (no outlines); owner and mailing names are never copied out.
FRANKLIN_OH = "https://apps.franklincountyauditor.com/GIS_Shapefiles/CurrentExtracts/"
FRANKLIN_OH_CLASSES = {"510": "single family", "511": "single family", "512": "single family", "550": "condo"}
FRANKLIN_OH_FIELDS = ["PARCELID", "CVTTXDSCRP", "CLASSCD", "SITEADDRES", "ZIPCD", "SALEDATE", "SALEPRICE",
                      "HOMSTD", "RESFLRAREA", "RESYRBLT", "TOTVALUEBA", "X_COORD", "Y_COORD", "LNDVALUEBA", "ACRES"]


def ohio_place(district: str, zipcode) -> str:
    """Tax district -> the place a homeowner would name. 'CITY OF DUBLIN' -> 'Dublin', 'WASHINGTON TWP' ->
    'Washington Township', 'DUBLIN-WASH TWP' -> 'Dublin', 'GROVE CITY-PLEASANT TWP' -> 'Grove City'.
    Columbus (also 'COLUMBUS-HILLIARD CSD', 'COLS-PRAIRIE TWP') is too big for one file, so its homes are
    grouped by ZIP: 'Columbus (43214)'."""
    d = " ".join(str(district or "").upper().split())
    d = re.split(r"\s*[-/]\s*", d)[0]
    d = re.sub(r"^(CITY|VILLAGE|TOWNSHIP) OF ", "", d)
    d = re.sub(r"\s+(TWP|TOWNSHIP)\b.*$", " TOWNSHIP", d)
    d = re.sub(r"\s+(CORP|CORPORATION)\b.*$", "", d).strip()
    if not d:
        return ""
    d = {"CINTI": "CINCINNATI"}.get(d, d)
    if d in ("COLUMBUS", "COLS"):
        z = re.match(r"\s*(\d{5})", str(zipcode or ""))
        return f"Columbus ({z.group(1)})" if z else "Columbus"
    return d.title()


# Franklin's parcel file has no tax amounts. The Treasurer's rate sheet gives each taxing district's rate;
# the district is the first three digits of the parcel number. See oh_tax_rates.json.
try:
    FRANKLIN_OH_RATES = json.loads((Path(__file__).parent / "oh_tax_rates.json").read_text())["franklin-oh"]
except OSError:
    FRANKLIN_OH_RATES = {}


FRANKLIN_OUT = "https://apps.franklincountyauditor.com/Outside_User_Files/"


def franklin_pin(value) -> str:
    """'010-000001-00', '010-000001' or '01000000100' -> '01000000100' (the parcel file and the appraisal export differ)."""
    d = re.sub(r"\D", "", str(value or ""))
    return d + "00" if len(d) == 9 else d


def franklin_quality() -> dict[str, dict]:
    """Condition, grade and remodel / effective year from the auditor's newest monthly appraisal export
    (Dwelling.txt in a tab-delimited zip), keyed by the parcel number's digits. Empty if the export can't be read."""
    import csv
    import io
    try:
        def links(url):
            html = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read().decode("utf8", "replace")
            return [urllib.parse.urljoin(url, h) for h in re.findall(r'href="([^"]+)"', html, re.I)]
        url = None
        for year in (date.today().year, date.today().year - 1):
            try:
                folders = sorted(u for u in links(f"{FRANKLIN_OUT}{year}/") if "Appraisal" in urllib.parse.unquote(u))
            except OSError:
                continue
            for folder in reversed(folders):
                url = next((u for u in links(folder) if u.lower().endswith("tab-delimited.zip")), None)
                if url:
                    break
            if url:
                break
        if not url:
            print("  Franklin appraisal export: not found")
            return {}
        z = open_zip(url)
        member = next(n for n in z.namelist() if n.lower().rsplit("/", 1)[-1] in ("dwelling.txt", "dwelling.csv"))
        with z.open(member) as f:
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="latin-1", newline=""), delimiter="\t")
            cols = reader.fieldnames or []
            print(f"  Franklin appraisal export {member} columns: {cols[:80]}")
            pin = next(c for c in cols if re.search(r"par", c, re.I))
            find = {c.upper(): c for c in cols}
            rows = [{"pin": franklin_pin(r.get(pin)), **{k: r.get(find[k]) for k in
                     ("COND", "CDU", "GRADE", "YRBLT", "YRREMOD", "EFFYR") if k in find}} for r in reader]
        print(f"  Franklin appraisal export pins {[r['pin'] for r in rows[:3]]}")
        print(f"  Franklin appraisal export {urllib.parse.unquote(url)}: {len(rows)} dwellings, columns {cols[:60]}")
        cond = "CDU" if any(r.get("CDU") for r in rows[:2000]) else "COND"
        return dwelling_quality(rows, "pin", cond=cond, grade="GRADE", built="YRBLT", later=("YRREMOD", "EFFYR"))
    except Exception as e:  # noqa: BLE001  (the checker still builds without it)
        print(f"  Franklin appraisal export: FAILED {type(e).__name__}: {e}")
        return {}


def franklin_oh_rows(records, to_lonlat, quality=None) -> list[dict]:
    """Shapefile table rows -> rows in the Minnesota standard's field names that build_data.py reads."""
    out = []
    for r in records:
        kind = FRANKLIN_OH_CLASSES.get(str(r.get("CLASSCD") or "").strip())
        # Addresses can carry a stray unit token ('10 E WEBER $403 RD UNIT 403'); words starting with $ are dropped.
        m = re.match(r"\s*(\d+)\s+(\S.*)$", str(r.get("SITEADDRES") or ""))
        if not kind or not m or "-" in m.group(2)[:3]:  # '872 - 874 SUMMIT ST' is a range, not one house
            continue
        sale = r.get("SALEDATE")
        price = int(r.get("SALEPRICE") or 0)
        lon, lat = to_lonlat(r.get("X_COORD"), r.get("Y_COORD"))
        pid = str(r.get("PARCELID") or "").strip()
        out.append({"TOTAL_TAX": round(int(r.get("TOTVALUEBA") or 0) * FRANKLIN_OH_RATES.get(pid[:3], 0), 2),
                    "COUNTY_PIN": pid, "ANUMBER": m.group(1),
                    "ST_NAME": " ".join(w for w in m.group(2).split() if not w.startswith("$")),
                    "CTU_NAME": ohio_place(r.get("CVTTXDSCRP"), r.get("ZIPCD")),
                    "ZIP": str(r.get("ZIPCD") or "")[:5], "CO_NAME": "Franklin",
                    "EMV_TOTAL": int(r.get("TOTVALUEBA") or 0), "FIN_SQ_FT": int(r.get("RESFLRAREA") or 0),
                    "YEAR_BUILT": int(r.get("RESYRBLT") or 0), "USECLASS1": f"Res {kind}", "DWELL_TYPE": kind,
                    "SALE_DATE": sale.isoformat() if sale and price > 0 else None, "SALE_VALUE": price or None,
                    "HOMESTEAD": "Y" if str(r.get("HOMSTD") or "").upper() == "Y" else "N",
                    "LON": lon, "LAT": lat, "EMV_LAND": int(r.get("LNDVALUEBA") or 0),
                    "ACRES": 0 if kind == "condo" else round(float(r.get("ACRES") or 0), 4),
                    **(quality or {}).get(franklin_pin(pid), {})})
    return out


def fetch_franklin_oh(out: Path) -> int:
    import io
    import tempfile
    import zipfile
    import shapefile  # pyshp
    from pyproj import Transformer
    html = urllib.request.urlopen(urllib.request.Request(FRANKLIN_OH, headers=UA), timeout=120).read().decode("utf8", "replace")
    name = sorted(re.findall(r'HREF="[^"]*/(\d{8}_Parcel_Polygons\.zip)"', html, re.I))[-1]
    print(f"  Franklin County, Ohio: {name}")
    with tempfile.TemporaryFile() as tmp:
        with urllib.request.urlopen(urllib.request.Request(FRANKLIN_OH + name, headers=UA), timeout=1800) as r:
            while chunk := r.read(1 << 20):
                tmp.write(chunk)
        tmp.seek(0)
        z = zipfile.ZipFile(tmp)
        dbf = next(n for n in z.namelist() if n.lower().endswith(".dbf"))
        reader = shapefile.Reader(dbf=io.BytesIO(z.read(dbf)))
        want = [f for f in FRANKLIN_OH_FIELDS if f in {f[0] for f in reader.fields[1:]}]
        proj = Transformer.from_crs("EPSG:3735", "EPSG:4326", always_xy=True)  # Ohio South, US feet

        def to_lonlat(x, y):
            if not x or not y:
                return None, None
            lon, lat = proj.transform(float(x), float(y))
            return round(lon, 5), round(lat, 5)

        quality = franklin_quality()
        rows = franklin_oh_rows((rec.as_dict() for rec in reader.iterRecords(fields=want)), to_lonlat, quality)
        print(f"  Franklin homes with a condition: {sum(1 for r in rows if r.get('COND_SCALE'))} of {len(rows)}; "
              f"parcel pins {[franklin_pin(r['COUNTY_PIN']) for r in rows[:3]]}")
    with out.open("w") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    return len(rows)


# Hamilton County, Ohio (Cincinnati). The auditor posts two free spreadsheets: every parcel with its address,
# class, market value, taxes and last sale, and a building table with finished living area and year built.
# They are joined by parcel number. Neither has a map point, so homes are compared within their own
# neighbourhood file. Owner and mailing columns are never read.
HAMILTON_OH = "https://hcauditor.org/download/revalue/"
HAMILTON_OH_TAX = ["parcel_number", "prop_class_code", "area_description", "location_house_number",
                   "location_street_direction", "location_street_name", "location_street_suffix", "location_zip",
                   "tax_district_desc", "homestead_flag", "transfer_date", "sale_amount", "total_market_value",
                   "annual_taxes", "active_flag"]
HAMILTON_OH_BLDG = ["PARCELID", "LIVE_FSQFT", "YEARBUILT"]


def digits(value) -> str:
    """Parcel numbers arrive as text in one file and as a number in another: '0010001000200' and 10001000200."""
    return re.sub(r"\D", "", pin_text(value)).lstrip("0")


def hamilton_oh_rows(parcels, buildings, points=None) -> list[dict]:
    """Tax-file rows + building rows -> rows in the Minnesota standard's field names.
    A parcel with two buildings is left out. Cincinnati is split by the auditor's neighbourhood name."""
    size: dict[str, dict | None] = {}
    for b in buildings:
        key = digits(b.get("PARCELID"))
        if key:
            size[key] = None if key in size else b
    out = []
    for r in parcels:
        kind = FRANKLIN_OH_CLASSES.get(pin_text(r.get("prop_class_code")))
        b = size.get(digits(r.get("parcel_number")))
        num = pin_text(r.get("location_house_number"))
        if not kind or not b or not num.isdigit() or str(r.get("active_flag") or "Y").upper() == "N":
            continue
        place = ohio_place(r.get("tax_district_desc"), None)
        if place == "Cincinnati":
            hood = re.sub(r"[\s\d]+$", "", str(r.get("area_description") or "")).strip().title()
            # For a condominium the auditor's area name is the complex, which would make hundreds of tiny groups.
            place = "Cincinnati (condominiums)" if kind == "condo" else f"Cincinnati ({hood})" if hood else "Cincinnati"
        when = str(r.get("transfer_date") or "")[:10]
        price = int(float(r.get("sale_amount") or 0))
        pt = (points or {}).get(re.sub(r"[^0-9A-Z]", "", str(r.get("parcel_number") or "").upper()).lstrip("0"))
        if points is not None and not pt:
            continue
        out.append({"LON": pt[0] if pt else None, "LAT": pt[1] if pt else None,
                    "COUNTY_PIN": str(r.get("parcel_number")).strip(), "ANUMBER": num,
                    "ST_PRE_DIR": r.get("location_street_direction"), "ST_NAME": r.get("location_street_name"),
                    "ST_POS_TYP": r.get("location_street_suffix"), "CTU_NAME": place,
                    "ZIP": pin_text(r.get("location_zip"))[:5], "CO_NAME": "Hamilton",
                    "EMV_TOTAL": int(float(r.get("total_market_value") or 0)),
                    "TOTAL_TAX": float(r.get("annual_taxes") or 0),
                    "FIN_SQ_FT": int(float(b.get("LIVE_FSQFT") or 0)), "YEAR_BUILT": int(float(b.get("YEARBUILT") or 0)),
                    "USECLASS1": f"Res {kind}", "DWELL_TYPE": kind,
                    "SALE_DATE": when if price > 0 and re.match(r"\d{4}-\d\d-\d\d", when) else None,
                    "SALE_VALUE": price or None,
                    "HOMESTEAD": "Y" if str(r.get("homestead_flag") or "").upper() == "Y" else "N"})
    return out


def xlsx_rows(url: str, want: list[str]):
    """Rows of the first sheet of a spreadsheet on the web, as dicts holding only the wanted columns."""
    import tempfile
    import openpyxl
    with tempfile.TemporaryFile() as tmp:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=1800) as r:
            while chunk := r.read(1 << 20):
                tmp.write(chunk)
        tmp.seek(0)
        rows = openpyxl.load_workbook(tmp, read_only=True).worksheets[0].iter_rows(values_only=True)
        header = [str(h or "").strip() for h in next(rows)]
        keep = [(i, h) for i, h in enumerate(header) if h in want]
        for row in rows:
            yield {h: row[i] if i < len(row) else None for i, h in keep}


def fetch_hamilton_oh(out: Path) -> int:
    buildings = list(xlsx_rows(HAMILTON_OH + "bldginfo.xlsx", HAMILTON_OH_BLDG))
    points = ohio_points("Hamilton")
    print(f"  Hamilton map points: {len(points)}")
    rows = hamilton_oh_rows(xlsx_rows(HAMILTON_OH + "Monthly_tax_information.xlsx", HAMILTON_OH_TAX), buildings, points)
    with out.open("w") as fh:
        for row in rows:
            fh.write(json.dumps(row, default=str) + "\n")
    return len(rows)


# Ramsey County sends the state last year's values (the state file held the 2025 assessment in December 2026), but its
# own parcel layer carries the current assessment and its year (EMVYear), with home size, year built and last sale.
# So Ramsey's rows come whole from the county. Owner, taxpayer and homestead names are never requested.
RAMSEY = "https://gis.ramseycountymn.gov/server/rest/services/Cadastral/CAD_AttributedParcelPoly_ViewOnly/FeatureServer/0"
RAMSEY_FIELDS = ["ParcelID", "BuildingNumber", "StreetPrefixDirection", "StreetName", "StreetSuffixType", "StreetSuffixDirection",
                 "Unit", "SiteCityName", "SiteZIP5", "EMVYear", "EMVTotal", "TotalTax", "TotalTax1", "UseType1", "DwellingType",
                 "HomesteadYN", "LivingAreaSquareFeet", "YearBuilt", "LastSaleDate", "SalePrice", "Latitude", "Longitude"]


def any_date(value) -> str | None:
    """A date as the layer gives it (milliseconds, '2024-05-31...' or '5/31/2024') -> '2024-05-31'."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return epoch_date(value)
    text = str(value).strip()
    m = re.match(r"(\d{4})-?(\d{2})-?(\d{2})", text)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}" if m else None


def ramsey_rows(rows):
    for r in rows:
        price = dollars(r.get("SalePrice"))
        when = any_date(r.get("LastSaleDate"))
        yield {"COUNTY_PIN": str(r.get("ParcelID") or "").strip(), "ANUMBER": str(r.get("BuildingNumber") or "").strip(),
               "ST_PRE_DIR": r.get("StreetPrefixDirection"), "ST_NAME": r.get("StreetName"),
               "ST_POS_TYP": r.get("StreetSuffixType"), "ST_POS_DIR": r.get("StreetSuffixDirection"),
               "SUB_ID1": r.get("Unit"), "CTU_NAME": " ".join(str(r.get("SiteCityName") or "").split()).title(),
               "ZIP": str(r.get("SiteZIP5") or "")[:5], "CO_NAME": "Ramsey", "EMV_TOTAL": dollars(r.get("EMVTotal")),
               # The newest year's tax is not set until the spring; last year's bill stands in for the estimate.
               "TOTAL_TAX": float(r.get("TotalTax") or r.get("TotalTax1") or 0),
               "FIN_SQ_FT": dollars(r.get("LivingAreaSquareFeet")), "YEAR_BUILT": dollars(r.get("YearBuilt")),
               "USECLASS1": r.get("UseType1"), "DWELL_TYPE": r.get("DwellingType"),
               "SALE_DATE": when if price > 0 else None, "SALE_VALUE": price if when and price > 0 else None,
               "HOMESTEAD": r.get("HomesteadYN"), "LAT": r.get("Latitude"), "LON": r.get("Longitude"),
               "VALUE_YEAR": dollars(r.get("EMVYear")) or None}


def fetch_ramsey(out: Path) -> int:
    return write_rows(out, ramsey_rows(table_rows(RAMSEY, RAMSEY_FIELDS, "EMVTotal > 0 AND LivingAreaSquareFeet > 0")))


# Counties that are not in the state parcel file at all: their rows come whole from local sources.
STANDALONE = {"Ramsey": fetch_ramsey, "Goodhue": fetch_goodhue, "Franklin OH": fetch_franklin_oh, "Hamilton OH": fetch_hamilton_oh}


# ---- Ohio counties that publish a parcel layer with value, home size and year built -------------------------
# Each entry: the layer, the fields to read (never owner or mailing names) and how to turn one row into the
# common shape. Rows come out in the Minnesota standard's field names, which build_data.py reads.

def oh_kind(luc) -> str | None:
    """Ohio land use codes: 510-512 one-family homes, 550 condominium units (some counties write 5100, 5500)."""
    code = re.sub(r"\D", "", pin_text(luc))[:3]
    return "single family" if code in ("510", "511", "512") else "condo" if code == "550" else None


def any_date(v) -> str | None:
    """A sale date given as epoch milliseconds, YYYY-MM-DD... or M/D/YYYY text, as YYYY-MM-DD."""
    t = str(v or "").strip()
    if re.fullmatch(r"-?\d{9,}(\.\d+)?", t):
        return epoch_date(t)
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)", t) or None
    if m:
        return m.group(0)
    m = re.fullmatch(r"((?:19|20)\d\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])", t)  # YYYYMMDD (Craven NC sales)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", t)
    return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}" if m else None


def epoch_date(ms) -> str | None:
    from datetime import datetime, timezone
    try:
        return datetime.fromtimestamp(float(ms) / 1000, timezone.utc).date().isoformat() if ms else None
    except (ValueError, OverflowError, OSError):
        return None


def oh_row(county: str, pin, address, city, zipcode, luc, value, size, year, tax=None, sale_ms=None, price=None, pt=None,
           value_year=None, land=None, acres=None):
    kind = oh_kind(luc)
    m = re.match(r"\s*(\d+)\s+(\S.*)$", " ".join(str(address or "").split()))
    if not kind or not m or not pin:
        return None
    price = int(float(price or 0))
    when = epoch_date(sale_ms)
    pt = pt or (None, None)
    return {"COUNTY_PIN": str(pin).strip(), "ANUMBER": m.group(1), "ST_NAME": m.group(2),
            "CTU_NAME": " ".join(str(city or "").split()).title(), "ZIP": pin_text(zipcode)[:5], "CO_NAME": county,
            "EMV_TOTAL": int(float(value or 0)), "TOTAL_TAX": float(tax or 0), "FIN_SQ_FT": int(float(size or 0)),
            "YEAR_BUILT": int(float(year or 0)) if str(year or "").strip() else 0,
            "USECLASS1": f"Res {kind}", "DWELL_TYPE": kind,
            "SALE_DATE": when if price > 0 else None, "SALE_VALUE": price if when and price > 0 else None,
            "LON": pt[0], "LAT": pt[1], "VALUE_YEAR": int(float(value_year)) if str(value_year or "").strip() else None,
            "EMV_LAND": int(float(land or 0)), "ACRES": 0 if kind == "condo" else acres_num(acres)}


def city_zip(text) -> tuple[str, str]:
    """'GALENA, OH 43021' or 'BELLBROOK OH 45305' -> ('GALENA', '43021')."""
    m = re.match(r"\s*(.*?)[,\s]+OH\b[\s,]*(\d{5})?", str(text or ""), re.I)
    return (m.group(1).strip(), m.group(2) or "") if m else ("", "")


def licking_rows(rows):
    for r in rows:
        yield oh_row("Licking", r.get("Parcel"), r.get("SiteAddress"), r.get("SitePostalCity"), r.get("SitePostalZip"),
                     r.get("LUC"), r.get("MarketTotalValue"), r.get("LivingAreaSqFt"), r.get("YearBuilt"),
                     sale_ms=r.get("T1Date"), price=r.get("T1SaleAmount") if str(r.get("T1Valid") or "").upper() == "Y" else 0,
                     pt=r.get("_pt"))


def greene_rows(rows):
    for r in rows:
        if int(r.get("Card") or 1) != 1:  # a second building on the parcel repeats the parcel's value
            continue
        yield oh_row("Greene", r.get("Parcel_Number"), r.get("Property_Address"), r.get("Address_City"),
                     r.get("Address_ZipCode"), r.get("Land_Use_Code"), r.get("Appraised_Total"), r.get("Living_Area"),
                     r.get("Year_Built"), tax=r.get("Total_Taxes"), sale_ms=r.get("Sale_Date"),
                     price=r.get("Sale_Price") if r.get("Valid_Sale") else 0, pt=r.get("_pt"), value_year=r.get("Tax_Year"))


CLERMONT_SHORT = {"WAS": "WASHINGTON", "WAY": "WAYNE", "WMSBG": "WILLIAMSBURG", "WMSBURG": "WILLIAMSBURG"}


def clermont_place(district) -> str:
    """'GOSHEN TWP / GOSHEN LSD' -> 'Goshen Township'; 'LOVELANDCITY-MIAMITWP-LOVELANDCSD' -> 'Loveland';
    'BATAVIA VILL/CLE NESTRN LSD' -> 'Batavia'; 'BATAVIA TWP BATAVIA LSD' -> 'Batavia Township'; 'WAS TWP' -> 'Washington Township'."""
    d = re.split(r"\s*[-/]\s*", " ".join(str(district or "").upper().split()))[0]
    m = re.match(r"(.+?)\s*(TWP|TOWNSHIP|CITY|VILLAGE|VILL|VIL|CORP)\b", d)
    name, kind = (m.group(1).strip(), m.group(2)) if m else (d, "")
    name = CLERMONT_SHORT.get(name, name)
    return (name + (" TOWNSHIP" if kind in ("TWP", "TOWNSHIP") else "")).title()


def clermont_rows(rows):
    for r in rows:
        if int(r.get("CARD_") or 1) != 1:
            continue
        addr = " ".join(str(r.get(k) or "").strip() for k in ("ADRNO", "ADRDIR", "ADRSTR", "ADRSUF"))
        yield oh_row("Clermont", r.get("PIN"), addr, clermont_place(r.get("DISTRICT")), "", r.get("LAND_USE"),
                     r.get("APRTOT"), r.get("SQ_FT"), r.get("YRBLT"), sale_ms=r.get("SALESDATE"),
                     price=r.get("PRICE") if str(r.get("SALETYPE") or "").upper() == "LAND & BUILDING" else 0, pt=r.get("_pt"))


UNION_FIX = {"MARSYVILLE": "MARYSVILLE", "IRWON": "IRWIN", "MT VICTORY": "MOUNT VICTORY"}


def union_city(city) -> str:
    """The county types the city by hand: 'PLAIN CITY OH', 'DUBLIN OHIO', 'MARYSVILLE 9107', 'MARSYVILLE'."""
    c = re.sub(r"[^A-Z ]", " ", str(city or "").upper())
    c = " ".join(re.sub(r"\b(OH|OHIO)\b", " ", c).split())
    return UNION_FIX.get(c, c)


def union_rows(rows):
    """A city the county left blank or cut short ('OH', 'WEST') takes the city most homes in its ZIP use."""
    from collections import Counter
    rows = list(rows)
    seen: Counter = Counter()
    by_zip: dict[str, Counter] = {}
    for r in rows:
        z = re.search(r"(\d{5})\s*$", str(r.get("ZipCode") or ""))
        r["_zip"], r["_city"] = (z.group(1) if z else ""), union_city(r.get("city"))
        seen[r["_city"]] += 1
        if r["_zip"] and r["_city"]:
            by_zip.setdefault(r["_zip"], Counter())[r["_city"]] += 1
    for r in rows:
        best = by_zip.get(r["_zip"])
        top = best.most_common(1)[0][0] if best else ""
        city = r["_city"]
        if top and (not city or seen[city] < 20 and top.startswith(city) or seen[city] < 5):
            city = top
        if not city:
            continue
        row = oh_row("Union", r.get("ParcelNo"), r.get("Address"), city, r["_zip"],
                     r.get("PARCELCLASS"), r.get("appraisedTotalValue"), r.get("LivingArea"), r.get("yearBuilt"),
                     tax=float(r.get("netTax1H") or 0) + float(r.get("netTax2H") or 0), sale_ms=r.get("saleDate"),
                     price=r.get("salePrice") if r.get("isValidSale") else 0, pt=r.get("_pt"),
                     land=r.get("appraisedLandValue"), acres=r.get("Acreage"))
        if row:  # Union gives a remodel year but no condition or grade
            row["EFF_YEAR"] = eff_year(r.get("yearBuilt"), r.get("yearRemodeled"))
        yield row


def fairfield_rows(rows):
    """Fairfield's layer has no city for the property, only the tax mailing ZIP. Where the bill goes to the
    property itself that ZIP is the home's; each map area then takes the ZIP most of its homes share."""
    from collections import Counter
    rows = list(rows)
    area: dict[str, Counter] = {}
    for r in rows:
        z = pin_text(r.get("MZIP1"))[:5]
        if z.isdigit() and " ".join(str(r.get("PADDR1") or "").split()) == " ".join(str(r.get("MADDR1") or "").split()):
            area.setdefault(str(r.get("MAPNUM")), Counter())[z] += 1
    for r in rows:
        best = area.get(str(r.get("MAPNUM")))
        if not best:
            continue
        z = best.most_common(1)[0][0]
        yield oh_row("Fairfield", r.get("PARID") or r.get("PIN"), r.get("PADDR1"), None, z, r.get("LUC"), r.get("APPRVAL"),
                     r.get("SFLA"), r.get("YRBLT"), sale_ms=r.get("SALEDT"), price=r.get("PRICE"), pt=r.get("_pt"))


def cuyahoga_rows(rows):
    """Cuyahoga publishes a home's age rather than the year it was built; some rows may carry the year itself."""
    for r in rows:
        if int(r.get("res_bldg_count") or 0) > 1:
            continue
        age = int(float(r.get("max_age") or 0))
        year = age if age > 1700 else (int(r.get("cur_tax_year") or date.today().year) - age if age > 0 else 0)
        addr = " ".join(str(r.get(k) or "").strip() for k in ("parcel_addr", "parcel_predir", "parcel_street", "parcel_suffix"))
        unit = str(r.get("parcel_unit") or "").strip()
        yield oh_row("Cuyahoga", r.get("parcel_id"), addr + (f" UNIT {unit}" if unit else ""), r.get("parcel_city"),
                     r.get("parcel_zip"), r.get("tax_luc"), r.get("tax_market_total"), r.get("total_res_liv_area"), year,
                     tax=r.get("net_tax_total"), sale_ms=r.get("last_transfer_date"), price=r.get("last_sales_amount"),
                     pt=r.get("_pt"), value_year=r.get("cur_tax_year"),
                     # The layer gives land and total only as taxable (35%) figures; land keeps its share of the market total.
                     land=round(float(r.get("tax_market_total") or 0) * float(r.get("gross_certified_land") or 0)
                                / float(r.get("gross_certified_total") or 1)) if r.get("gross_certified_total") else 0,
                     acres=r.get("parcel_acreage"))


def delaware_rows(proposed, parcels):
    """Delaware County publishes two layers. One has each parcel's number, class, living area and both its
    current and its proposed 2026 value; the other has year built, taxes and the last sale but no parcel number,
    so the two are matched on the full address. The value used is the county roll's own once it has moved off
    last year's number, and the proposed 2026 value until then."""
    extra: dict[str, dict | None] = {}
    for p in parcels:
        key = " ".join(f"{p.get('ADDR1') or ''} {p.get('ADDR2') or ''}".upper().split())
        if key:
            extra[key] = None if key in extra else p
    for r in proposed:
        full = " ".join(str(r.get("FullAddress") or "").upper().split())
        p = extra.get(full) or {}
        first = " ".join(str(p.get("ADDR1") or "").upper().split())
        if first and full.startswith(first + " "):  # the other layer says where the street ends and the city starts
            street, rest = first, full[len(first):]
        else:  # otherwise take the last word before the comma as the city
            m = re.match(r"(.*)\s+(\S+,\s*OH\s+\d{5})$", full)
            if not m:
                continue
            street, rest = m.group(1), m.group(2)
        city, zipcode = city_zip(rest)
        current, roll = float(r.get("CurrentValue") or 0), float(p.get("MARKET_TOT") or 0)
        value = roll if roll and roll != current else float(r.get("ProposedValue") or 0) or current
        yield oh_row("Delaware", r.get("PARCEL_NO"), street, city, zipcode, r.get("ClassCode"), value,
                     r.get("FinishedLivingArea") or p.get("SQFT"), p.get("YRBUILT"), tax=p.get("ANNUALTAX"),
                     sale_ms=p.get("SALE_DATE"), price=p.get("SALE_AMNT"), pt=r.get("_pt"))


OHIO_LAYERS = {
    "Licking OH": (licking_rows, [("https://gis.lickingcounty.gov/server/rest/services/Auditor/Parcels/FeatureServer/0",
                   ["Parcel", "SiteAddress", "SitePostalCity", "SitePostalZip", "LUC", "MarketTotalValue", "LivingAreaSqFt",
                    "YearBuilt", "T1Date", "T1SaleAmount", "T1Valid"], "LivingAreaSqFt > 0", True)]),
    "Greene OH": (greene_rows, [("https://gis.greenecountyohio.gov/webgis2/rest/services/OpenData/OpenData/MapServer/1",
                  ["Parcel_Number", "Property_Address", "Address_City", "Address_ZipCode", "Land_Use_Code", "Appraised_Total",
                   "Living_Area", "Year_Built", "Total_Taxes", "Sale_Date", "Sale_Price", "Valid_Sale", "Card", "Tax_Year"],
                  "Living_Area > 0", True)]),
    "Fairfield OH": (fairfield_rows, [("https://services2.arcgis.com/L7YSCDUQyC7Biss6/arcgis/rest/services/ParcelBoundaries/FeatureServer/0",
                     ["PARID", "PIN", "PADDR1", "MADDR1", "MZIP1", "MAPNUM", "LUC", "APPRVAL", "SFLA", "YRBLT", "SALEDT", "PRICE"],
                     "SFLA > 0", True)]),
    "Cuyahoga OH": (cuyahoga_rows, [("https://gis.cuyahogacounty.gov/server/rest/services/CCFO/Parcel_Fabric_Taxparcels/FeatureServer/0",
                    ["parcel_id", "parcel_addr", "parcel_predir", "parcel_street", "parcel_suffix", "parcel_unit", "parcel_city",
                     "parcel_zip", "tax_luc", "tax_market_total", "net_tax_total", "total_res_liv_area", "max_age",
                     "res_bldg_count", "cur_tax_year", "last_transfer_date", "last_sales_amount",
                     "gross_certified_land", "gross_certified_total", "parcel_acreage"],
                    "total_res_liv_area > 0", True)]),
    "Clermont OH": (clermont_rows, [("https://maps.clermontcountyohio.gov/server/rest/services/WMAS/Parcels/MapServer/0",
                    ["PIN", "ADRNO", "ADRDIR", "ADRSTR", "ADRSUF", "DISTRICT", "LAND_USE", "APRTOT", "SQ_FT", "YRBLT",
                     "SALETYPE", "PRICE", "SALESDATE", "CARD_"], "SQ_FT > 0 AND APRBLDG > 0", True)]),
    "Union OH": (union_rows, [("https://www7.co.union.oh.us/unioncountyohio/rest/services/ParcelAllSaleinfoBuildingInfo/MapServer/1",
                 ["ParcelNo", "Address", "city", "ZipCode", "PARCELCLASS", "appraisedTotalValue", "LivingArea", "yearBuilt",
                  "netTax1H", "netTax2H", "saleDate", "salePrice", "isValidSale", "appraisedLandValue", "Acreage",
                  "yearRemodeled"],
                 "LivingArea > 0", True)]),
    "Delaware OH": (delaware_rows, [("https://services2.arcgis.com/ziXVKVy3BiopMCCU/arcgis/rest/services/ParcelsProposedValue/FeatureServer/0",
                    ["PARCEL_NO", "FullAddress", "ClassCode", "CurrentValue", "ProposedValue", "FinishedLivingArea"],
                    "FinishedLivingArea > 0", True),
                   ("https://services2.arcgis.com/ziXVKVy3BiopMCCU/arcgis/rest/services/Parcel/FeatureServer/0",
                    ["ADDR1", "ADDR2", "MARKET_TOT", "ANNUALTAX", "YRBUILT", "SALE_DATE", "SALE_AMNT", "SQFT"],
                    "SQFT > 0", False)]),
}


def fetch_ohio_layer(name: str):
    def run(out: Path) -> int:
        shape, sources = OHIO_LAYERS[name]
        tables = []
        for url, fields, where, geom in sources:
            meta = get_json(url, {"f": "json"})
            oid = meta.get("objectIdField") or next(
                (f["name"] for f in meta.get("fields", []) if f.get("type") == "esriFieldTypeOID"), "OBJECTID")
            tables.append(table_rows(url, fields, where, oid, page=min(2000, meta.get("maxRecordCount") or 1000), geom=geom))
        n = 0
        with out.open("w") as fh:
            for row in shape(*tables):
                if row:
                    fh.write(json.dumps(row) + "\n")
                    n += 1
        return n
    return run


STANDALONE.update({name: fetch_ohio_layer(name) for name in OHIO_LAYERS})


# ---- Ohio counties that post their appraisal files as plain downloads (no map layer) ---------------------------
# Location comes from the State of Ohio's parcel layer, matched by parcel number. Owner columns are never read.
OHIO_PARCELS = "https://services2.arcgis.com/MlJ0G8iWUyC7jAmu/arcgis/rest/services/OhioStatewidePacels_full_view/FeatureServer/0"
SUMMIT_OH = "https://fiscaloffice.summitoh.net/sites/default/files/assets/forms/"
STARK_OH = "https://scwebnet.starkcountyohio.gov/cama_public/cama_data_stark_oh.zip"
MONTHS = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def pin_key(value) -> str:
    return re.sub(r"[^0-9A-Z]", "", str(value or "").upper()).lstrip("0")


def ohio_points(county: str) -> dict[str, tuple[float, float]]:
    """Parcel number -> (lon, lat) for one county, from the state layer. Asks for each parcel's centre point only
    (lighter than outlines, and outlines of some counties fail on the server); pages shrink if a page fails."""
    pts, last, page = {}, -1, 2000
    while True:
        params = {"where": f"County = '{county}' AND OBJECTID > {last}", "outFields": "OBJECTID,LocalParcelID",
                  "orderByFields": "OBJECTID", "resultRecordCount": page, "returnGeometry": "false",
                  "returnCentroid": "true", "outSR": 4326, "f": "json"}
        try:
            feats = get_json(OHIO_PARCELS + "/query", params, tries=2).get("features", [])
        except Exception:
            if page <= 50:
                last += 50  # skip a stretch the server cannot return
                continue
            page //= 4
            continue
        if not feats:
            return pts
        if not pts and not any(f.get("centroid") for f in feats):  # server gave no centre points: use outlines
            return {pin_key(r["LocalParcelID"]): r["_pt"]
                    for r in table_rows(OHIO_PARCELS, ["LocalParcelID"], f"County = '{county}'", geom=True)
                    if r.get("_pt") and r.get("LocalParcelID")}
        for f in feats:
            c, pid = f.get("centroid"), f["attributes"].get("LocalParcelID")
            if c and pid:
                pts[pin_key(pid)] = (round(c["x"], 5), round(c["y"], 5))
        last = feats[-1]["attributes"]["OBJECTID"]


def oracle_date(text) -> str | None:
    """'30-DEC-2010' or '15-DEC-19' -> '2010-12-30'."""
    m = re.match(r"(\d{1,2})-([A-Z]{3})-(\d{2,4})$", str(text or "").strip().upper())
    if not m or m.group(2) not in MONTHS:
        return None
    y = int(m.group(3))
    if y < 100:
        y += 2000 if y <= date.today().year % 100 else 1900
    return f"{y:04d}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}"


def open_zip(url: str):
    import tempfile
    import zipfile
    tmp = tempfile.TemporaryFile()
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=1800) as r:
        while chunk := r.read(1 << 20):
            tmp.write(chunk)
    tmp.seek(0)
    return zipfile.ZipFile(tmp)


def zip_csv(z, member: str, want: list[str]):
    """Rows of one CSV inside a zip, as dicts holding only the wanted columns (by heading position)."""
    import csv
    import io
    name = next(n for n in z.namelist() if n.lower() == member.lower())
    with z.open(name) as raw:
        rd = csv.reader(io.TextIOWrapper(raw, encoding="latin-1", newline=""))
        header = [h.strip() for h in next(rd)]
        keep = [(header.index(w), w) for w in want]
        for row in rd:
            yield {w: (row[i].strip() if i < len(row) else "") for i, w in keep}


def latest_sale(rows, pin: str, when: str, price: str) -> dict[str, tuple[str, int]]:
    best: dict[str, tuple[str, int]] = {}
    for r in rows:
        d, amount = oracle_date(r.get(when)), dollars(r.get(price))
        if d and amount > 1000 and d > best.get(r[pin], ("", 0))[0]:
            best[r[pin]] = (d, amount)
    return best


def download_row(county, pin, num, street, city, zipcode, luc, value, size, year, sale, pt, value_year=None):
    """One home in the Minnesota standard's field names. Homes with no map point are left out,
    because the comparison is with the nearest similar homes."""
    kind = oh_kind(luc)
    num = str(num or "").strip()
    street = " ".join(str(street or "").split())
    if not kind or not num.isdigit() or not street or not pt or dollars(size) <= 0 or dollars(value) <= 0:
        return None
    return {"COUNTY_PIN": str(pin).strip(), "ANUMBER": num, "ST_NAME": street,
            "CTU_NAME": " ".join(str(city or "").split()).title(), "ZIP": str(zipcode or "")[:5], "CO_NAME": county,
            "EMV_TOTAL": dollars(value), "TOTAL_TAX": 0.0, "FIN_SQ_FT": dollars(size), "YEAR_BUILT": dollars(year),
            "USECLASS1": f"Res {kind}", "DWELL_TYPE": kind,
            "SALE_DATE": sale[0] if sale else None, "SALE_VALUE": sale[1] if sale else None,
            "LON": pt[0], "LAT": pt[1], "VALUE_YEAR": dollars(value_year) or None}


def one_building(rows, pin: str, size: str, year: str) -> dict[str, tuple[int, int] | None]:
    """Parcel -> (size, year built); a parcel with two houses is marked None and left out."""
    out: dict[str, tuple[int, int] | None] = {}
    for r in rows:
        area = dollars(r.get(size))
        if area > 0:
            out[r[pin]] = None if r[pin] in out else (area, dollars(r.get(year)))
    return out


# Summit's file cuts city names at 11 letters and leaves some blank; the ZIP code fills the blanks.
SUMMIT_NAMES = {"CUYAHOGA FA": "Cuyahoga Falls", "MUNROE FALL": "Munroe Falls", "BOSTON HEIG": "Boston Heights",
                "CANAL FULTO": "Canal Fulton", "COVENTRY TO": "Coventry Township", "MARSHALLVIL": "Marshallville",
                "NORTH CANTO": "North Canton", "E BARBERTON": "Barberton"}
SUMMIT_ZIPS = {"44056": "Macedonia", "44067": "Northfield", "44087": "Twinsburg", "44223": "Cuyahoga Falls",
               "44224": "Stow", "44236": "Hudson", "44278": "Tallmadge", "44286": "Richfield", "44312": "Akron",
               "44321": "Copley", "44333": "Fairlawn"}


# Summit's December 2026 file labels every value tax year 2027 (TAXYR), the year the Fiscal Office is now working on.
# Its values were set in the 2026 reappraisal (calculated June to September 2026, COSTDATE) and 2027 is not an update
# year, so a value last calculated by September 30, 2026 is the tax year 2026 value. One recalculated later (about
# 0.3% of parcels in December 2026) may already be a 2027 change, so it is marked 2027 and left out of comparisons.
SUMMIT_SET_BY = "2026-09-30"


def summit_value_year(v: dict) -> int:
    when = oracle_date(v.get("COSTDATE"))
    return 2026 if dollars(v.get("TAXYR")) == 2027 and when and when <= SUMMIT_SET_BY else dollars(v.get("TAXYR"))


def summit_rows(parcels, dwellings, values, sales, points):
    """Summit's parcel file has more values than headings after the notes columns, so ZIP and city are read
    from where they actually sit (under the USER2 and UDATE1 headings)."""
    dwellings = list(dwellings)
    bldg = one_building(dwellings, "PARCEL", "SFLA", "YRBLT")
    # CDU = condition and desirability ('AV', 'GD'); the GRADE column is blank for nearly every home, so it is not used.
    quality = dwelling_quality(dwellings, "PARCEL", cond="CDU", built="YRBLT")
    worth: dict[str, tuple[tuple[int, int], int]] = {}
    for v in values:
        rank = (dollars(v.get("TAXYR")), dollars(v.get("SEQ")))
        if rank >= worth.get(v["PARCEL"], ((0, -1), 0))[0]:
            worth[v["PARCEL"]] = (rank, dollars(v.get("APRLAND")) + dollars(v.get("APRBLDG")), summit_value_year(v),
                                  dollars(v.get("APRLAND")))
    sold = latest_sale(sales, "PARCEL", "SALEDATE", "PRICE")
    for p in parcels:
        b = bldg.get(p["PARCEL"])
        if not b:
            continue
        zipcode = p.get("USER2", "")
        street = " ".join(x for x in (p.get("ADRDIR"), p.get("ADRSTR"), p.get("ADRSUF")) if x)
        city = p.get("UDATE1", "").strip().upper()
        city = SUMMIT_NAMES.get(city, city) or SUMMIT_ZIPS.get(zipcode, "")
        w = worth.get(p["PARCEL"], ((0, 0), 0, 0, 0))
        row = download_row("Summit", p["PARCEL"], p.get("ADRNO"), street, city,
                           zipcode if re.fullmatch(r"\d{5}", zipcode) else "", p.get("LUC"),
                           w[1], b[0], b[1], sold.get(p["PARCEL"]), points.get(pin_key(p["PARCEL"])), w[2])
        if row:
            row["EMV_LAND"] = w[3]
            row["ACRES"] = 0 if row["DWELL_TYPE"] == "condo" else acres_num(p.get("ACRES"))
            row.update(quality.get(str(p["PARCEL"]).strip(), {}))
        yield row


def fetch_summit_oh(out: Path) -> int:
    points = ohio_points("Summit")
    print(f"  Summit map points: {len(points)}")
    rows = summit_rows(
        zip_csv(open_zip(SUMMIT_OH + "SC705_PARDAT_7.zip"), "SC705_PARDAT.CSV",
                ["PARCEL", "ADRNO", "ADRDIR", "ADRSTR", "ADRSUF", "LUC", "USER2", "UDATE1", "ACRES"]),
        zip_csv(open_zip(SUMMIT_OH + "SC710_DWELL_8.zip"), "SC710_DWELL.CSV", ["PARCEL", "SFLA", "YRBLT", "CDU"]),
        zip_csv(open_zip(SUMMIT_OH + "SC704_APRVAL_7.zip"), "SC704_APRVAL.CSV", ["PARCEL", "TAXYR", "SEQ", "APRLAND", "APRBLDG", "COSTDATE"]),
        zip_csv(open_zip(SUMMIT_OH + "SC706_SALES_8.zip"), "SC706_SALES.CSV", ["PARCEL", "SALEDATE", "PRICE"]), points)
    return write_rows(out, rows)


TWO_WORD_TOWNS = {"NORTH", "EAST", "WEST", "SOUTH", "CANAL", "BEACH", "MINERAL", "NEW", "MOUNT"}


def stark_address(text) -> tuple[str, str, str, str]:
    """' 2558 PROSPECT ST NE CANTON OH 44721 ' -> ('2558', 'PROSPECT ST NE', 'CANTON', '44721')."""
    m = re.match(r"(\d+)\s+(.+?)\s+OH\s+(\d{5})", " ".join(str(text or "").split()))
    if not m:
        return "", "", "", ""
    words = m.group(2).split()
    take = 2 if len(words) > 2 and words[-2] in TWO_WORD_TOWNS else 1
    if len(words) <= take or words[-1] in TWO_WORD_TOWNS:
        return "", "", "", ""
    return m.group(1), " ".join(words[:-take]), " ".join(words[-take:]), m.group(3)


def stark_rows(base, buildings, transfers, points):
    buildings = list(buildings)
    bldg = one_building(buildings, "PARCEL_ID", "LIVING_AREA_SQ_FT", "ACT_YR_BUILT")
    quality = dwelling_quality(buildings, "PARCEL_ID", cond="CONDITION", grade="QUAL_GRADE", built="ACT_YR_BUILT",
                               later=("EFF_YR_BUILT",))
    sold = latest_sale(transfers, "PARCEL_ID", "TRANSFER_DATE", "STATED_VALUE")
    for p in base:
        b = bldg.get(p["PARCEL_ID"])
        if not b or p.get("ROLL_TYPE") != "RP_OH":
            continue
        num, street, city, zipcode = stark_address(p.get("SITUS_ADDRESS"))
        row = download_row("Stark", p["PARCEL_ID"], num, street, city, zipcode, p.get("USE_CODE"), p.get("APPR_TOTAL_VAL"),
                           b[0], b[1], sold.get(p["PARCEL_ID"]), points.get(pin_key(p["PARCEL_ID"])), p.get("TAX_YEAR"))
        if row:
            row["EMV_LAND"] = dollars(p.get("APPR_LAND_VAL"))
            row["ACRES"] = 0 if row["DWELL_TYPE"] == "condo" else acres_num(p.get("TOTAL_ACRES"))
            row.update(quality.get(str(p["PARCEL_ID"]).strip(), {}))
            # The file gives each parcel's effective rate in mills. Tax = 35% of value x rate, less the state's
            # non-business credit (about 8% for most homes).
            try:
                row["TOTAL_TAX"] = round(row["EMV_TOTAL"] * 0.35 * float(p.get("EFFECTIVE_RATE") or 0) / 1000 * 0.92, 2)
            except ValueError:
                pass
        yield row


def fetch_stark_oh(out: Path) -> int:
    points = ohio_points("Stark")
    print(f"  Stark map points: {len(points)}")
    z = open_zip(STARK_OH)
    rows = stark_rows(
        zip_csv(z, "SC_EXP_BASE.csv", ["PARCEL_ID", "ROLL_TYPE", "TAX_YEAR", "SITUS_ADDRESS", "USE_CODE", "APPR_TOTAL_VAL",
                                       "EFFECTIVE_RATE", "APPR_LAND_VAL", "TOTAL_ACRES"]),
        zip_csv(z, "SC_EXP_BLDG_RES.csv", ["PARCEL_ID", "LIVING_AREA_SQ_FT", "ACT_YR_BUILT", "CONDITION",
                                           "QUAL_GRADE", "EFF_YR_BUILT"]),
        zip_csv(z, "SC_EXP_TRANSFERS.csv", ["PARCEL_ID", "TRANSFER_DATE", "STATED_VALUE"]), points)
    return write_rows(out, rows)


def write_rows(out: Path, rows) -> int:
    n = 0
    with out.open("w") as fh:
        for row in rows:
            if row:
                fh.write(json.dumps(row) + "\n")
                n += 1
    return n


STANDALONE.update({"Summit OH": fetch_summit_oh, "Stark OH": fetch_stark_oh})


# ---- Ohio auditor sites that post the same two download files (same layout in every county) -------------------
SHARED_DOWNLOADS: dict[str, str] = {}


def zip_xlsx(z, member: str, want: list[str]):
    """Rows of the first sheet of one spreadsheet inside a zip, as dicts holding only the wanted columns."""
    import io
    import openpyxl
    name = next(n for n in z.namelist() if n.lower() == member.lower())
    rows = openpyxl.load_workbook(io.BytesIO(z.read(name)), read_only=True).worksheets[0].iter_rows(values_only=True)
    header = [str(h or "").strip() for h in next(rows)]
    keep = [(header.index(w) if w in header else -1, w) for w in want]
    if any(i < 0 for i, _ in keep):
        print(f"  {name}: no column {[w for i, w in keep if i < 0]}; has {header[:40]}")
    for row in rows:
        yield {w: row[i] if 0 <= i < len(row) else None for i, w in keep}


def slash_date(text) -> str | None:
    """'5/2/2013 12:00:00 AM' -> '2013-05-02'."""
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", str(text or ""))
    return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}" if m and int(m.group(3)) > 1950 else None


# Brown, Logan, Fayette and Clinton give no city for a home, only its taxing district ('17-LAKE TWP BELLEFT CORP').
# These tables turn each district number into the village, city or township it covers.
def _spread(groups: dict[str, str]) -> dict[str, str]:
    return {code: place for place, codes in groups.items() for code in codes.split()}


DISTRICT_PLACES = {
    "Brown": _spread({
        "Byrd Township": "01 02", "Clark Township": "03 04 05", "Hamersville": "06", "Eagle Township": "07",
        "Franklin Township": "08 09", "Georgetown": "33 45", "Green Township": "10", "Mount Orab": "11 30 44",
        "Huntington Township": "12 13", "Aberdeen": "15", "Jackson Township": "16", "Jefferson Township": "17 48",
        "Russellville": "18", "Lewis Township": "19 20 21", "Higginsport": "22", "Perry Township": "23 24 25 26 28",
        "Fayetteville": "27", "Pike Township": "29", "Pleasant Township": "31 32 49", "Scott Township": "34 35 36",
        "Sterling Township": "37 38", "Union Township": "39 40", "Ripley": "41", "Washington Township": "42 47",
        "Sardinia": "43"}),
    "Logan": _spread({
        "Bloomfield Township": "01 02 03", "Bokescreek Township": "04 05", "Ridgeway": "06", "West Mansfield": "07 33",
        "Harrison Township": "08 09 10", "Bellefontaine": "11 17 55 57 58 59 60 61", "Jefferson Township": "12",
        "Valley Hi": "13 31", "Zanesfield": "14", "Lake Township": "15 16", "Liberty Township": "18 19",
        "West Liberty": "20 56", "McArthur Township": "21 22 23", "Huntsville": "24", "Miami Township": "25",
        "De Graff": "26 35", "Quincy": "27", "Monroe Township": "28 29 30", "Perry Township": "32",
        "Pleasant Township": "34", "Richland Township": "36 37 38", "Belle Center": "39", "Rushcreek Township": "40 41",
        "Rushsylvania": "42", "Stokes Township": "43 44 45 46", "Lakeview": "47", "Union Township": "48 49 50",
        "Washington Township": "51", "Russells Point": "52", "Zane Township": "53 54"}),
    "Fayette": _spread({
        "Concord Township": "010 015", "Green Township": "020", "Jasper Township": "030", "Milledgeville": "040",
        "Octa": "050 090", "Jefferson Township": "060 070", "Jeffersonville": "080", "Madison Township": "100 110",
        "Marion Township": "120 125", "New Holland": "130", "Paint Township": "140 150", "Bloomingburg": "160",
        "Perry Township": "170 180", "Union Township": "190", "Washington Court House": "210 215", "Wayne Township": "220"}),
    "Carroll": _spread({
        "Augusta Township": "01 02", "Brown Township": "03 04 05 06", "Malvern": "07", "Minerva": "08", "Center Township": "09",
        "Carrollton": "10 36", "East Township": "11", "Fox Township": "12 13 14", "Harrison Township": "15 16 37",
        "Lee Township": "17 18", "Loudon Township": "19 20 21", "Monroe Township": "22 23", "Dellroy": "24",
        "Orange Township": "25", "Leesville": "26", "Sherrodsville": "27 35", "Perry Township": "28 29",
        "Rose Township": "30 31", "Magnolia": "32", "Union Township": "33", "Washington Township": "34"}),
    "Clinton": _spread({
        "Adams Township": "010 015", "Chester Township": "020 030 035", "Clark Township": "050 060 070", "Lynchburg": "065",
        "Martinsville": "080", "Green Township": "090 100 110", "New Vienna": "120", "Jefferson Township": "130 140 150 160",
        "Midland": "170", "Liberty Township": "180 190", "Port William": "200", "Marion Township": "210", "Blanchester": "220",
        "Richland Township": "230 240", "Sabina": "250", "Union Township": "260 270 280", "Wilmington": "285 290",
        "Vernon Township": "300", "Clarksville": "310", "Washington Township": "320 330", "Wayne Township": "340 345 350 355",
        "Wilson Township": "360 370 380"}),
}


def district_place(county: str, text) -> str:
    """The place a taxing district covers, for the counties listed above; blank for a district not in the table."""
    return DISTRICT_PLACES.get(county, {}).get(str(text or "").split("-")[0].strip(), "")


# The state's map layer leaves the two-digit district off the front of Shelby's parcel numbers.
POINT_SKIP = {"Shelby": 2}


# ---- Condition, build quality, effective year (Will, December 17, 2026: match similar homes on these too).
# Every county writes them its own way, so each is turned into one scale before it reaches the site.
COND_WORDS = {"EXCELLENT": 7, "EX": 7, "VERY GOOD": 6, "VG": 6, "GOOD": 5, "GD": 5, "G": 5, "AVERAGE": 4, "AV": 4, "A": 4,
              "NORMAL": 4, "FAIR": 3, "FR": 3, "F": 3, "POOR": 2, "PR": 2, "P": 2, "P-": 2, "VERY POOR": 1, "VP": 1,
              "UNSOUND": 1, "UN": 1, "V-": 1}


def cond_num(value) -> int:
    """'GOOD', 'GD', 'A  AV' (Governmax: code and label) -> 1 (very poor) .. 7 (excellent); 0 when unknown."""
    text = " ".join(str(value or "").upper().replace(".", " ").split()).split(" - ")[0].strip()  # 'A - AVERAGE' (Franklin)
    if text in ("V", "Q", "E", "U") and " - " in str(value):  # Franklin's letters: V very good, Q very poor, E excellent, U unsound
        return {"V": 6, "Q": 1, "E": 7, "U": 1}[text]
    m = re.fullmatch(r"([A-Z]{1,2})-[A-Z][A-Z ]+", text)  # 'AV-AVERAGE', 'VP-VERY POOR' (code and label)
    if m:
        text = m.group(1)
    m = re.fullmatch(r"\d+-([A-Z][A-Z ]+)", text)  # '3-AVERAGE' (Lorain: number and label)
    if m:
        text = m.group(1)
    if text in COND_WORDS:
        return COND_WORDS[text]
    last = text.split(" ")[-1] if text else ""
    return COND_WORDS.get(last, 0) if len(text.split(" ")) == 2 else 0


GRADE_LETTERS = {"E": 3, "D": 6, "C": 9, "B": 12, "A": 15, "AA": 18, "X": 18, "S": 18}


def grade_num(value) -> int:
    """'C', 'C+', 'B-', 'C+1' (Governmax adds a step number) -> 3 points per letter, +1 / -1 for plus / minus."""
    pct = re.fullmatch(r"\s*(\d{2,3})\s*%\s*", str(value or ""))
    if pct:  # Carroll gives the grade as its cost factor: 100% = C, 110% = C+, 90% = C-, 80% = D, 50% = E
        p = int(pct.group(1))
        return max(1, min(21, round(8 + (p - 90) / 10 if p >= 90 else 6 + (p - 80) / 5 if p >= 80 else 6 - (80 - p) / 10)))
    m = re.fullmatch(r"\s*(AA|[A-EXS])\s*([+-])?[\d.]*\s*", str(value or "").upper().split(" - ")[0])  # 'C+1 - AVERAGE +'

    if not m:
        return 0
    return GRADE_LETTERS[m.group(1)] + (1 if m.group(2) == "+" else -1 if m.group(2) == "-" else 0)


def eff_year(built, *later) -> int:
    """The later of the year built and any remodel / effective year the county gives (ignoring blanks and nonsense)."""
    years = [int(float(y)) for y in (built, *later) if re.fullmatch(r"\s*\d{4}(\.0*)?\s*", str(y or ""))]
    years = [y for y in years if 1800 < y <= date.today().year + 1]
    return max(years) if years else 0


def dwelling_quality(rows, pin: str, cond=None, grade=None, built=None, later=()) -> dict[str, dict]:
    """Parcel -> {COND_SCALE, GRADE_SCALE, EFF_YEAR} from a county's dwelling table (first dwelling per parcel;
    parcels with two houses are left out of the checker anyway). Columns the county does not have are passed as None."""
    out: dict[str, dict] = {}
    for r in rows:
        key = str(r.get(pin) or "").strip()
        if not key or key in out:
            continue
        out[key] = {"COND_SCALE": cond_num(r.get(cond)) if cond else 0,
                    "GRADE_SCALE": grade_num(r.get(grade)) if grade else 0,
                    "EFF_YEAR": eff_year(r.get(built), *(r.get(c) for c in later)) if built else 0}
    return out


def acres_num(value) -> float:
    try:
        return round(float(str(value or 0).replace(",", "")), 4)
    except ValueError:
        return 0


# Condition, grade and remodel / effective year columns of the shared system's dwelling table.
SHARED_QUALITY = ["Condition", "Grade", "Year Remodeled", "Year Effective"]


def shared_rows(county: str, parcels, dwellings, points, locations=(), places=None):
    """locations (the full export's address table) fills in homes whose short-file address has no city;
    places (parcel -> township or village, from the taxing district) names the place where neither file does."""
    places = places or {}
    dwellings = [{k: str(v if v is not None else "") for k, v in d.items()} for d in dwellings]
    bldg = one_building(dwellings, "Parcel Number U", "Living Area", "Year Built")
    quality = dwelling_quality(dwellings, "Parcel Number U", cond="Condition", grade="Grade", built="Year Built",
                               later=("Year Remodeled", "Year Effective"))
    where = {}
    for a in locations:
        num = str(a.get("Number") or "").strip()
        key = str(a.get("Parcel Number U") or "").strip()
        city = a.get("City") or places.get(key)
        if str(a.get("Principal")).upper() in ("YES", "TRUE", "1") and num.isdigit() and city:
            street = " ".join(str(a.get(k) or "").strip() for k in ("PreDirection", "Street", "StreetSuffix", "PostDirection"))
            where[key] = (num, street, city, pin_text(a.get("ZipCode"))[:5])
    seen = {"parcels": 0, "with a dwelling": 0, "with an address": 0, "kept": 0}
    for p in parcels:
        pin = str(p.get("Parcel Number U") or "").strip()
        b = bldg.get(pin)
        seen["parcels"] += 1
        if not b:
            continue
        seen["with a dwelling"] += 1
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(p.get("Location Address") or "").split()))
        c = re.match(r"(.+?)\s+OH\s+(\d{5})", " ".join(str(p.get("Location City State Zip") or "").split()))
        addr = (m.group(1), m.group(2), c.group(1), c.group(2)) if m and c else where.get(pin)
        if not addr and m and places.get(pin):
            addr = (m.group(1), m.group(2), places[pin], "")
        if not addr:
            continue
        seen["with an address"] += 1
        when, price = slash_date(p.get("Date Conveyed")), dollars(p.get("Consideration"))
        sale = (when, price) if when and price > 1000 and str(p.get("Valid Sale")).lower() == "true" else None
        row = download_row(county, p.get("Parcel Number") or pin, *addr,
                           p.get("Land Use Code"), p.get("Appraised Total 100"), b[0], b[1], sale,
                           points.get(pin_key(pin)) or points.get(pin_key(pin[POINT_SKIP.get(county, 0):])),
                           p.get("Tax Year"))  # the short extract's own year, where the county's file has that column
        if row:
            seen["kept"] += 1
            row["TOTAL_TAX"] = float(p.get("Current Tax") or 0)
            row["EMV_LAND"] = dollars(p.get("Appraised Land 100"))  # 0 where the county's sheet has no such column
            row["ACRES"] = acres_num(p.get("Acres"))
            row.update(quality.get(pin, {}))
            yield row
    print(f"  {county}: {seen}")


def fetch_shared_oh(name: str):
    def run(out: Path) -> int:
        county, host = name[:-3], SHARED_DOWNLOADS[name]
        points = ohio_points(county)
        print(f"  {county} map points: {len(points)}; sample keys {list(points)[:3]}")
        full = open_zip(f"https://{host}/api/Document/PublicRecordsExcel.zip")
        dwellings = list(zip_xlsx(full, "Parcel Dwelling.xlsx", ["Parcel Number U", "Living Area", "Year Built"] + SHARED_QUALITY))
        locations = list(zip_xlsx(full, "Parcel Location.xlsx", ["Parcel Number U", "Principal", "Number", "PreDirection",
                                                                  "Street", "StreetSuffix", "PostDirection", "City", "ZipCode"]))
        parcels = zip_xlsx(open_zip(f"https://{host}/api/Document/GISExtract.zip"), "Parcel GIS.xlsx",
                           ["Parcel Number", "Parcel Number U", "Tax Year", "Land Use Code", "Appraised Total 100", "Current Tax",
                            "Appraised Land 100", "Acres",
                            "Location Address", "Location City State Zip", "Date Conveyed", "Consideration", "Valid Sale"])
        return write_rows(out, shared_rows(county, parcels, dwellings, points, locations))
    return run


STANDALONE.update({name: fetch_shared_oh(name) for name in SHARED_DOWNLOADS})


# Counties on the same system whose full export is posted as one database file instead of spreadsheets.
SHARED_DATABASE = {"Lorain OH": "loraincountyauditor.gov"}


def database_tables(url: str):
    """Download the zipped database, and return (dwellings, locations) with the same headings the spreadsheets use.
    Only the listed columns are read; the owner table is never opened."""
    import shutil
    import sqlite3
    import tempfile
    import zipfile
    with tempfile.TemporaryDirectory() as d:
        packed = Path(d) / "export.zip"
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=3600) as r, open(packed, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        with zipfile.ZipFile(packed) as z:
            member = next(n for n in z.namelist() if n.lower().endswith(".db"))
            path = z.extract(member, d)
        packed.unlink()
        con = sqlite3.connect(path)
        have = {r[1] for r in con.execute("pragma table_info(Parcel_Dwelling)")}
        want = ["Parcel Number U", "Living Area", "Year Built"] + [c for c in SHARED_QUALITY if c.replace(" ", "_") in have]
        dwellings = [dict(zip(want, row)) for row in
                     con.execute(f"select {', '.join(c.replace(' ', '_') for c in want)} from Parcel_Dwelling")]
        names = ["Parcel Number U", "Principal", "Number", "PreDirection", "Street", "StreetSuffix", "PostDirection", "City", "ZipCode"]
        locations = [dict(zip(names, row)) for row in con.execute(
            "select Parcel_Number_U, Principal, Number, PreDirection, Street, StreetSuffix, PostDirection, City, ZipCode from Parcel_Location")]
        con.close()
    return dwellings, locations


def fetch_database_oh(name: str):
    def run(out: Path) -> int:
        county, host = name[:-3], SHARED_DATABASE[name]
        points = ohio_points(county)
        print(f"  {county} map points: {len(points)}; sample keys {list(points)[:3]}")
        dwellings, locations = database_tables(f"https://{host}/api/Document/Public%20RecordsSqlite.zip")
        print(f"  {county}: {len(dwellings)} dwelling rows, {len(locations)} address rows; principal sample {[a['Principal'] for a in locations[:3]]}")
        parcels = zip_xlsx(open_zip(f"https://{host}/api/Document/GISExtract.zip"), "Parcel GIS.xlsx",
                           ["Parcel Number", "Parcel Number U", "Tax Year", "Land Use Code", "Appraised Total 100", "Current Tax",
                            "Appraised Land 100", "Acres",
                            "Location Address", "Location City State Zip", "Date Conveyed", "Consideration", "Valid Sale"])
        return write_rows(out, shared_rows(county, parcels, dwellings, points, locations))
    return run


STANDALONE.update({name: fetch_database_oh(name) for name in SHARED_DATABASE})


# Counties on the same system whose full export is a zip of XML files. Each auditor names the two links differently.
SHARED_XML = {
    "Seneca OH": ("https://senecacountyauditoroh.gov/api/Media?p=Documents/GIS.zip",
                  "https://senecacountyauditoroh.gov/api/Media?p=Documents/PublicRecords.zip"),
    "Brown OH": ("https://realestate.browncountyauditor.org/api/Document/ExtractExcel.zip",
                 "https://realestate.browncountyauditor.org/api/Document/ExtractXML.zip"),
    "Logan OH": ("https://realestate.logancountyohio.gov/api/Document/GISExtract.zip",
                 "https://realestate.logancountyohio.gov/api/Document/PublicRecordsXML.zip"),
    "Erie OH": ("https://auditor.eriecounty.oh.gov/api/Document/GISExtract.zip",
                "https://auditor.eriecounty.oh.gov/api/Document/PublicRecordsRequest.zip"),
    "Fayette OH": ("https://www.fayettecountyauditor.org/api/Document/GIS.zip",
                   "https://www.fayettecountyauditor.org/api/Document/PublicRecordsRequest.zip"),
    "Ottawa OH": ("https://auditor.co.ottawa.oh.us/api/Document/GISExtract.zip",
                  "https://auditor.co.ottawa.oh.us/api/Document/PublicRecordsExtract.zip"),
    "Shelby OH": ("https://shelby-auditor-public.issg.io/api/Document/ExtractExcel.zip",
                  "https://shelby-auditor-public.issg.io/api/Document/ExtractXML.zip"),
    "Clinton OH": ("https://clintoncountyauditor.org/api/Document/GISExtract.zip",
                   "https://clintoncountyauditor.org/api/Document/PublicRecordsXML.zip"),
    "Muskingum OH": ("https://www.muskingumcountyauditor.org/api/Document/GISExtract.zip",
                     "https://www.muskingumcountyauditor.org/api/Document/PublicRecordsExtract.zip"),
    "Carroll OH": ("https://realestate.carrollcountyauditor.us/api/Document/GISExtract.zip",
                   "https://www.carrollcountyauditor.us/api/Document/PublicRecords.zip"),
    "Holmes OH": ("https://www.holmescountyauditor.org/api/Document/GISExtract.zip",
                  "https://www.holmescountyauditor.org/api/Document/PublicRecordsXml.zip"),
    "Knox OH": ("https://auditor.knoxcounty.oh.gov/api/Media?p=Documents/GISExtract.zip",  # addresses the deputy auditor sent
                "https://auditor.knoxcounty.oh.gov/api/Media?p=Documents/PublicRecords.zip"),
    # Posted on each auditor's "Property Data Downloads" page (found December 2026).
    "Geauga OH": ("https://realestate.geauga.oh.gov/api/Document/GISExtract.zip",
                  "https://realestate.geauga.oh.gov/api/Document/PublicRecordsExtract.zip"),
    "Belmont OH": ("https://belmontcountyauditor.org/api/Document/GIS.zip",
                   "https://belmontcountyauditor.org/api/Document/PublicRecordsRequest.zip"),
    "Guernsey OH": ("https://guernsey-auditor-public.issg.io/api/Document/GIS.zip",
                    "https://guernsey-auditor-public.issg.io/api/Document/PublicRecordsXML.zip"),
    "Coshocton OH": ("https://www.coshcoauditor.org/media/Documents/GISExtract.zip",
                     "https://www.coshcoauditor.org/media/Documents/PublicExtract.zip"),
    "Morgan OH": ("https://www.morgancountyauditor.org/api/Document/GISExtract.zip",
                  "https://www.morgancountyauditor.org/api/Document/XMLExtract.zip"),
}


def first_zip(urls: str):
    """Open the first address (of several separated by |) that answers with a zip."""
    last = None
    for url in urls.split("|"):
        try:
            z = open_zip(url)
            print(f"  opened {url}")
            return z
        except Exception as e:  # a wrong guess answers with an error page
            last = e
    raise last


def latest_year(rows):
    """The export repeats each parcel for several tax years: keep each parcel's newest year only."""
    rows = [{**r, "Parcel Number U": str(r.get("Parcel Number U") or "").strip()} for r in rows]
    newest: dict[str, int] = {}
    for r in rows:
        newest[r["Parcel Number U"]] = max(newest.get(r["Parcel Number U"], 0), dollars(r.get("Tax Year")))
    return [r for r in rows if dollars(r.get("Tax Year")) == newest[r["Parcel Number U"]]]


def zip_xml(z, member: str, want: list[str]):
    """Rows of one XML file inside a zip as dicts with the spreadsheet headings ('Living_Area' -> 'Living Area').
    A row's values may be attributes or child elements; only the wanted ones are kept."""
    import xml.etree.ElementTree as ET
    name = next(n for n in z.namelist() if n.lower() == member.lower())
    row_tag = member.rsplit(".", 1)[0].replace(" ", "_")
    with z.open(name) as f:
        for _, el in ET.iterparse(f, events=("end",)):
            if el.tag.split("}")[-1] != row_tag:
                continue
            got = {k.replace("_", " "): v for k, v in el.attrib.items()}
            for child in el:
                got[child.tag.split("}")[-1].replace("_", " ")] = child.text
            yield {w: got.get(w) for w in want}
            el.clear()


def fetch_xml_oh(name: str):
    def run(out: Path) -> int:
        from collections import Counter
        county = name[:-3]
        short_url, full_url = SHARED_XML[name]
        points = ohio_points(county)
        full = first_zip(full_url)
        # Most counties post the full export as XML files; Ottawa posts the same tables as spreadsheets.
        as_xml = any(n.lower() == "parcel dwelling.xml" for n in full.namelist())

        def table(member, want):
            return zip_xml(full, member + ".xml", want) if as_xml else zip_xlsx(full, member + ".xlsx", want)
        dwellings = latest_year(table("Parcel Dwelling", ["Parcel Number U", "Tax Year", "Living Area", "Year Built"] + SHARED_QUALITY))
        locations = latest_year(table("Parcel Location", ["Parcel Number U", "Tax Year", "Principal", "Number", "PreDirection",
                                                          "Street", "StreetSuffix", "PostDirection", "City", "ZipCode"]))
        # Only the parcel number, year and taxing district are read from the parcel table; its owner columns never are.
        places = {}
        if county not in DISTRICT_PLACES and sum(1 for a in locations if a.get("City")) < len(locations) / 4:
            print(f"  {county} gives no cities; its districts: "
                  f"{dict(Counter(d.get('District') for d in latest_year(table('Parcel', ['Parcel Number U', 'Tax Year', 'District']))))}")
        if county in DISTRICT_PLACES:
            districts = latest_year(table("Parcel", ["Parcel Number U", "Tax Year", "District"]))
            places = {d["Parcel Number U"]: district_place(county, d.get("District")) for d in districts}
            missed = Counter(d.get("District") for d in districts if not places[d["Parcel Number U"]])
            print(f"  {county}: districts with no place name: {dict(missed)}")
        else:  # a home whose address rows give no city is named from the Census boundary its map point falls in
            find = place_finder(census_areas(list(points.values()))) if points else (lambda pt: "")
            skip = POINT_SKIP.get(county, 0)
            for d in dwellings:
                pin = str(d.get("Parcel Number U") or "").strip()
                places[pin] = find(points.get(pin_key(pin)) or points.get(pin_key(pin[skip:])))
            print(f"  {county}: {sum(1 for v in places.values() if v)} of {len(places)} dwellings placed by map point")
        print(f"  {county}: {len(points)} map points, {len(dwellings)} dwellings, {len(locations)} addresses "
              f"({sum(1 for a in locations if a.get('City'))} with a city)")
        short = first_zip(short_url)
        sheet = next(n for n in short.namelist() if n.lower().endswith(".xlsx") and "layout" not in n.lower())
        parcels = zip_xlsx(short, sheet, ["Parcel Number", "Parcel Number U", "Tax Year", "Land Use Code", "Appraised Total 100", "Current Tax",
                            "Appraised Land 100", "Acres",
                                          "Location Address", "Location City State Zip", "Date Conveyed", "Consideration", "Valid Sale"])
        return write_rows(out, shared_rows(county, parcels, dwellings, points, locations, places))
    return run


STANDALONE.update({name: fetch_xml_oh(name) for name in SHARED_XML})


# ---- Counties on the "Governmax" system post two spreadsheets: one row per parcel, one row per dwelling.
# Medina posts them on its open-data site. Owner columns in the parcel sheet are never read.
GOVERNMAX = {
    "Medina OH": ("https://www.arcgis.com/sharing/rest/content/items/a2ad473fc83d42d18492800ade250d50/data",
                  "https://www.arcgis.com/sharing/rest/content/items/fa18fe7492174a2bb8c7957fa78a5605/data"),
}
GOVERNMAX_PARCEL = ["mpropertyNumber", "mlocStrDir", "mlocStrNo", "mlocStrName", "mlocStrSuffix", "mlocStrSuffixDir", "mlocCity",
                    "mlocZipCode", "mClassificationId", "MKT_Tot_Total", "SaleDate", "ValidSale", "SaleAmount", "AnnualTax",
                    "mtaxsetCode", "Par_Deleted"]
GOVERNMAX_DWELLING = ["PropertyNumber", "CardNumber", "FinishedLivingArea", "YearBuilt", "Condition", "Grade", "YearRemodeled"]


def sheet_date(value) -> str | None:
    """A spreadsheet date as a date, a day count since 1900, or text -> '2020-06-29'."""
    from datetime import date, datetime, timedelta
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d")
    text = str(value or "").strip()
    if re.fullmatch(r"\d{5}(\.\d+)?", text):
        return (date(1899, 12, 30) + timedelta(days=int(float(text)))).isoformat()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", text)
    return m.group(0) if m else slash_date(re.sub(r"^(\d{1,2})-(\d{1,2})-(\d{4})", r"\1/\2/\3", text))


def whole(value) -> str:
    """Spreadsheets hand back 6100.0 for a house number: '6100'."""
    text = str(value if value is not None else "").strip()
    return text[:-2] if text.endswith(".0") else text


def governmax_rows(county, parcels, dwellings, points, places=None):
    places = places or {}
    bldg = one_building(({"pin": whole(d.get("PropertyNumber")), "size": whole(d.get("FinishedLivingArea")),
                          "year": whole(d.get("YearBuilt"))} for d in dwellings), "pin", "size", "year")
    quality = dwelling_quality(({"pin": whole(d.get("PropertyNumber")), "cond": d.get("Condition"), "grade": d.get("Grade"),
                                 "year": whole(d.get("YearBuilt")), "remod": whole(d.get("YearRemodeled"))} for d in dwellings),
                               "pin", cond="cond", grade="grade", built="year", later=("remod",))
    seen = {"parcels": 0, "with a dwelling": 0, "with a place": 0, "kept": 0}
    for p in parcels:
        pin = whole(p.get("mpropertyNumber"))
        if not pin or str(p.get("Par_Deleted") or "N").strip().upper() == "Y":
            continue
        seen["parcels"] += 1
        b = bldg.get(pin)
        if not b:
            continue
        seen["with a dwelling"] += 1
        pt = points.get(pin_key(pin))
        city = " ".join(str(p.get("mlocCity") or "").split()) or places.get(pin, "")
        if not city:
            continue
        seen["with a place"] += 1
        street = " ".join(x for x in (str(p.get(k) or "").strip() for k in
                                      ("mlocStrDir", "mlocStrName", "mlocStrSuffix", "mlocStrSuffixDir")) if x)
        when, price = sheet_date(p.get("SaleDate")), dollars(p.get("SaleAmount"))
        sale = (when, price) if when and price > 1000 and str(p.get("ValidSale") or "").strip().upper() in ("Y", "YES", "TRUE", "1") else None
        row = download_row(county, pin, whole(p.get("mlocStrNo")), street, city, whole(p.get("mlocZipCode"))[:5],
                           whole(p.get("mClassificationId")), whole(p.get("MKT_Tot_Total")), b[0], b[1], sale, pt)
        if row:
            seen["kept"] += 1
            try:
                row["TOTAL_TAX"] = float(p.get("AnnualTax") or 0)
            except ValueError:
                pass
            row.update(quality.get(pin, {}))
            yield row
    print(f"  {county}: {seen}")


def fetch_governmax_oh(name: str):
    def run(out: Path) -> int:
        county = name[:-3]
        parcel_url, dwelling_url = GOVERNMAX[name]
        points = ohio_points(county)
        dz = open_zip(dwelling_url)
        dwellings = list(zip_xlsx(dz, next(n for n in dz.namelist() if n.lower().endswith(".xlsx")), GOVERNMAX_DWELLING))
        pz = open_zip(parcel_url)
        parcels = list(zip_xlsx(pz, next(n for n in pz.namelist() if n.lower().endswith(".xlsx")), GOVERNMAX_PARCEL))
        print(f"  {county}: {len(points)} map points (sample {list(points)[:3]}), {len(dwellings)} dwellings {dwellings[:1]}, "
              f"{len(parcels)} parcels; pins {[whole(p.get('mpropertyNumber')) for p in parcels[1000:1003]]}; "
              f"{sum(1 for p in parcels if str(p.get('mlocCity') or '').strip())} with a city; sales "
              f"{[(p.get('SaleDate'), p.get('ValidSale'), p.get('SaleAmount')) for p in parcels[1000:1006]]}")
        return write_rows(out, governmax_rows(county, parcels, dwellings, points))
    return run


STANDALONE.update({name: fetch_governmax_oh(name) for name in GOVERNMAX})


# Adams posts the same two tables as text files inside one zip, linked from the auditor's home page.
GOVERNMAX_TEXT = {
    "Adams OH": "https://beaconfiledata.blob.core.windows.net/adamscountyoh/downloads/CAMADatabase.zip?sv=2023-01-03"
                "&st=2025-01-13T14%3A34%3A29Z&se=2030-01-14T14%3A34%3A00Z&sr=b&sp=r&sig=CQC7ysIEag0Ntf46S4aGDDByMumepjVxxgMzUk0MjEU%3D",
    # Lawrence: the zip linked from the Auditor's Downloads posts holds the same text tables.
    "Lawrence OH": "https://share.pivotpoint.us/oh/lawrence/cama/lawrenceoh.zip",
    # Miami posts each table in its own zip on the county's public file server (addresses separated by a space).
    "Miami OH": "https://ftp.miamicountyohio.gov/GIS/GovernmaxExtract.zip https://ftp.miamicountyohio.gov/GIS/GovernmaxDwellingExtract.zip",
}


def delimited(lines, want: list[str]):
    """Rows of a text table whose separator (tab, bar or comma) is read from its header line; only the wanted columns are kept."""
    import csv
    import itertools
    first = next(lines, "")
    sep = max("\t|,", key=first.count)
    for r in csv.DictReader(itertools.chain([first], lines), delimiter=sep):
        yield {w: (r.get(w) or "").strip() for w in want}


def fetch_governmax_text(name: str):
    def run(out: Path) -> int:
        import io
        county = name[:-3]
        zips = [open_zip(url) for url in GOVERNMAX_TEXT[name].split()]

        def table(member, want):
            z, real = next((z, n) for z in zips for n in z.namelist() if n.lower() == member.lower())
            with z.open(real) as f:
                return list(delimited(io.TextIOWrapper(f, encoding="latin-1", newline=""), want))
        dwellings = table("GovernmaxDwellingExtract.txt", GOVERNMAX_DWELLING)
        parcels = table("GovernmaxExtract.txt", GOVERNMAX_PARCEL)
        points = ohio_points(county)
        find = place_finder(census_areas(list(points.values())))
        places = {p["mpropertyNumber"]: find(points.get(pin_key(p["mpropertyNumber"]))) for p in parcels if not p["mlocCity"]}
        print(f"  {county}: {len(points)} map points (sample {list(points)[:3]}), {len(dwellings)} dwellings {dwellings[:1]}, "
              f"{len(parcels)} parcels {[{k: v for k, v in p.items() if k != 'mlocStrName'} for p in parcels[1000:1002]]}; "
              f"{sum(1 for p in parcels if p['mlocCity'])} with a city")
        return write_rows(out, governmax_rows(county, parcels, dwellings, points, places))
    return run


STANDALONE.update({name: fetch_governmax_text(name) for name in GOVERNMAX_TEXT})


# ---- Mercer posts its whole records system as one zip of text tables (the address came from the auditor's office).
# Four tables are read. Owner, mailing and legal-description columns are never requested.
ARC_ZIPS = {"Mercer OH": "https://share.pivotpoint.us/oh/mercer/cama/MercerWebExtract.zip",
            # Ross and Washington link the same tables from their Auditors' posts, without the tax bill tables.
            "Ross OH": "https://share.pivotpoint.us/oh/ross/cama/rossoh.zip",
            "Washington OH": "https://share.pivotpoint.us/oh/washington/cama/cama_data.zip"}


def fetch_arc_oh(name: str):
    def run(out: Path) -> int:
        import io
        from datetime import datetime
        county = name[:-3]
        z = open_zip(ARC_ZIPS[name])

        def table(member, want):
            real = next((n for n in z.namelist() if n.lower() == member.lower()), None)
            if real is None:  # some counties leave the tax bill tables out: no tax year, no tax amounts
                return
            with z.open(real) as f:
                yield from delimited(io.TextIOWrapper(f, encoding="latin-1", newline=""), want)
        year = next(table("TB_ARC_ExtractControl.txt", ["TaxYrRE"]), {}).get("TaxYrRE")
        bills = {b["ParcelNbr"]: b for b in table("TB_ARC_AutoPayExtract.txt",
                                                  ["ParcelNbr", "PropCity", "PropZip", "1HREChg", "2HREChg"])}
        sales = {}
        for t in table("TB_ARC_TransferHistory.txt", ["Parcel", "Valid Sale", "Sale Date", "Amount", "NumberOfParcelsInSale"]):
            if t["Valid Sale"].lower() != "true" or t["NumberOfParcelsInSale"] not in ("", "1") or dollars(t["Amount"]) <= 1000:
                continue
            try:
                when = datetime.strptime(t["Sale Date"].split()[0], "%m/%d/%Y").date().isoformat()
            except (ValueError, IndexError):
                continue
            if when > sales.get(t["Parcel"], ("",))[0]:
                sales[t["Parcel"]] = (when, dollars(t["Amount"]))
        dwellings = [{"PropertyNumber": d["Parcel"], "FinishedLivingArea": d["Living Area"], "YearBuilt": d["AgeYear"]}
                     for d in table("TB_ARC_Dwellings.txt", ["Parcel", "Living Area", "AgeYear"])]
        parcels = []
        map_numbers = {}
        for p in table("TB_ARC_Parcels.txt", ["Parcel", "ParcelType", "Class Number", "Map Number", "Property Address Number",
                                              "Property Address Direction", "Property Address Street",
                                              "Property Address Street Suffix", "Property Address City",
                                              "Property Address Zip Code", "AppraisedMarketLandValue",
                                              "AppraisedImprovementsValue", "Retirement Date"]):
            if p["ParcelType"] != "RE" or p["Retirement Date"]:
                continue
            bill, sale = bills.get(p["Parcel"], {}), sales.get(p["Parcel"])
            map_numbers[p["Parcel"]] = p["Map Number"]
            parcels.append({
                "mpropertyNumber": p["Parcel"], "mlocStrDir": p["Property Address Direction"],
                "mlocStrNo": p["Property Address Number"], "mlocStrName": p["Property Address Street"],
                "mlocStrSuffix": p["Property Address Street Suffix"],
                "mlocCity": p["Property Address City"] or bill.get("PropCity", ""),
                "mlocZipCode": p["Property Address Zip Code"] or bill.get("PropZip", ""),
                "mClassificationId": p["Class Number"],
                "MKT_Tot_Total": dollars(p["AppraisedMarketLandValue"]) + dollars(p["AppraisedImprovementsValue"]),
                "SaleDate": sale[0] if sale else "", "ValidSale": "Y" if sale else "", "SaleAmount": sale[1] if sale else "",
                "AnnualTax": dollars(bill.get("1HREChg")) + dollars(bill.get("2HREChg"))})
        # The state's map layer numbers Mercer parcels by the county's map number, not its parcel number.
        by_map = ohio_points(county)
        points = {pin_key(pin): by_map[pin_key(m)] for pin, m in map_numbers.items() if m and pin_key(m) in by_map}
        direct = sum(1 for pin in map_numbers if pin_key(pin) in by_map)
        if direct > len(points):  # other counties' map points carry the parcel number itself
            points = by_map
        find = place_finder(census_areas(list(points.values())))
        places = {p["mpropertyNumber"]: find(points.get(pin_key(p["mpropertyNumber"]))) for p in parcels if not p["mlocCity"]}
        print(f"  {county}: tax year {year}; {len(by_map)} map points, map numbers {list(map_numbers.values())[1000:1003]}; {len(points)} map points (sample {list(points)[:3]}), {len(dwellings)} dwellings "
              f"{dwellings[:1]}, {len(parcels)} parcels {[{k: v for k, v in p.items() if k != 'mlocStrName'} for p in parcels[1000:1002]]}; "
              f"{sum(1 for p in parcels if p['mlocCity'])} with a city, {len(sales)} with a sale")

        def rows():
            for row in governmax_rows(county, parcels, dwellings, points, places):
                row["VALUE_YEAR"] = dollars(year) or None
                yield row
        return write_rows(out, rows())
    return run


STANDALONE.update({name: fetch_arc_oh(name) for name in ARC_ZIPS})


# ---- Counties on the shared vendor system whose auditor gave only the full export (no short file): value, address,
# dwelling, sale and tax each come from their own table. Owner and mailing columns are never requested.
FULL_EXPORTS = {"Tuscarawas OH": "https://auditor.co.tuscarawas.oh.us/media/Documents/PublicRecordsExcel.zip",
                # Linked from each auditor's downloads page (found December 2026); these two post the full export only.
                "Champaign OH": "https://share.pivotpoint.us/oh/champaign/cama/champaignoh.zip",
                "Huron OH": "https://huron-auditor-public.issg.io/api/Document/PublicRecords.zip?e=t0YMq1"}


def fetch_full_export_oh(name: str):
    def run(out: Path) -> int:
        county = name[:-3]
        z = open_zip(FULL_EXPORTS[name])
        names = [n.lower() for n in z.namelist()]
        as_xml = "parcel dwelling.xml" in names
        print(f"  {county}: files {sorted(names)[:60]}")

        def table(member, want):
            return zip_xml(z, member + ".xml", want) if as_xml else zip_xlsx(z, member + ".xlsx", want)

        def yes(v) -> bool:
            return str(v).strip().upper() in ("YES", "TRUE", "1", "Y")
        values = latest_year(table("Parcel Appraisal", ["Parcel Number U", "Tax Year", "Land Use Code",
                                                        "Total Appraised Land", "Total Appraised Improvement"]))
        year = max((dollars(v.get("Tax Year")) for v in values), default=0)
        where = {a["Parcel Number U"]: a for a in latest_year(table("Parcel Location", [
            "Parcel Number U", "Tax Year", "Principal", "Number", "PreDirection", "Street", "StreetSuffix",
            "PostDirection", "City", "ZipCode"])) if yes(a.get("Principal"))}
        dwellings = [{"PropertyNumber": d["Parcel Number U"], "FinishedLivingArea": d.get("Living Area"),
                      "YearBuilt": d.get("Year Built")}
                     for d in latest_year(table("Parcel Dwelling", ["Parcel Number U", "Tax Year", "Living Area", "Year Built"]))]
        sales = {}
        for t in table("Parcel Transfer", ["Parcel Number U", "Date Conveyed", "Consideration", "Valid Sale", "Land Only",
                                           "Number Of Parcels"]):
            pin, when = str(t.get("Parcel Number U") or "").strip(), sheet_date(t.get("Date Conveyed"))
            if (not when or not yes(t.get("Valid Sale")) or dollars(t.get("Land Only")) or yes(t.get("Land Only"))
                    or dollars(t.get("Number Of Parcels")) > 1 or dollars(t.get("Consideration")) <= 1000):
                continue
            if when > sales.get(pin, ("",))[0]:
                sales[pin] = (when, dollars(t.get("Consideration")))
        tax: dict[str, float] = {}
        try:
            for t in latest_year(table("Parcel Tax", ["Parcel Number U", "Tax Year", "Type", "Net1st", "Net2nd"])):
                if str(t.get("Type") or "").strip() == "Property Taxes":
                    tax[t["Parcel Number U"]] = tax.get(t["Parcel Number U"], 0) + sum(
                        float(t.get(k) or 0) for k in ("Net1st", "Net2nd"))
        except Exception as e:  # the tax table is the largest; a county without it still gets an estimate later
            print(f"  {county}: tax table not read ({e})")
        parcels = []
        for v in values:
            pin = v["Parcel Number U"]
            a, sale = where.get(pin, {}), sales.get(pin)
            parcels.append({
                "mpropertyNumber": pin, "mlocStrDir": a.get("PreDirection") or "", "mlocStrNo": a.get("Number") or "",
                "mlocStrName": a.get("Street") or "", "mlocStrSuffix": a.get("StreetSuffix") or "",
                "mlocStrSuffixDir": a.get("PostDirection") or "", "mlocCity": a.get("City") or "",
                "mlocZipCode": a.get("ZipCode") or "", "mClassificationId": v.get("Land Use Code"),
                "MKT_Tot_Total": dollars(v.get("Total Appraised Land")) + dollars(v.get("Total Appraised Improvement")),
                "SaleDate": sale[0] if sale else "", "ValidSale": "Y" if sale else "", "SaleAmount": sale[1] if sale else "",
                "AnnualTax": round(tax.get(pin, 0), 2)})
        points = ohio_points(county)
        find = place_finder(census_areas(list(points.values())))
        places = {p["mpropertyNumber"]: find(points.get(pin_key(p["mpropertyNumber"]))) for p in parcels if not p["mlocCity"]}
        print(f"  {county}: tax year {year}; {len(points)} map points (sample {list(points)[:3]}), {len(dwellings)} dwellings "
              f"{dwellings[:1]}, {len(parcels)} parcels {[{k: v for k, v in p.items() if k != 'mlocStrName'} for p in parcels[1000:1002]]}; "
              f"{sum(1 for p in parcels if p['mlocCity'])} with a city, {len(sales)} with a sale, {len(tax)} with tax")

        def rows():
            for row in governmax_rows(county, parcels, dwellings, points, places):
                row["VALUE_YEAR"] = year or None
                yield row
        return write_rows(out, rows())
    return run


STANDALONE.update({name: fetch_full_export_oh(name) for name in FULL_EXPORTS})


# ---- Place names from Census boundaries, for counties whose files give no city for a home.
TIGER_PLACES = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Places_CouSub_ConCity_SubMCD/MapServer"


def census_areas(points) -> list[tuple[str, list]]:
    """Cities and villages first, then townships, that touch the box around the county's map points:
    (name, rings). A township's name gets ' Township' so it cannot be mistaken for a village of the same name."""
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    box = f"{min(xs)},{min(ys)},{max(xs)},{max(ys)}"
    areas = []
    for layer in (4, 1):  # 4 = incorporated places, 1 = county subdivisions (townships)
        feats = get_json(f"{TIGER_PLACES}/{layer}/query", {
            "geometry": box, "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
            "outFields": "BASENAME,LSADC", "returnGeometry": "true", "outSR": 4326, "geometryPrecision": 5, "f": "json"}).get("features", [])
        for f in feats:
            a = f.get("attributes", {})
            name = str(a.get("BASENAME") or "").strip()
            if name and (f.get("geometry") or {}).get("rings"):
                areas.append((name + (" Township" if layer == 1 and str(a.get("LSADC")) == "44" else ""), f["geometry"]["rings"]))
    return areas


def inside(pt, rings) -> bool:
    x, y, hit = pt[0], pt[1], False
    for ring in rings:
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                hit = not hit
    return hit


def place_finder(areas):
    """A function from a map point to the first area holding it ('' if none); boxes are checked before outlines."""
    boxed = []
    for name, rings in areas:
        xs = [p[0] for r in rings for p in r]
        ys = [p[1] for r in rings for p in r]
        boxed.append((name, rings, min(xs), min(ys), max(xs), max(ys)))

    def find(pt) -> str:
        if not pt:
            return ""
        for name, rings, x1, y1, x2, y2 in boxed:
            if x1 <= pt[0] <= x2 and y1 <= pt[1] <= y2 and inside(pt, rings):
                return name
        return ""
    return find


# ---- Files an auditor emailed in answer to a records request. Only the columns the checker needs were copied
# into the repository (received/<county>/); the owner columns of the originals were left out.
def fetch_received_governmax(name: str, alt_key: str = ""):
    def run(out: Path) -> int:
        import csv
        county = name[:-3]
        folder = Path(__file__).parent / "received" / file_stem(name)
        with open(folder / "parcels.csv", newline="") as f:
            parcels = list(csv.DictReader(f))
        with open(folder / "dwellings.csv", newline="") as f:
            dwellings = list(csv.DictReader(f))
        points = ohio_points(county)
        if alt_key:  # the state map may be keyed by the county's second parcel number: use whichever matches more
            first = sum(1 for p in parcels if pin_key(p["mpropertyNumber"]) in points)
            second = sum(1 for p in parcels if pin_key(p.get(alt_key) or "") in points)
            print(f"  {county}: map matches by parcel number {first}, by {alt_key} {second}")
            if second > first:
                points = {pin_key(p["mpropertyNumber"]): points[pin_key(p[alt_key])] for p in parcels
                          if pin_key(p.get(alt_key) or "") in points}
        find = place_finder(census_areas(list(points.values())))
        places = {whole(p["mpropertyNumber"]): find(points.get(pin_key(p["mpropertyNumber"]))) for p in parcels}
        from collections import Counter
        print(f"  {county}: {len(points)} map points (sample {list(points)[:3]}), places {Counter(places.values()).most_common(60)}")
        return write_rows(out, governmax_rows(county, parcels, dwellings, points, places))
    return run


STANDALONE["Williams OH"] = fetch_received_governmax("Williams OH")
STANDALONE["Wood OH"] = fetch_received_governmax("Wood OH")  # tables the auditor emailed; owner columns removed before saving
STANDALONE["Scioto OH"] = fetch_received_governmax("Scioto OH")  # tables the auditor emailed; owner columns removed before saving
STANDALONE["Fulton OH"] = fetch_received_governmax("Fulton OH")  # tables the auditor shared; owner columns removed before saving
STANDALONE["Madison OH"] = fetch_received_governmax("Madison OH")  # made from the XML export on the auditor's site; owner columns never read
STANDALONE["Wayne OH"] = fetch_received_governmax("Wayne OH")  # made from the XML export the auditor shared; owner columns never read
# Hardin: size and year built come from the county's building table; only homes with a year built on file can be compared.
STANDALONE["Hardin OH"] = fetch_received_governmax("Hardin OH")  # tables the auditor emailed; owner columns removed before saving
# Crawford: the county's parcel map file (address, class, value, tax) joined to the dwelling sheet the auditor emailed
# (living area, year built). Owner columns were never copied. No sale-validity flag, so no sales are counted.
STANDALONE["Crawford OH"] = fetch_received_governmax("Crawford OH")
# Lucas (Toledo): made from the auditor's AREIS database download (GENERAL, RESIDENTIAL, CONDOMINIUM, SALES, COLLECTION).
# Owner, buyer, seller and mailing columns were never copied. Sales counted: warranty deeds only, one parcel, not exempt.
# The county's second number (assessor number) is kept in mtaxsetCode in case the state map is keyed by it.
STANDALONE["Lucas OH"] = fetch_received_governmax("Lucas OH", alt_key="mtaxsetCode")
# Jackson: two spreadsheets the auditor's office emailed (all parcels with tax year 2026 values; dwellings with size
# and year built). No owner columns were in them. No sale-validity flag, so no sales are counted; places from Census.
STANDALONE["Jackson OH"] = fetch_received_governmax("Jackson OH")
# Darke: made from the full XML export on the auditor's site (the site refuses robots, so it was downloaded by hand).
# Only six tables were read and owner columns never. Values are the tax year named in the export's County table.
STANDALONE["Darke OH"] = fetch_received_governmax("Darke OH")
# Allen (Lima): two spreadsheets the auditor's office emailed (parcels with values, sales and tax; dwellings with size
# and year built). Owner and mailing columns were left out. Sales counted: marked valid by the county, one parcel only.
STANDALONE["Allen OH"] = fetch_received_governmax("Allen OH")


# ---- Richland: fixed-width files in the auditor's public folder. The county's layout sheet gives column widths
# that do not match the files, so the positions below were read off the files themselves (start index, length).
RICHLAND_FILES = {"PARDAT": "1bXKT_R_P2PaifswzoEvzJoq3SJeTFhcA", "DWELDAT": "1Sgfn0gK6mojFoa-TQOD9f75N7LkqvSgb",
                  "APRVAL": "1r2UzzleAj-tLKTWkoGm6dDCoEzMkoJyF", "SALES": "1-XTyNZKYd9C9c2Yj2dzMrkJqhOwZcF95"}
RICHLAND_COLUMNS = {
    "PARDAT": {"PARID": (0, 30), "ADRNO": (69, 10), "ADRSUF": (85, 8), "ADRSUF2": (93, 8), "ADRDIR": (101, 6),
               "ADRSTR": (107, 50), "CITYNAME": (157, 50), "ZIP1": (287, 5), "LUC": (308, 4)},
    "DWELDAT": {"PARID": (0, 30), "YRBLT": (58, 5), "SFLA": (506, 7)},
    "APRVAL": {"PARID": (0, 30), "TAXYR": (36, 5), "APRTOT": (73, 12)},
    "SALES": {"PARID": (0, 30), "SALEDT": (509, 9), "PRICE": (518, 11)},
}


def fixed_rows(lines, columns: dict[str, tuple[int, int]], want: list[str]):
    """Only the wanted columns are cut out of each line; the rest (owner names included) is never read."""
    cut = [(w, *columns[w]) for w in want]
    for line in lines:
        yield {w: line[a:a + n].strip() for w, a, n in cut}


def richland_rows(parcels, dwellings, values, sales, points, county="Richland", find=None):
    dwellings = list(dwellings)
    bldg = one_building(dwellings, "PARID", "SFLA", "YRBLT")
    # CDU = condition and desirability; the one-letter COND column is ambiguous (A = average), so it is not read.
    quality = dwelling_quality(dwellings, "PARID", cond="CDU", grade="GRADE", built="YRBLT", later=("YRREMOD", "EFFYR"))
    worth: dict[str, tuple[int, int]] = {}
    for v in values:
        year = dollars(v.get("TAXYR"))
        if v["PARID"] and year >= worth.get(v["PARID"], (0, 0))[0]:
            worth[v["PARID"]] = (year, dollars(v.get("APRTOT")))
    sold = latest_sale(sales, "PARID", "SALEDT", "PRICE")
    seen = {"parcels": 0, "with a dwelling": 0, "with a point": 0, "with a value": 0, "kept": 0}
    for p in parcels:
        pin = p["PARID"]
        if not pin:
            continue
        b = bldg.get(pin)
        seen["parcels"] += 1
        seen["with a dwelling"] += bool(b)
        seen["with a point"] += pin_key(pin) in points
        seen["with a value"] += pin in worth
        if not b or not p.get("ADRNO", "").strip("0"):
            continue
        street = " ".join(x for x in (p.get("ADRDIR"), p.get("ADRSTR"), p.get("ADRSUF"), p.get("ADRSUF2")) if x)
        city = p.get("CITYNAME") or (find(points.get(pin_key(pin))) if find else "")
        row = download_row(county, pin, p["ADRNO"].lstrip("0"), street, city, p.get("ZIP1"), p.get("LUC"),
                           worth.get(pin, (0, 0))[1], b[0], b[1], sold.get(pin), points.get(pin_key(pin)))
        if row:
            seen["kept"] += 1
            row.update(quality.get(pin, {}))
            yield row
    print(f"  {county}: {seen}")


def fetch_richland_oh(out: Path) -> int:
    def get(url):
        return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=1800)

    def table(name):
        import io
        with get(f"https://drive.usercontent.google.com/download?id={RICHLAND_FILES[name]}&export=download&confirm=t") as r:
            yield from fixed_rows(io.TextIOWrapper(r, encoding="latin-1", newline=""), RICHLAND_COLUMNS[name],
                                  list(RICHLAND_COLUMNS[name]))
    points = ohio_points("Richland")
    dwellings = [d for d in table("DWELDAT") if d["PARID"]]
    values = list(table("APRVAL"))
    sales = list(table("SALES"))
    sizes = sorted(dollars(d["SFLA"]) for d in dwellings)
    print(f"  Richland: {len(points)} map points, {len(dwellings)} dwellings (middle size {sizes[len(sizes) // 2] if sizes else 0}, "
          f"sample {dwellings[:2]}), {len(values)} values, {len(sales)} sales")
    parcels = table("PARDAT")
    return write_rows(out, richland_rows(parcels, dwellings, values, sales, points))


STANDALONE["Richland OH"] = fetch_richland_oh


# Ashtabula and Clark post the same tables as Richland, zipped, mostly comma-separated with a header row. (zip address, name of the dwelling file)
CLT_ZIPS = {
    "Ashtabula OH": ("https://auditor.ashtabulacounty.gov/dnn/cltdat2025.zip", "DWELDAT"),
    "Clark OH": ("https://drive.usercontent.google.com/download?id=18fz3fRM2clT3bgKQPGUaaiFTkv7qR1mF&export=download&confirm=t", "DWELL"),
    "Athens OH": ("https://share.pivotpoint.us/OH/Athens/CAMA/AA407.zip", "DWELL"),
    "Gallia OH": ("https://share.pivotpoint.us/oh/gallia/cama/cama_data.zip", "DWELL"),  # linked from the Auditor's Downloads posts
    # Butler: the "Complete Data Export" on the Auditor's reports page: a public share whose zip holds the same export.
    "Butler OH": ("https://files.bcohio.gov/s/7TRnwzdGbTnrHie/download", "DWELL"),
}


CLT_WANT = {
    "PARDAT": ["PARID", "ADRNO", "ADRDIR", "ADRSTR", "ADRSUF", "ADRSUF2", "CITYNAME", "ZIP1", "LUC", "TAXYR"],
    "DWELL": ["PARID", "SFLA", "YRBLT", "TAXYR", "CDU", "GRADE", "YRREMOD", "EFFYR"],
    "APRVAL": ["PARID", "TAXYR", "APRTOT"],
    "SALES": ["PARID", "SALEDT", "PRICE"],
}
# Ashtabula's dwelling file has no header row and no commas; these positions were read off the file itself.
CLT_FIXED = {"PARID": (0, 30), "YRBLT": (59, 6), "SFLA": (507, 9)}


def clt_table(lines, kind: str):
    """One county table: comma-separated with a header row, or (dwellings only) fixed-width. Only the wanted
    columns are kept; owner names and everything else are dropped as each line is read."""
    import csv
    import itertools
    first = next(lines, "")
    rest = itertools.chain([first], lines)
    if first.lstrip().startswith('"PARID"') or first.upper().startswith("PARID,"):
        for r in csv.DictReader(rest):
            yield {w: (r.get(w) or "").strip() for w in CLT_WANT[kind]}
    elif kind == "DWELL":
        yield from fixed_rows(rest, CLT_FIXED, list(CLT_FIXED))
    else:
        raise ValueError(f"{kind} file has no header row")


def fetch_clt_oh(name: str):
    def run(out: Path) -> int:
        import io
        county = name[:-3]
        url, dwelling_file = CLT_ZIPS[name]
        z = open_zip(url)
        if not any(n.upper().endswith("PARDAT.DAT") for n in z.namelist()):  # the export sits in a zip inside the zip
            import tempfile
            import zipfile
            inner = next(n for n in z.namelist() if n.lower().endswith(".zip"))
            tmp = tempfile.TemporaryFile()
            with z.open(inner) as f:
                while chunk := f.read(1 << 20):
                    tmp.write(chunk)
            tmp.seek(0)
            z = zipfile.ZipFile(tmp)

        def table(member, kind):
            real = next(n for n in z.namelist() if n.upper().rsplit("/", 1)[-1] == member + ".DAT")
            with z.open(real) as f:
                yield from clt_table(io.TextIOWrapper(f, encoding="latin-1", newline=""), kind)

        def newest(rows):  # a file that repeats parcels once per tax year: keep the latest year only
            top = max((r.get("TAXYR") or "" for r in rows), default="")
            return [r for r in rows if (r.get("TAXYR") or "") == top]
        points = ohio_points(county)
        dwellings = newest([d for d in table(dwelling_file, "DWELL") if d["PARID"]])
        values = list(table("APRVAL", "APRVAL"))
        sales = list(table("SALES", "SALES"))
        sizes = sorted(dollars(d["SFLA"]) for d in dwellings)
        print(f"  {county}: {len(points)} map points (sample {list(points)[:3]}), {len(dwellings)} dwellings (middle size "
              f"{sizes[len(sizes) // 2] if sizes else 0}, sample {dwellings[:2]}), {len(values)} values {values[:2]}, "
              f"{len(sales)} sales {sales[1000:1002]}")
        parcels = newest(list(table("PARDAT", "PARDAT")))
        print(f"  {county} parcels sample {parcels[2000:2003]}")
        find = None
        if sum(1 for p in parcels if p.get("CITYNAME")) < len(parcels) / 2:  # the file leaves the city blank: use the map
            find = place_finder(census_areas(list(points.values())))
        return write_rows(out, richland_rows(parcels, dwellings, values, sales, points, county, find))
    return run


STANDALONE.update({name: fetch_clt_oh(name) for name in CLT_ZIPS})


# ---- Lake County posts the same tables as Richland in one 7z archive: comma-separated, no heading row, columns in
# the order of the layout spreadsheet posted beside it ("AA407 Fixed Width Layout 2022.1.83.xlsx"), which is the
# order Montgomery uses too (CLT_ORDER below). Only the numbered columns are kept, so owner names are never read.
LAKE_7Z = "https://webapps.lakecountyohio.gov/PRDownload/Lake_RealCurrentData.7z"
def newest_year(rows):
    """A table that repeats parcels once per tax year: keep the latest year only (a heading line is dropped)."""
    rows = [r for r in rows if (r.get("TAXYR") or "").isdigit()]
    top = max((int(r["TAXYR"]) for r in rows), default=0)
    return [r for r in rows if int(r["TAXYR"]) == top]


def fetch_lake_oh(out: Path) -> int:
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "lake.7z"
        with urllib.request.urlopen(urllib.request.Request(LAKE_7Z, headers=UA), timeout=1800) as r, open(archive, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        subprocess.run(["7z", "x", "-y", f"-o{tmp}/x", str(archive)], check=True, stdout=subprocess.DEVNULL)
        files = {p.name.upper(): p for p in (Path(tmp) / "x").rglob("*") if p.is_file()}
        print(f"  Lake: files {sorted((n, p.stat().st_size) for n, p in files.items())[:80]}")

        def table(name):
            path = next(p for n, p in files.items() if n.rsplit(".", 1)[0] in (name, name.replace("DWELL", "DWELDAT")))
            with open(path, encoding="latin-1", newline="") as f:
                yield from ordered_rows(f, name.lower(), "Lake")
        points = ohio_points("Lake")
        dwellings = newest_year(d for d in table("DWELL") if d["PARID"])
        values = [v for v in table("APRVAL") if v["TAXYR"].isdigit()]
        sales = list(table("SALES"))
        parcels = newest_year(table("PARDAT"))
        sizes = sorted(dollars(d["SFLA"]) for d in dwellings)
        print(f"  Lake: {len(points)} map points (sample {list(points)[:3]}), {len(dwellings)} dwellings (middle size "
              f"{sizes[len(sizes) // 2] if sizes else 0}, sample {dwellings[:2]}), {len(values)} values {values[:2]}, "
              f"{len(sales)} sales {sales[1000:1002]}, {len(parcels)} parcels "
              f"{[{k: v for k, v in p.items() if k != 'ADRSTR'} for p in parcels[2000:2002]]}")
        year = max((int(p["TAXYR"]) for p in parcels), default=0)
        find = None
        if sum(1 for p in parcels if p.get("CITYNAME")) < len(parcels) / 2:
            find = place_finder(census_areas(list(points.values())))

        def rows():
            for row in richland_rows(parcels, dwellings, values, sales, points, "Lake", find):
                row["VALUE_YEAR"] = year or None
                yield row
        return write_rows(out, rows())


STANDALONE["Lake OH"] = fetch_lake_oh


# ---- Pickaway County posts the same tables as one Access database on its open-data site ("PickawayOH_CAMA_File",
# offered "as is"). Four tables are read and only the columns below; the owner table is never opened.
PICKAWAY_DB = "https://www.arcgis.com/sharing/rest/content/items/9fd541a138fa4fcf83ddb6217ba7edfa/data"


def fetch_pickaway_oh(out: Path) -> int:
    import tempfile
    z = open_zip(PICKAWAY_DB)
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(z.extract(next(n for n in z.namelist() if n.lower().endswith(".mdb")), tmp))

        def table(name, want):
            return [{w: str(r.get(w) or "").strip() for w in want} for r in mdb_rows(db, name)]
        dwellings = newest_year(d for d in table("DwellDAT", CLT_WANT["DWELL"]) if d["PARID"])
        values = [v for v in table("AprvalDAT", CLT_WANT["APRVAL"]) if v["TAXYR"].isdigit()]
        sales = table("SALESDAT", CLT_WANT["SALES"])
        parcels = newest_year(table("PARDATDAT", CLT_WANT["PARDAT"]))
    points = ohio_points("Pickaway")
    sizes = sorted(dollars(d["SFLA"]) for d in dwellings)
    print(f"  Pickaway: {len(points)} map points (sample {list(points)[:3]}), {len(dwellings)} dwellings (middle size "
          f"{sizes[len(sizes) // 2] if sizes else 0}, sample {dwellings[:2]}), {len(values)} values {values[:2]}, "
          f"{len(sales)} sales {sales[1000:1002]}, {len(parcels)} parcels "
          f"{[{k: v for k, v in p.items() if k != 'ADRSTR'} for p in parcels[2000:2002]]}")
    year = max((int(p["TAXYR"]) for p in parcels), default=0)
    find = None
    if sum(1 for p in parcels if p.get("CITYNAME")) < len(parcels) / 2:  # the file leaves the city blank: use the map
        find = place_finder(census_areas(list(points.values())))

    def rows():
        for row in richland_rows(parcels, dwellings, values, sales, points, "Pickaway", find):
            row["VALUE_YEAR"] = year or None
            yield row
    return write_rows(out, rows())


STANDALONE["Pickaway OH"] = fetch_pickaway_oh


# ---- Montgomery County (Dayton) posts the same tables each month as one zip of comma-separated files with no
# heading row; the column order is the one in the "Cama Data Layout" PDF beside it, checked against the rows
# themselves. Only the numbered columns below are kept; the owner table and the owner columns of the sales table
# are never read.
MONTGOMERY_OH = "https://go.mcohio.org/applications/treasurer/search/data/Cama/Cama_Files_{}.zip"
CLT_ORDER = {
    "pardat": {"PARID": 0, "TAXYR": 2, "ADRNO": 9, "ADRSUF": 11, "ADRDIR": 13, "ADRSTR": 14, "CITYNAME": 15, "ZIP1": 19, "LUC": 23},
    "aprval": {"PARID": 0, "TAXYR": 2, "APRTOT": 7},
    "dwell": {"PARID": 0, "TAXYR": 3, "YRBLT": 8, "YRREMOD": 9, "GRADE": 23, "SFLA": 79, "EFFYR": 93, "CDU": 97},
    "sales": {"PARID": 0, "SALEDT": 12, "PRICE": 13},
}


def ordered_rows(lines, name: str, county: str):
    """Rows of one comma-separated table with the columns picked by position (CLT_ORDER). Where the file has a heading
    line, a column it names is taken from where the heading says instead."""
    import csv
    cols = CLT_ORDER[name]
    for row in csv.reader(lines):
        if row and row[0].strip().upper() == "PARID":
            head = [h.strip().upper() for h in row]
            cols = {k: (head.index(k) if k in head else i) for k, i in cols.items()}
            print(f"  {county} {name}: columns {cols}; headings there {[head[i] for i in cols.values() if i < len(head)]}")
        elif len(row) > max(cols.values()):
            yield {k: row[i].strip() for k, i in cols.items()}


def month_ends(count: int = 8) -> list[str]:
    """The last day of each recent month, newest first: '20261130', '20261031', ..."""
    from datetime import timedelta
    day, out = date.today().replace(day=1), []
    for _ in range(count):
        day -= timedelta(days=1)
        out.append(day.strftime("%Y%m%d"))
        day = day.replace(day=1)
    return out


def fetch_montgomery_oh(out: Path) -> int:
    import io
    z = first_zip("|".join(MONTGOMERY_OH.format(d) for d in month_ends()))

    def table(name):
        member = next(n for n in z.namelist() if n.lower().replace("\\", "/").rsplit("/", 1)[-1] == name + ".csv")
        with z.open(member) as f:
            yield from ordered_rows(io.TextIOWrapper(f, encoding="latin-1", newline=""), name, "Montgomery")
    points = ohio_points("Montgomery")
    dwellings = newest_year(d for d in table("dwell") if d["PARID"])
    values = [v for v in table("aprval") if v["TAXYR"].isdigit()]
    sales = list(table("sales"))
    parcels = newest_year(table("pardat"))
    sizes = sorted(dollars(d["SFLA"]) for d in dwellings)
    print(f"  Montgomery: {len(points)} map points (sample {list(points)[:3]}), {len(dwellings)} dwellings (middle size "
          f"{sizes[len(sizes) // 2] if sizes else 0}, sample {dwellings[:2]}), {len(values)} values {values[:2]}, "
          f"{len(sales)} sales {sales[1000:1002]}, {len(parcels)} parcels "
          f"{[{k: v for k, v in p.items() if k != 'ADRSTR'} for p in parcels[2000:2002]]}")
    year = max((int(p["TAXYR"]) for p in parcels), default=0)

    def rows():
        for row in richland_rows(parcels, dwellings, values, sales, points, "Montgomery"):
            row["VALUE_YEAR"] = year or None
            yield row
    return write_rows(out, rows())


STANDALONE["Montgomery OH"] = fetch_montgomery_oh


# ---- Highland, Morrow and Hocking post their whole records system ("Vision") as one zip of text tables, linked
# from each Auditor's downloads page. Four tables are read; owner and mailing columns are never requested.
VISION_ZIPS = {"Highland OH": "https://share.pivotpoint.us/oh/highland/HIGHLAND_OH.zip",
               "Morrow OH": "https://share.pivotpoint.us/oh/morrow/cama/morrowoh.zip",
               "Hocking OH": "https://share.pivotpoint.us/oh/hocking/cama/hockingoh.zip"}


def fetch_vision_oh(name: str):
    def run(out: Path) -> int:
        import csv
        import io
        import tempfile
        import zipfile
        from collections import Counter
        from datetime import datetime
        csv.field_size_limit(1 << 30)
        county = name[:-3]
        z = open_zip(VISION_ZIPS[name])
        if not any(n.lower().endswith("parcel.txt") for n in z.namelist()):  # the tables sit in a zip inside the zip
            inner = sorted((n for n in z.namelist() if n.lower().endswith(".zip")),
                           key=lambda n: not n.lower().endswith("_oh.zip"))[0]  # MORROW_OH.zip, not the tax bill extract
            tmp = tempfile.TemporaryFile()
            with z.open(inner) as f:
                while chunk := f.read(1 << 20):
                    tmp.write(chunk)
            tmp.seek(0)
            z = zipfile.ZipFile(tmp)

        def table(member, want):
            real = next(n for n in z.namelist() if n.lower().rsplit("/", 1)[-1] == member.lower())
            with z.open(real) as f:
                yield from delimited(io.TextIOWrapper(f, encoding="latin-1", newline=""), want)
        this_year = date.today().year
        worth: dict[str, tuple[int, int, int]] = {}  # parcel -> (year, sequence, appraised total); newest approved row wins
        for v in table("VALUES.txt", ["ADL_PID", "ADL_FISCAL_YR", "ADL_SEQUENCE_NUMBER", "ADL_TTL_APPRAIS", "ADL_APPROVAL_STATUS"]):
            year = dollars(v["ADL_FISCAL_YR"])
            if v["ADL_APPROVAL_STATUS"] != "A" or not 2000 < year <= this_year:
                continue
            key = (year, dollars(v["ADL_SEQUENCE_NUMBER"]))
            if key >= worth.get(v["ADL_PID"], (0, 0, 0))[:2]:
                worth[v["ADL_PID"]] = (*key, dollars(v["ADL_TTL_APPRAIS"]))
        years = Counter(w[0] for w in worth.values())
        year = max(years, key=years.get) if years else 0
        sales = {}
        for t in table("SALES.txt", ["SLH_PID", "SLH_SALE_DATE", "SLH_PRICE", "SLH_QUALIFIED", "SLH_IMPROVED"]):
            if t["SLH_QUALIFIED"] != "Q" or t["SLH_IMPROVED"] != "I" or dollars(t["SLH_PRICE"]) <= 1000:
                continue
            try:
                when = datetime.strptime(t["SLH_SALE_DATE"].split()[0], "%m/%d/%Y").date().isoformat()
            except (ValueError, IndexError):
                continue
            if when > sales.get(t["SLH_PID"], ("",))[0]:
                sales[t["SLH_PID"]] = (when, dollars(t["SLH_PRICE"]))
        pins, parcels = {}, []
        seen = Counter()  # which status and type codes this county uses, printed when nothing passes
        for p in table("Parcel.txt", ["REM_PID", "REM_ACCT_NUM", "REM_PRCL_LOCN_NUM", "REM_PRCL_LOCN_PRE_DIRECTION",
                                      "REM_PRCL_LOCN_STREET", "REM_PRCL_LOCN_STREET_TYPE", "REM_PRCL_LOCN_STR_SFX",
                                      "REM_PRCL_LOCN_POST_DIRECTION", "REM_PRCL_LOCN_CITY", "REM_PRCL_LOCN_ZIP",
                                      "REM_USE_CODE", "REM_PARCEL_STATUS", "REM_PROPERTY_TYPE"]):
            seen[(p["REM_PARCEL_STATUS"], p["REM_PROPERTY_TYPE"], p["REM_USE_CODE"][:1], bool(p["REM_ACCT_NUM"]))] += 1
            if p["REM_PARCEL_STATUS"] != "A" or p["REM_PROPERTY_TYPE"] not in ("R", "") or not p["REM_ACCT_NUM"]:
                continue
            pins[p["REM_PID"]] = p["REM_ACCT_NUM"]
            w, sale = worth.get(p["REM_PID"]), sales.get(p["REM_PID"])
            parcels.append({
                "mpropertyNumber": p["REM_ACCT_NUM"], "mlocStrDir": p["REM_PRCL_LOCN_PRE_DIRECTION"],
                "mlocStrNo": p["REM_PRCL_LOCN_NUM"], "mlocStrName": p["REM_PRCL_LOCN_STREET"],
                "mlocStrSuffix": p["REM_PRCL_LOCN_STREET_TYPE"] or p["REM_PRCL_LOCN_STR_SFX"],
                "mlocStrSuffixDir": p["REM_PRCL_LOCN_POST_DIRECTION"], "mlocCity": p["REM_PRCL_LOCN_CITY"],
                "mlocZipCode": p["REM_PRCL_LOCN_ZIP"], "mClassificationId": p["REM_USE_CODE"],
                "MKT_Tot_Total": w[2] if w and w[0] == year else 0,
                "SaleDate": sale[0] if sale else "", "ValidSale": "Y" if sale else "", "SaleAmount": sale[1] if sale else ""})
        if not parcels:
            models = Counter(d["CONSTR_CNS_MDL_DESC"] for d in table("CONSTRUCTION.txt", ["CONSTR_CNS_MDL_DESC"]))
            print(f"  {county}: no parcel passed; (status, type, use, has number) counts {seen.most_common(15)}; "
                  f"building models {models.most_common(8)}")
        dwellings = [{"PropertyNumber": pins[d["CONSTR_CNS_PID"]], "FinishedLivingArea": d["CONSTR_CNS_AREA_LIVING"],
                      "YearBuilt": d["CONSTRDEP_CNS_AYB"], "Condition": d["CNS_EXT_CNDTN_DESC"],
                      "Grade": re.sub(r"\d+$", "", d["CNS_GRADE"]), "YearRemodeled": d["CONSTRDEP_CNS_YEAR_REMODEL"]}
                     for d in table("CONSTRUCTION.txt", ["CONSTR_CNS_PID", "CONSTR_CNS_AREA_LIVING", "CONSTRDEP_CNS_AYB",
                                                         "CONSTR_CNS_MDL_DESC", "CNS_GRADE", "CNS_EXT_CNDTN_DESC",
                                                         "CONSTRDEP_CNS_YEAR_REMODEL"])
                     if d["CONSTR_CNS_MDL_DESC"].upper() == "RESIDENTIAL" and d["CONSTR_CNS_PID"] in pins]
        points = ohio_points(county)
        find = place_finder(census_areas(list(points.values())))
        places = {p["mpropertyNumber"]: find(points.get(pin_key(p["mpropertyNumber"]))) for p in parcels if not p["mlocCity"]}
        print(f"  {county}: value years {dict(years.most_common(4))}, using {year}; {len(points)} map points (sample "
              f"{list(points)[:3]}), {len(dwellings)} dwellings {dwellings[:2]}, {len(parcels)} parcels "
              f"{[{k: v for k, v in p.items() if k != 'mlocStrName'} for p in parcels[1000:1002]]}; "
              f"{sum(1 for p in parcels if p['mlocCity'])} with a city, {len(sales)} with a sale; land use codes "
              f"{dict(Counter(p['mClassificationId'] for p in parcels).most_common(8))}")

        def rows():
            for row in governmax_rows(county, parcels, dwellings, points, places):
                row["VALUE_YEAR"] = year or None
                yield row
        return write_rows(out, rows())
    return run


STANDALONE.update({name: fetch_vision_oh(name) for name in VISION_ZIPS})


# ---- Massachusetts: the state's free parcel files, one zip per city or town (MassGIS "Property Tax Parcels").
# Each zip holds the assessors' table: address, value, living area, year built, last sale. Massachusetts values are
# set town by town, so each row carries its own fiscal year (FY 2027 = the value as of January 1, 2026, taxed July
# 2026 to June 2027). Owner names and mailing addresses are in the table and are never read.
MASSGIS = "https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/"
MA_FIELDS = ["PROP_ID", "LOC_ID", "TOTAL_VAL", "FY", "LS_DATE", "LS_PRICE", "USE_CODE", "SITE_ADDR", "ADDR_NUM", "FULL_STR",
             "LOCATION", "ZIP", "YEAR_BUILT", "RES_AREA", "LAND_VAL", "LOT_SIZE", "LOT_UNITS"]


def ma_acres(size, units) -> float:
    """LOT_SIZE is in acres where LOT_UNITS is 'A' and in square feet where it is 'S' (a few towns)."""
    try:
        a = float(size or 0)
    except (TypeError, ValueError):
        return 0
    u = str(units or "").strip().upper()
    return a / 43560 if u == "S" or (u != "A" and a >= 1000) else a
# County -> {the state's town number: town name}, from the state's 2020 towns table.
MA_TOWNS = {
    "Barnstable": {20: "Barnstable", 36: "Bourne", 41: "Brewster", 55: "Chatham", 75: "Dennis", 86: "Eastham", 96: "Falmouth", 126: "Harwich", 172: "Mashpee", 224: "Orleans", 242: "Provincetown", 261: "Sandwich", 300: "Truro", 318: "Wellfleet", 351: "Yarmouth"},
    "Berkshire": {4: "Adams", 6: "Alford", 22: "Becket", 58: "Cheshire", 63: "Clarksburg", 70: "Dalton", 90: "Egremont", 98: "Florida", 113: "Great Barrington", 121: "Hancock", 132: "Hinsdale", 148: "Lanesborough", 150: "Lee", 152: "Lenox", 193: "Monterey", 195: "Mount Washington", 200: "New Ashford", 203: "New Marlborough", 209: "North Adams", 225: "Otis", 233: "Peru", 236: "Pittsfield", 249: "Richmond", 260: "Sandisfield", 263: "Savoy", 267: "Sheffield", 283: "Stockbridge", 302: "Tyringham", 313: "Washington", 326: "West Stockbridge", 341: "Williamstown", 345: "Windsor"},
    "Bristol": {3: "Acushnet", 16: "Attleboro", 27: "Berkley", 72: "Dartmouth", 76: "Dighton", 88: "Easton", 94: "Fairhaven", 95: "Fall River", 102: "Freetown", 167: "Mansfield", 201: "New Bedford", 211: "North Attleborough", 218: "Norton", 245: "Raynham", 247: "Rehoboth", 265: "Seekonk", 273: "Somerset", 292: "Swansea", 293: "Taunton", 334: "Westport"},
    "Dukes": {62: "Chilmark", 89: "Edgartown", 104: "Aquinnah", 109: "Gosnold", 221: "Oak Bluffs", 296: "Tisbury", 327: "West Tisbury"},
    "Essex": {7: "Amesbury", 9: "Andover", 30: "Beverly", 38: "Boxford", 71: "Danvers", 92: "Essex", 105: "Georgetown", 107: "Gloucester", 116: "Groveland", 119: "Hamilton", 128: "Haverhill", 144: "Ipswich", 149: "Lawrence", 163: "Lynn", 164: "Lynnfield", 166: "Manchester-by-the-Sea", 168: "Marblehead", 180: "Merrimac", 181: "Methuen", 184: "Middleton", 196: "Nahant", 205: "Newbury", 206: "Newburyport", 210: "North Andover", 229: "Peabody", 252: "Rockport", 254: "Rowley", 258: "Salem", 259: "Salisbury", 262: "Saugus", 291: "Swampscott", 298: "Topsfield", 320: "Wenham", 324: "West Newbury"},
    "Franklin": {13: "Ashfield", 29: "Bernardston", 47: "Buckland", 53: "Charlemont", 66: "Colrain", 68: "Conway", 74: "Deerfield", 91: "Erving", 106: "Gill", 114: "Greenfield", 129: "Hawley", 130: "Heath", 154: "Leverett", 156: "Leyden", 190: "Monroe", 192: "Montague", 204: "New Salem", 217: "Northfield", 223: "Orange", 253: "Rowe", 268: "Shelburne", 272: "Shutesbury", 289: "Sunderland", 312: "Warwick", 319: "Wendell", 337: "Whately"},
    "Hampden": {5: "Agawam", 33: "Blandford", 43: "Brimfield", 59: "Chester", 61: "Chicopee", 85: "East Longmeadow", 112: "Granville", 120: "Hampden", 135: "Holland", 137: "Holyoke", 159: "Longmeadow", 161: "Ludlow", 191: "Monson", 194: "Montgomery", 227: "Palmer", 256: "Russell", 279: "Southwick", 281: "Springfield", 297: "Tolland", 306: "Wales", 325: "West Springfield", 329: "Westfield", 339: "Wilbraham"},
    "Hampshire": {8: "Amherst", 24: "Belchertown", 60: "Chesterfield", 69: "Cummington", 87: "Easthampton", 108: "Goshen", 111: "Granby", 117: "Hadley", 127: "Hatfield", 143: "Huntington", 183: "Middlefield", 214: "Northampton", 230: "Pelham", 237: "Plainfield", 275: "South Hadley", 276: "Southampton", 309: "Ware", 331: "Westhampton", 340: "Williamsburg", 349: "Worthington"},
    "Middlesex": {2: "Acton", 10: "Arlington", 12: "Ashby", 14: "Ashland", 19: "Ayer", 23: "Bedford", 26: "Belmont", 31: "Billerica", 37: "Boxborough", 48: "Burlington", 49: "Cambridge", 51: "Carlisle", 56: "Chelmsford", 67: "Concord", 79: "Dracut", 81: "Dunstable", 93: "Everett", 100: "Framingham", 115: "Groton", 136: "Holliston", 139: "Hopkinton", 141: "Hudson", 155: "Lexington", 157: "Lincoln", 158: "Littleton", 160: "Lowell", 165: "Malden", 170: "Marlborough", 174: "Maynard", 176: "Medford", 178: "Melrose", 198: "Natick", 207: "Newton", 213: "North Reading", 232: "Pepperell", 246: "Reading", 269: "Sherborn", 270: "Shirley", 274: "Somerville", 284: "Stoneham", 286: "Stow", 288: "Sudbury", 295: "Tewksbury", 299: "Townsend", 301: "Tyngsborough", 305: "Wakefield", 308: "Waltham", 314: "Watertown", 315: "Wayland", 330: "Westford", 333: "Weston", 342: "Wilmington", 344: "Winchester", 347: "Woburn"},
    "Nantucket": {197: "Nantucket"},
    "Norfolk": {18: "Avon", 25: "Bellingham", 40: "Braintree", 46: "Brookline", 50: "Canton", 65: "Cohasset", 73: "Dedham", 78: "Dover", 99: "Foxborough", 101: "Franklin", 133: "Holbrook", 175: "Medfield", 177: "Medway", 187: "Millis", 189: "Milton", 199: "Needham", 208: "Norfolk", 220: "Norwood", 238: "Plainville", 243: "Quincy", 244: "Randolph", 266: "Sharon", 285: "Stoughton", 307: "Walpole", 317: "Wellesley", 335: "Westwood", 336: "Weymouth", 350: "Wrentham"},
    "Plymouth": {1: "Abington", 42: "Bridgewater", 44: "Brockton", 52: "Carver", 82: "Duxbury", 83: "East Bridgewater", 118: "Halifax", 122: "Hanover", 123: "Hanson", 131: "Hingham", 142: "Hull", 145: "Kingston", 146: "Lakeville", 169: "Marion", 171: "Marshfield", 173: "Mattapoisett", 182: "Middleborough", 219: "Norwell", 231: "Pembroke", 239: "Plymouth", 240: "Plympton", 250: "Rochester", 251: "Rockland", 264: "Scituate", 310: "Wareham", 322: "West Bridgewater", 338: "Whitman"},
    "Suffolk": {35: "Boston", 57: "Chelsea", 248: "Revere", 346: "Winthrop"},
    "Worcester": {11: "Ashburnham", 15: "Athol", 17: "Auburn", 21: "Barre", 28: "Berlin", 32: "Blackstone", 34: "Bolton", 39: "Boylston", 45: "Brookfield", 54: "Charlton", 64: "Clinton", 77: "Douglas", 80: "Dudley", 84: "East Brookfield", 97: "Fitchburg", 103: "Gardner", 110: "Grafton", 124: "Hardwick", 125: "Harvard", 134: "Holden", 138: "Hopedale", 140: "Hubbardston", 147: "Lancaster", 151: "Leicester", 153: "Leominster", 162: "Lunenburg", 179: "Mendon", 185: "Milford", 186: "Millbury", 188: "Millville", 202: "New Braintree", 212: "North Brookfield", 215: "Northborough", 216: "Northbridge", 222: "Oakham", 226: "Oxford", 228: "Paxton", 234: "Petersham", 235: "Phillipston", 241: "Princeton", 255: "Royalston", 257: "Rutland", 271: "Shrewsbury", 277: "Southborough", 278: "Southbridge", 280: "Spencer", 282: "Sterling", 287: "Sturbridge", 290: "Sutton", 294: "Templeton", 303: "Upton", 304: "Uxbridge", 311: "Warren", 316: "Webster", 321: "West Boylston", 323: "West Brookfield", 328: "Westborough", 332: "Westminster", 343: "Winchendon", 348: "Worcester"},
}


def ma_kind(code) -> str | None:
    """State use codes: 101 one-family home, 102 condominium unit. Towns add their own fourth character."""
    code = str(code or "").strip()[:3]
    return "single family" if code == "101" else "condo" if code == "102" else None


def ma_date(value) -> str | None:
    """'20230824' -> '2023-08-24'; anything that is not a real date -> None."""
    from datetime import date
    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})", str(value or "").strip())
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat() if m and m.group(1) > "1900" else None
    except ValueError:
        return None


def ma_address(site, unit="") -> tuple[str, str] | None:
    """'36 WASHINGTON ST' -> ('36', 'WASHINGTON ST'); '10A MAIN ST' -> ('10', 'MAIN ST #A');
    '12-14 ELM ST' -> ('12', 'ELM ST'); a condo's unit, where the table keeps it apart, goes on the end."""
    text = " ".join(str(site or "").upper().split())
    m = re.match(r"(\d+)(?:\s?-\s?\d+)?(?:\s?([A-Z]|1/2))?\s+(\S.*)$", text)
    if not m or not int(m.group(1)):
        return None
    street = m.group(3)
    if m.group(2):
        street += " #" + m.group(2)
    unit = " ".join(str(unit or "").upper().replace("#", " ").split())
    if unit and len(unit) <= 8 and unit not in re.sub(r"[#,]", " ", street).split() and not street.endswith(" " + unit):
        street += " #" + unit
    return str(int(m.group(1))), street


def ma_rows(county: str, town: str, records, to_lonlat):
    """Houses and condo units of one town. A condo building's units share one address in some towns; where the
    table cannot tell them apart they are left out, so a visitor never lands on a neighbor's unit."""
    rows, seen = [], {}
    for r in records:
        kind = ma_kind(r.get("USE_CODE"))
        unit = r.get("LOCATION") if kind == "condo" else ""
        addr = ma_address(r.get("SITE_ADDR"), unit) or \
            ma_address(f"{r.get('ADDR_NUM') or ''} {r.get('FULL_STR') or ''}", unit)  # some towns fill only the parts
        if not kind or not addr:
            continue
        loc = re.match(r"([MF])_(\d+)_(\d+)$", str(r.get("LOC_ID") or "").strip())
        lon, lat = to_lonlat(loc.group(1), float(loc.group(2)), float(loc.group(3))) if loc else (None, None)
        price, when = int(float(r.get("LS_PRICE") or 0)), ma_date(r.get("LS_DATE"))
        sold = price >= 10000 and when  # deeds for $1 or $100 are family transfers, not sales
        fy = int(float(r.get("FY") or 0))
        rows.append({"COUNTY_PIN": str(r.get("PROP_ID") or "").strip(), "ANUMBER": addr[0], "ST_NAME": addr[1],
                     "CTU_NAME": town, "ZIP": pin_text(r.get("ZIP"))[:5], "CO_NAME": county,
                     "EMV_TOTAL": int(float(r.get("TOTAL_VAL") or 0)), "TOTAL_TAX": 0,
                     "FIN_SQ_FT": int(float(r.get("RES_AREA") or 0)), "YEAR_BUILT": int(float(r.get("YEAR_BUILT") or 0)),
                     "USECLASS1": f"Res {kind}", "DWELL_TYPE": kind,
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": lon, "LAT": lat, "VALUE_YEAR": fy - 1 if fy else None,
                     "EMV_LAND": int(float(r.get("LAND_VAL") or 0)),
                     "ACRES": 0 if kind == "condo" else round(ma_acres(r.get("LOT_SIZE"), r.get("LOT_UNITS")), 4)})
        key = (addr[0], addr[1])
        seen[key] = seen.get(key, 0) + 1
    for row in rows:
        if row["COUNTY_PIN"] and seen[(row["ANUMBER"], row["ST_NAME"])] == 1:
            yield row


def ma_lonlat():
    """The state's parcel ids hold each parcel's center: M_ in meters, F_ in feet, on the Massachusetts state plane."""
    from pyproj import Transformer
    plane = {"M": Transformer.from_crs(26986, 4326, always_xy=True), "F": Transformer.from_crs(2249, 4326, always_xy=True)}

    def convert(unit, x, y):
        lon, lat = plane[unit].transform(x, y)
        return (round(lon, 6), round(lat, 6)) if 41 < lat < 43 and -73.6 < lon < -69.8 else (None, None)
    return convert


def ma_town_files() -> dict[int, str]:
    """Town number -> the newest town zip in the state's public folder."""
    import urllib.parse
    found, token = {}, None
    while True:
        q = {"list-type": "2", "prefix": "shapefiles/l3parcels/L3_SHP_M", "max-keys": "1000"}
        if token:
            q["continuation-token"] = token
        with urllib.request.urlopen(urllib.request.Request(MASSGIS + "?" + urllib.parse.urlencode(q), headers=UA), timeout=120) as r:
            text = r.read().decode()
        for key in re.findall(r"<Key>([^<]+)</Key>", text):
            m = re.search(r"/L3_SHP_M(\d{3})_[^/]*\.zip$", key)
            if m:
                found[int(m.group(1))] = key
        nxt = re.search(r"<NextContinuationToken>([^<]+)<", text)
        if not nxt:
            return found
        token = nxt.group(1)


def ma_town_records(key: str):
    """The assessors' table of one town zip, wanted columns only. MA_ZIPS names a folder of zips already downloaded."""
    import io
    import os
    import zipfile
    import shapefile
    local = Path(os.environ.get("MA_ZIPS", "")) / key.rsplit("/", 1)[-1] if os.environ.get("MA_ZIPS") else None
    if local and local.exists():
        z = zipfile.ZipFile(local)
    else:
        with urllib.request.urlopen(urllib.request.Request(MASSGIS + key, headers=UA), timeout=600) as r:
            z = zipfile.ZipFile(io.BytesIO(r.read()))
    names = [n for n in z.namelist() if re.search(r"Assess[^/]*\.dbf$", n, re.I)]
    if len(names) != 1:
        raise ValueError(f"{key}: expected one assessors' table, found {names}")
    reader = shapefile.Reader(dbf=io.BytesIO(z.read(names[0])), encoding="latin-1")
    have = {f[0] for f in reader.fields[1:]}
    for rec in reader.iterRecords(fields=[f for f in MA_FIELDS if f in have]):
        yield rec.as_dict()


# Boston's state file runs years behind, so Boston comes from the city assessor's own public layer (one per fiscal
# year). Owner and mailing columns exist there and are never requested.
BOSTON = "https://gis.boston.gov/arcgis/rest/services/Assessing/PROPERTY_ASSESSMENT_PARCEL_JOIN_FY{yy}/MapServer/0"
BOSTON_FIELDS = ["pid", "loc_id", "st_num", "st_name", "unit_num", "zip_code", "luc", "living_area", "total_value",
                 "gross_tax", "yr_built"]


def boston_rows(records, fiscal_year: int, to_lonlat):
    """Boston's houses and condo units. Boston is too big for one file, so homes are grouped by ZIP: 'Boston (02128)'."""
    def state_shape():
        for r in records:
            z = re.match(r"\s*(\d{5})", str(r.get("zip_code") or ""))
            yield {"PROP_ID": r.get("pid"), "LOC_ID": r.get("loc_id"), "TOTAL_VAL": r.get("total_value"), "FY": fiscal_year,
                   "USE_CODE": r.get("luc"), "SITE_ADDR": f"{r.get('st_num') or ''} {r.get('st_name') or ''}",
                   "LOCATION": r.get("unit_num"), "ZIP": z.group(1) if z else "", "YEAR_BUILT": r.get("yr_built"),
                   "RES_AREA": r.get("living_area"), "_tax": r.get("gross_tax")}
    taxes = {}

    def remember(rows):
        for r in rows:
            taxes[str(r.get("PROP_ID") or "").strip()] = int(float(r.get("_tax") or 0))
            yield r
    for row in ma_rows("Suffolk", "Boston", remember(state_shape()), to_lonlat):
        row["TOTAL_TAX"] = taxes.get(row["COUNTY_PIN"], 0)
        if row["ZIP"]:
            row["CTU_NAME"] = f"Boston ({row['ZIP']})"
        yield row


def boston_records():
    """(fiscal year, rows) from the newest fiscal-year layer the city has posted."""
    from datetime import date
    for fy in (date.today().year + 1, date.today().year, date.today().year - 1):
        url = BOSTON.format(yy=fy % 100)
        try:
            meta = get_json(url, {"f": "json"}, tries=2)
        except Exception:
            continue
        if not meta.get("fields"):
            continue
        oid = meta.get("objectIdField") or next(
            (f["name"] for f in meta["fields"] if f.get("type") == "esriFieldTypeOID"), "objectid")
        return fy, table_rows(url, BOSTON_FIELDS, "luc IN ('101','102')", oid, page=min(2000, meta.get("maxRecordCount") or 1000))
    raise ValueError("no Boston assessing layer found")


def fetch_ma(name: str):
    def run(out: Path) -> int:
        county = name[:-3]
        files, convert, n = ma_town_files(), ma_lonlat(), 0
        with out.open("w") as fh:
            for number, town in sorted(MA_TOWNS[county].items(), key=lambda kv: kv[1]):
                if number not in files:
                    print(f"  {town}: no file in the state's folder")
                    continue
                try:
                    rows = None
                    if town == "Boston":
                        try:
                            fy, records = boston_records()
                            rows = list(boston_rows(records, fy, convert))
                            print(f"  Boston: {len(rows)} homes from the city's fiscal {fy} layer")
                        except Exception as e:  # the city's server is not reachable: the state's older file stands in
                            print(f"  Boston: city layer FAILED {e!r}")
                    if not rows:
                        rows = list(ma_rows(county, town, ma_town_records(files[number]), convert))
                except Exception as e:  # one town's bad file should not lose the county
                    print(f"  {town}: FAILED {e!r}")
                    continue
                for row in rows:
                    fh.write(json.dumps(row) + "\n")
                n += len(rows)
        return n
    return run


STANDALONE.update({f"{county} MA": fetch_ma(f"{county} MA") for county in MA_TOWNS})


# ---- Connecticut: the state's parcel layer, every town in one table ------------------------------------------
# The state gathers each town's assessor table once a year. Towns assess at 70% of market value as of their last
# revaluation (every five years, on a state schedule), so a town that has just revalued shows its OLD values here
# until the next collection. Owner names and mailing addresses are in the table and are never requested.
CT_LAYER = "https://services3.arcgis.com/3FL1kr7L4LvwA2Kb/ArcGIS/rest/services/Connecticut_CAMA_and_Parcel_Layer/FeatureServer/0"
CT_FIELDS = ["Town_Name", "Location", "Location_1", "ZIP_CODE", "CAMA_Link", "Assessed_Total", "Appraised_Land",
             "Appraised_Building", "Appraised_Outbuilding", "State_Use_Description",
             "Occupancy", "Living_Area", "Sale_Price", "Sale_Date", "AYB"]
# The state's revaluation schedule (Office of Policy and Management, 2023-2037): the year each town revalues next.
# Its values in a file gathered before that October are from five years earlier.
CT_NEXT_REVALUATION = {
    2026: "Ansonia, Bridgewater, Brookfield, Colchester, Columbia, Cornwall, East Hartford, East Haven, East Lyme, Easton, Enfield, Farmington, Griswold, Groton, Guilford, Hartford, Hebron, Killingworth, Lisbon, Manchester, Middlefield, Montville, New Haven, Newtown, Orange, Plainville, Portland, Salem, Vernon, Waterford, West Hartford, Westbrook",
    2027: "Andover, Berlin, Bethel, Bozrah, Bristol, Canaan, Cromwell, Danbury, East Haddam, East Windsor, Glastonbury, Goshen, Granby, Middletown, Morris, New Britain, North Canaan, Plainfield, Preston, Redding, Ridgefield, Roxbury, Simsbury, South Windsor, Southbury, Sprague, Stamford, Sterling, Stonington, Warren, Waterbury, Wilton, Winchester, Naugatuck",
    2028: "Avon, Barkhamsted, Bethany, Bethlehem, Bolton, Burlington, Canton, Chaplin, Cheshire, Chester, Darien, Eastford, East Granby, Essex, Franklin, Hampton, Harwinton, Kent, Killingly, Lebanon, Litchfield, Lyme, Madison, New Canaan, New Hartford, New London, Norfolk, Norwalk, Norwich, Old Saybrook, Rocky Hill, Scotland, Sharon, Sherman, Suffield, Union, Washington, Watertown, Weston, Wethersfield, Willington, Windham, Windsor, Windsor Locks, Woodbury",
    2029: "Bloomfield, Branford, Brooklyn, Canterbury, Coventry, Derby, Hamden, Mansfield, Monroe, New Fairfield, North Branford, North Haven, Old Lyme, Oxford, Pomfret, Prospect, Putnam, Seymour, Stratford, Thompson, Tolland, Torrington, Voluntown, Wallingford, West Haven, Woodbridge",
    2030: "Ashford, Beacon Falls, Bridgeport, Clinton, Colebrook, Deep River, Durham, East Hampton, Ellington, Fairfield, Greenwich, Haddam, Hartland, Ledyard, Marlborough, Meriden, Middlebury, Milford, New Milford, Newington, North Stonington, Plymouth, Salisbury, Shelton, Somers, Southington, Stafford, Thomaston, Trumbull, Westport, Wolcott, Woodstock",
}
CT_VALUED = {town.strip(): year - 5 for year, towns in CT_NEXT_REVALUATION.items() for town in towns.split(",")}


def ct_kind(description, occupancy) -> str | None:
    """Towns word their use codes differently: 'One Family', 'Single Fam MDL-01', 'Res Dwelling', 'Condo NL'.
    A bare 'Residential' counts as a house only where the table says one household lives there."""
    d = " ".join(str(description or "").lower().replace("-", " ").split())
    if "condo" in d:
        return None if re.search(r"com|ind|off|retail|gar|park|boat|dock|stor|land|mun|exempt|apt|conv|vac", d) else "condo"
    if re.search(r"\b(one|single|1) ?fam|^res dwelling$|^sfr\b|^single family", d) and not re.search(r"\b(2|3|4|two|three|four|multi)\b", d):
        return "single family"
    if d in ("residential", "res", "dwelling") and str(occupancy or "").split(".")[0] == "1":
        return "single family"
    return None


def ct_date(value) -> str | None:
    """'8/3/2009', '3/24/2025 0:00', '9/12/2022 12:00:00 AM', '12-Nov-24', epoch milliseconds -> '2009-08-03'."""
    from datetime import date, datetime, timezone
    text = str(value or "").strip()
    try:
        if re.fullmatch(r"\d{11,14}", text):
            d = datetime.fromtimestamp(int(text) / 1000, timezone.utc).date()
        elif m := re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", text):
            d = date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
        elif m := re.match(r"(\d{1,2})-([A-Za-z]{3})-(\d{2})$", text):
            yy = int(m.group(3))
            d = date(2000 + yy if yy <= date.today().year % 100 else 1900 + yy, MONTHS[m.group(2).upper()], int(m.group(1)))
        elif m := re.match(r"(\d{4})-(\d{2})-(\d{2})", text):
            d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        else:
            return None
    except (ValueError, KeyError):
        return None
    return d.isoformat() if date(1950, 1, 1) < d <= date.today() else None


def ct_rows(records):
    """Houses and condo units, every town. The table's value is the assessment (70% of the town's market value);
    the row keeps the market value, which is what a sale price is compared with. A town's units that share one
    address and cannot be told apart are left out."""
    rows, seen = [], {}
    for r in records:
        town = " ".join(str(r.get("Town_Name") or "").replace("_", " ").split()).title()
        town = {"Greenwhich": "Greenwich"}.get(town, town)  # the state's table misspells it
        kind = ct_kind(r.get("State_Use_Description"), r.get("Occupancy"))
        addr = ma_address(str(r.get("Location") or "").replace("#", " #")) or ma_address(r.get("Location_1"))
        assessed = int(float(r.get("Assessed_Total") or 0))
        if not kind or not addr or not town or assessed <= 0:
            continue
        # Market value = assessment / 70%. Hartford assesses homes at a lower share, so where the table's own
        # appraised parts disagree with that by more than 15%, the appraised total is the market value.
        market = round(assessed / 0.7)
        appraised = sum(int(float(r.get(k) or 0)) for k in ("Appraised_Land", "Appraised_Building", "Appraised_Outbuilding"))
        if appraised > 0 and abs(appraised - market) > 0.15 * market:
            market = appraised
        price, when = int(float(r.get("Sale_Price") or 0)), ct_date(r.get("Sale_Date"))
        sold = price >= 10000 and when
        lon, lat = r.get("_pt") or (None, None)
        rows.append({"COUNTY_PIN": str(r.get("CAMA_Link") or "").strip(), "ANUMBER": addr[0], "ST_NAME": addr[1],
                     "CTU_NAME": town, "ZIP": pin_text(r.get("ZIP_CODE"))[:5], "CO_NAME": "Connecticut",
                     "EMV_TOTAL": market, "TOTAL_TAX": 0,
                     "FIN_SQ_FT": int(float(r.get("Living_Area") or 0)), "YEAR_BUILT": int(float(r.get("AYB") or 0)),
                     "USECLASS1": f"Res {kind}", "DWELL_TYPE": kind,
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": lon, "LAT": lat, "VALUE_YEAR": CT_VALUED.get(town)})
        key = (town, addr[0], addr[1])
        seen[key] = seen.get(key, 0) + 1
    for row in rows:
        if row["COUNTY_PIN"] and seen[(row["CTU_NAME"], row["ANUMBER"], row["ST_NAME"])] == 1:
            yield row


def ct_records(page: int = 2000):
    """Every home row of the state layer with the middle of its parcel ("_pt"), paged by object id. The layer hands
    back the middle itself (returnCentroid), which is far lighter than a million outlines."""
    meta = get_json(CT_LAYER, {"f": "json"})
    oid = meta.get("objectIdField") or "OBJECTID"
    page, last = min(page, meta.get("maxRecordCount") or 1000), -1
    while True:
        data = get_json(CT_LAYER + "/query", {
            "where": f"(Living_Area > 300 AND Assessed_Total > 20000) AND {oid} > {last}",
            "outFields": ",".join(CT_FIELDS + [oid]), "orderByFields": oid, "resultRecordCount": page,
            "returnGeometry": "false", "returnCentroid": "true", "outSR": 4326, "f": "json"})
        feats = data.get("features", [])
        for f in feats:
            c = f.get("centroid") or {}
            f["attributes"]["_pt"] = (round(c["x"], 5), round(c["y"], 5)) if c.get("x") and c.get("y") else None
            yield f["attributes"]
        if not feats:
            return
        last = feats[-1]["attributes"][oid]


def fetch_ct(out: Path) -> int:
    n = 0
    with out.open("w") as fh:
        for row in ct_rows(ct_records()):
            fh.write(json.dumps(row) + "\n")
            n += 1
    return n


STANDALONE["Connecticut CT"] = fetch_ct

# ---- Illinois: Cook County Assessor's open data (datacatalog.cookcountyil.gov, Socrata). One table per subject,
# joined by the 14-digit PIN: assessed values, house and condo characteristics, property addresses, map points and
# sales. Only the columns named below are asked for; the address table's owner and mailing columns never are.
# Cook assesses homes at 10% of market value, so market value = assessed value x 10.
COOK = "https://datacatalog.cookcountyil.gov/resource/"
COOK_YEAR = 2026
# Residential classes: 202-210 and 234 one-story to two-story houses, 278 large two-story, 295 townhouse; 299 condo.
COOK_HOUSE = {"202", "203", "204", "205", "206", "207", "208", "209", "210", "234", "278", "295"}


def socrata_rows(dataset: str, select: str, where: str, page: int = 25000, base: str = COOK):
    """Every row of a Socrata open-data table that matches, wanted columns only, paged by row id."""
    after = ""
    while True:
        cond = f"({where}) AND :id > '{after}'" if after else where
        rows = get_json(base + dataset + ".json", {"$select": ":id," + select, "$where": cond, "$order": ":id",
                                                   "$limit": page}, tries=6, timeout=600)
        if not rows:
            return
        yield from rows
        after = rows[-1][":id"]
        if len(rows) < page:
            return


def cook_year(dataset: str) -> str:
    """The table's year column is a number in some tables and text in others."""
    try:
        get_json(COOK + dataset + ".json", {"$where": f"year = {COOK_YEAR}", "$limit": 1})
        return f"year = {COOK_YEAR}"
    except Exception:
        return f"year = '{COOK_YEAR}'"


def cook_value(r: dict) -> int:
    """The newest stage of the year's assessed value: Board of Review, else Assessor certified, else mailed."""
    for stage in ("board_tot", "certified_tot", "mailed_tot"):
        v = dollars(r.get(stage))
        if v > 0:
            return v
    return 0


def cook_place(city, zipcode) -> str:
    """Chicago is too big for one file: its homes are grouped by ZIP, 'Chicago (60614)'."""
    c = " ".join(str(city or "").split()).title()
    z = str(zipcode or "")[:5]
    if c == "Chicago" and z.isdigit():
        return f"Chicago ({z})"
    return c


def cook_sale(rows) -> dict[str, tuple[str, int]]:
    """PIN -> (date, price) of its newest arm's-length single-parcel sale."""
    best: dict[str, tuple[str, int]] = {}
    for r in rows:
        if r.get("is_multisale") in (True, "true") or any(r.get(f) in (True, "true") for f in
                                                           ("sale_filter_less_than_10k", "sale_filter_deed_type",
                                                            "sale_filter_same_sale_within_365")):
            continue
        d, price = str(r.get("sale_date") or "")[:10], dollars(r.get("sale_price"))
        if price >= 10000 and d > best.get(r["pin"], ("",))[0]:
            best[r["pin"]] = (d, price)
    return best


def cook_rows(values, houses, condos, addresses, points, sales):
    """Joined tables -> homes in the Minnesota standard's field names. A PIN with two house cards (two buildings)
    is left out; condo parking spaces and common areas are left out."""
    val = {r["pin"]: (str(r.get("class") or ""), cook_value(r)) for r in values}
    homes: dict[str, tuple[str, int, int]] = {}
    for r in houses:
        cls = str(r.get("class") or "").split(".")[0]
        if cls not in COOK_HOUSE:
            continue
        if r.get("pin_is_multicard") in (True, "true") or r["pin"] in homes:
            homes[r["pin"]] = None
            continue
        homes[r["pin"]] = ("townhouse" if cls == "295" else "single family", dollars(r.get("char_bldg_sf")),
                           dollars(r.get("char_yrblt")))
    for r in condos:
        if r.get("is_parking_space") in (True, "true") or r.get("is_common_area") in (True, "true"):
            continue
        homes[r["pin"]] = None if r["pin"] in homes else ("condo", dollars(r.get("char_unit_sf")),
                                                         dollars(r.get("char_yrblt")))
    addr = {r["pin"]: r for r in addresses}
    for pin, home in homes.items():
        a, pt, v = addr.get(pin), points.get(pin), val.get(pin)
        if not home or not a or not pt or not v or v[1] <= 0:
            continue
        m = re.match(r"(\d+)(?:-\d+)?\s+(\S.*)$", " ".join(str(a.get("prop_address_full") or "").upper().split()))
        if not m or not int(m.group(1)):
            continue
        street = m.group(2)
        if home[0] == "condo":  # the unit is the last word: '5632 W PARK AVE 2' -> 'W PARK AVE #2'
            words = street.replace("#", " ").split()
            if len(words) >= 3 and words[-2] in ("UNIT", "APT"):
                words = words[:-2] + words[-1:]
            if len(words) >= 3 and (re.search(r"\d", words[-1]) or len(words[-1]) == 1) and len(words[-1]) <= 6:
                street = " ".join(words[:-1]) + " #" + words[-1]
        sale = sales.get(pin)
        yield {"COUNTY_PIN": pin, "ANUMBER": str(int(m.group(1))), "ST_NAME": street,
               "CTU_NAME": cook_place(a.get("prop_address_city_name"), a.get("prop_address_zipcode_1")),
               "ZIP": str(a.get("prop_address_zipcode_1") or "")[:5], "CO_NAME": "Cook",
               "EMV_TOTAL": v[1] * 10, "TOTAL_TAX": 0, "FIN_SQ_FT": home[1], "YEAR_BUILT": home[2],
               "USECLASS1": f"Res {home[0]}", "DWELL_TYPE": home[0],
               "SALE_DATE": sale[0] if sale else None, "SALE_VALUE": sale[1] if sale else None,
               "LON": pt[0], "LAT": pt[1], "VALUE_YEAR": COOK_YEAR}


def fetch_cook_il(out: Path) -> int:
    def table(dataset, select, extra=""):
        where = cook_year(dataset) + (f" AND {extra}" if extra else "")
        rows = list(socrata_rows(dataset, select, where))
        print(f"  {dataset}: {len(rows)} rows, sample {rows[:1]}")
        return rows
    values = table("uzyt-m557", "pin,class,mailed_tot,certified_tot,board_tot")
    houses = table("x54s-btds", "pin,class,card,pin_is_multicard,char_bldg_sf,char_yrblt")
    condos = table("3r7i-mrz4", "pin,char_unit_sf,char_yrblt,is_parking_space,is_common_area")
    addresses = table("3723-97qp", "pin,prop_address_full,prop_address_city_name,prop_address_zipcode_1")
    # The parcel-location table may not hold the newest year yet, and a query for a missing year scans the whole
    # (all-years) table until it times out. Parcels don't move, so use the newest year that answers quickly.
    loc_year = None
    for y in (COOK_YEAR, COOK_YEAR - 1, COOK_YEAR - 2):
        for cond in (f"year = {y}", f"year = '{y}'"):
            try:
                if get_json(COOK + "nj4t-kc8j.json", {"$select": "pin", "$where": cond, "$limit": 1}, tries=1, timeout=90):
                    loc_year = cond
                    break
            except Exception as e:
                print(f"  nj4t-kc8j {cond}: {e!r}")
        if loc_year:
            break
    print("  map points from", loc_year)
    points = {r["pin"]: (round(float(r["lon"]), 6), round(float(r["lat"]), 6))
              for r in socrata_rows("nj4t-kc8j", "pin,lon,lat", loc_year or f"year = {COOK_YEAR - 1}")
              if r.get("lat") and r.get("lon")}
    print(f"  nj4t-kc8j: {len(points)} map points")
    sales = cook_sale(socrata_rows("wvhk-k5uv", "pin,sale_date,sale_price,is_multisale,sale_filter_less_than_10k,"
                                   "sale_filter_deed_type,sale_filter_same_sale_within_365",
                                   f"sale_date >= '{COOK_YEAR - 5}-01-01T00:00:00'"))
    print(f"  sales kept: {len(sales)}")
    return write_rows(out, split_big_cities(list(cook_rows(values, houses, condos, addresses, points, sales))))


STANDALONE["Cook IL"] = fetch_cook_il


LAKE_IL_PARCELS = "https://services3.arcgis.com/HESxeTbDliKKvec2/arcgis/rest/services/OpenData_ParcelPolygons/FeatureServer/0"
LAKE_IL_EXTRACT = "https://www.lakecountyil.gov/DocumentCenter/View/88939/Lake-County-Updated-03032026"


def fetch_lake_il(out: Path) -> int:
    """Lake County, Illinois posts a yearly data extract (one spreadsheet, lakecountyil.gov/3942/Data-Extract) with
    each parcel's market value, living area, year built, last sales and tax; its open parcel layer gives each PIN's
    inside point. Six townships stopped sending home details to the county in 2019, so their homes lack sizes."""
    import tempfile
    import openpyxl
    from collections import Counter
    url = LAKE_IL_EXTRACT
    try:
        page = urllib.request.urlopen(urllib.request.Request("https://www.lakecountyil.gov/3942/Data-Extract", headers=UA),
                                      timeout=120).read().decode("utf-8", "replace")
        m = re.search(r'(/DocumentCenter/View/\d+/Lake-County-Updated-\d+)', page)
        if m:
            url = "https://www.lakecountyil.gov" + m.group(1)
    except Exception as e:  # the page is only a convenience; the known file still works
        print("  Lake IL: extract page not read:", repr(e)[:200])
    print("  Lake IL extract:", url)
    points = {}
    for r in table_rows(LAKE_IL_PARCELS, ["PIN", "INSIDE_X", "INSIDE_Y"]):
        try:
            x, y = float(r["INSIDE_X"]), float(r["INSIDE_Y"])
        except (TypeError, ValueError):
            continue
        if r.get("PIN") and 41 < y < 43 and -89 < x < -87:
            points[re.sub(r"\D", "", str(r["PIN"]))] = (round(x, 6), round(y, 6))
    print(f"  Lake IL: {len(points)} map points")
    want = ["ASMT_YEAR", "PIN", "card", "land_use_code", "class_desc_pardat", "total_sfla", "liv_sq_ft",
            "improve_year_built", "year_built", "mkt_total_assyr", "assess_total_assyr", "curr_yr_total_tax",
            "sale_amt1", "sale_date1", "qual_sale1", "situs_addr_line_1", "situs_addr_city", "situs_addr_zip_legdat"]
    rows, seen, uses, quals = [], Counter(), Counter(), Counter()
    with tempfile.TemporaryFile() as tmp:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=1800) as r:
            while chunk := r.read(1 << 20):
                tmp.write(chunk)
        tmp.seek(0)
        it = openpyxl.load_workbook(tmp, read_only=True).worksheets[0].iter_rows(values_only=True)
        head = [str(h or "").strip() for h in next(it)]
        col = {h: head.index(h) for h in want if h in head}
        print("  Lake IL: columns missing:", [h for h in want if h not in col])
        for raw in it:
            g = lambda h: raw[col[h]] if h in col and col[h] < len(raw) else None
            use = str(g("land_use_code") or "")
            uses[use] += 1
            size = dollars(g("total_sfla")) or dollars(g("liv_sq_ft"))
            if not use.startswith(("40", "45", "46")) or size <= 0:
                continue
            pin = re.sub(r"\D", "", str(g("PIN") or ""))
            seen[pin] += 1
            m = re.match(r"(\d+)(?:-\d+)?\s+(\S.*)$", " ".join(str(g("situs_addr_line_1") or "").upper().split()))
            pt = points.get(pin)
            value = dollars(g("mkt_total_assyr")) or dollars(g("assess_total_assyr")) * 3
            if not m or not int(m.group(1)) or not pt or value <= 0:
                continue
            q = str(g("qual_sale1") or "").strip().upper()
            quals[q] += 1
            price, when = dollars(g("sale_amt1")), str(g("sale_date1") or "")[:10]
            sale_ok = q in ("Y", "Q", "YES", "QUALIFIED", "1", "TRUE") and price >= 10000 and re.match(r"\d{4}-\d\d-\d\d", when)
            kind = "condo" if "CONDO" in use.upper() else "single family"
            rows.append({"COUNTY_PIN": pin, "ANUMBER": str(int(m.group(1))), "ST_NAME": m.group(2),
                         "CTU_NAME": " ".join(str(g("situs_addr_city") or "").split()).title(),
                         "ZIP": str(g("situs_addr_zip_legdat") or "")[:5], "CO_NAME": "Lake", "EMV_TOTAL": value,
                         "TOTAL_TAX": round(float(g("curr_yr_total_tax") or 0)), "FIN_SQ_FT": size,
                         "YEAR_BUILT": dollars(g("improve_year_built")) or dollars(g("year_built")),
                         "USECLASS1": f"Res {kind}", "DWELL_TYPE": kind,
                         "SALE_DATE": when if sale_ok else None, "SALE_VALUE": price if sale_ok else None,
                         "LON": pt[0], "LAT": pt[1], "VALUE_YEAR": dollars(g("ASMT_YEAR")) or 2025})
    rows = [r for r in rows if seen[r["COUNTY_PIN"]] == 1]  # several building cards on one PIN: skip
    print(f"  Lake IL: land uses {uses.most_common(15)}; sale flags {quals.most_common(8)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Lake")))


STANDALONE["Lake IL"] = fetch_lake_il


MECK_ZIPS = "https://meckgis.mecklenburgcountync.gov/server/rest/services/ParcelsZoningZipcode/FeatureServer/0"
MECK_CAMA = "https://meckgis.mecklenburgcountync.gov/server/rest/services/CamaDataTables/FeatureServer"


def fetch_mecklenburg_nc(out: Path) -> int:
    """Mecklenburg County's public CAMA tables (meckgis CamaDataTables): tb_allparceldata gives each parcel's tax year,
    land use, market value, heated area, location, latitude/longitude and last sale; tb_allbuildings gives year built.
    Owner and billing fields are never requested."""
    from collections import Counter
    from datetime import datetime, timezone
    builds: dict[str, list] = {}
    for r in table_rows(MECK_CAMA + "/1", ["parcelid", "yearbuilt", "buildingtype", "finishedarea"], oid="objectid"):
        pid = str(r.get("parcelid") or "").strip()
        if pid and dollars(r.get("finishedarea")) > 0:
            builds.setdefault(pid, []).append(r)
    print(f"  Mecklenburg: {len(builds)} parcels with a building")
    zips: dict[str, tuple] = {}  # the CAMA table's zipcode is the owner's billing ZIP; this layer has the parcel's own
    for r in table_rows(MECK_ZIPS, ["pid", "zip", "po_name"], oid="objectid"):
        z = str(r.get("zip") or "").strip()[:5]
        if r.get("pid") and re.fullmatch(r"\d{5}", z):
            zips[str(r["pid"]).strip()] = (z, " ".join(str(r.get("po_name") or "").split()).title())
    print(f"  Mecklenburg: {len(zips)} parcels with a ZIP")
    want = ["parcelid", "yearid", "landusecode", "gis1", "gis2", "totalmarketvalue", "num_heatedarea", "location_address",
            "streetnumber", "locationcity", "landuse_description", "saleprice", "saledate", "salesvalidity"]
    rows, uses, valid, years = [], Counter(), Counter(), Counter()
    for r in table_rows(MECK_CAMA + "/3", want, oid="objectid"):
        use = " ".join(str(r.get("landuse_description") or "").upper().split())
        uses[use] += 1
        if "COMMON" in use or not re.match(r"(SINGLE FAMILY RESIDENTIAL|RURAL HOMESITE|RESIDENTIAL AFFORDABLE|TOWN ?HOUSE|"
                                           r"MULTI FAMILY TOWNHOUSE|CONDOMINIUM)", use):
            continue  # land use names, not codes: the R1xx codes also cover some schools, churches and common areas
        pid = str(r.get("parcelid") or "").strip()
        b = builds.get(pid) or []
        if len(b) != 1:
            continue
        try:
            lon, lat = float(r.get("gis1")), float(r.get("gis2"))
        except (TypeError, ValueError):
            continue
        if not (33 < lat < 37 and -82 < lon < -79):
            continue
        city = " ".join(str(r.get("locationcity") or "").split())
        full = " ".join(str(r.get("location_address") or "").upper().split())
        full = re.sub(rf"\s+{re.escape(city.upper())}\s+NC$" if city else r"\s+NC$", "", full)
        zp, po = zips.get(pid, ("", ""))
        if city.upper() in ("", "UNINC"):  # unincorporated: the post office name, e.g. Charlotte or Huntersville
            city = po
        m = re.match(r"(\d+)\s+(.+)$", full)
        if not m:
            continue
        kind = "condo" if "CONDO" in use or "TOWN" in use or "CONDO" in str(b[0].get("buildingtype") or "").upper() else "single family"
        yr = int(r.get("yearid") or 0)
        years[yr] += 1
        v = str(r.get("salesvalidity") or "").strip().upper()
        valid[v] += 1
        price, when = dollars(r.get("saleprice")), None
        if r.get("saledate"):
            when = datetime.fromtimestamp(int(r["saledate"]) / 1000, timezone.utc).strftime("%Y-%m-%d")
        # Blank validity = a qualified sale: 18k blank R100 sales since 2025 ran at a 0.78 value/price ratio, the coded ones are exclusions.
        sale_ok = v == "" and price >= 10000 and when
        rows.append({"COUNTY_PIN": pid, "ANUMBER": str(int(m.group(1))), "ST_NAME": m.group(2),
                     "CTU_NAME": city.title(), "ZIP": zp, "CO_NAME": "Mecklenburg",
                     "EMV_TOTAL": dollars(r.get("totalmarketvalue")), "TOTAL_TAX": 0,
                     "FIN_SQ_FT": dollars(r.get("num_heatedarea")) or dollars(b[0].get("finishedarea")),
                     "YEAR_BUILT": dollars(b[0].get("yearbuilt")), "USECLASS1": f"Res {kind}", "DWELL_TYPE": kind,
                     "SALE_DATE": when if sale_ok else None, "SALE_VALUE": price if sale_ok else None,
                     "LON": round(lon, 6), "LAT": round(lat, 6), "VALUE_YEAR": yr})
    rows = [r for r in rows if r["EMV_TOTAL"] > 0 and r["FIN_SQ_FT"] > 0]
    print(f"  Mecklenburg: land uses {uses.most_common(15)}; sale validity {valid.most_common(10)}; "
          f"tax years {years.most_common(3)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Mecklenburg")))


STANDALONE["Mecklenburg NC"] = fetch_mecklenburg_nc


NC1MAP = "https://services.nconemap.gov/secure/rest/services/NC1Map_Parcels/FeatureServer/0"


def nc1map_points(county: str) -> dict:
    """The state's NC OneMap parcel points for one county: parcel number -> ((lon, lat), structure year).
    The state layer has values but no home sizes, so it only places homes and dates them; sizes come from the county."""
    pts = {}
    for r in table_rows(NC1MAP, ["parno", "structyear", "scity", "szip"], where=f"cntyname='{county}'", oid="objectid",
                        geom=True):
        if r.get("parno") and r.get("_pt"):
            v = (r["_pt"], int(r.get("structyear") or 0), " ".join(str(r.get("scity") or "").split()).title(),
                 str(r.get("szip") or "").strip()[:5])
            pts[str(r["parno"]).strip()] = v
            pts.setdefault(re.sub(r"\D", "", str(r["parno"]).split(".")[0]), v)  # "4676599232.000" -> "4676599232"
    print(f"  {county}: {len(pts)} state parcel points")
    return pts


DURHAM_DB = "https://dconc.gov/Tax-Administration1/Documents/{year}_real_property_db_with_bill_amount.csv"


def fetch_durham_nc(out: Path) -> int:
    """Durham County's real property database CSV (dconc.gov Real Property Database page): value, heated area,
    last sale, bill amount, site address; owner and mailing columns are never kept. Map points and year built come
    from the state's NC OneMap parcel layer (parno = PIN). The file has no sale-qualification code, so a sale counts
    only when its price is between half and twice the current value (drops gifts, foreclosures and bulk deeds)."""
    import csv
    import io
    from collections import Counter
    from datetime import date
    pts = nc1map_points("Durham")
    text = None
    for year in (date.today().year + 1, date.today().year, date.today().year - 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(DURHAM_DB.format(year=year), headers=UA), timeout=900) as r:
                text, vy = r.read().decode("utf-8-sig", "replace"), year
            break
        except Exception as e:  # noqa: BLE001
            print(f"  Durham {year}: {e}")
    if not text:
        return 0
    rows, classes, missing = [], Counter(), 0
    for r in csv.DictReader(io.StringIO(text)):
        g = lambda k: "" if str(r.get(k) or "").strip().upper() == "NULL" else str(r.get(k) or "").strip()
        cls = " ".join(g("LAND_CLASS").upper().split())
        classes[cls] += 1
        if not cls.startswith("RES") or re.search(r"VAC|2-FAM|3-FAM|4-FAM|MULTI|DUPLEX|MOBILE|MANUF|COMMON|\bMH\b", cls):
            continue
        size, value = dollars(g("HEATED_AREA")), dollars(g("TOTAL_PROP_VALUE"))
        if size < 300 or value <= 0 or dollars(g("Number_of_Buildings")) != 1:
            continue
        m = re.match(r"(\d+)\s+(.+)$", " ".join(g("LOCATION_ADDR").upper().split()))
        p = pts.get(g("PIN"))
        if not m or not int(m.group(1)) or not p:
            missing += not p
            continue
        price, when = dollars(g("PKG_SALE_PRICE")), g("PKG_SALE_DATE").replace("/", "-")[:10]
        sold = price >= 10000 and re.fullmatch(r"\d{4}-\d\d-\d\d", when) and value / 2 <= price <= value * 2
        kind = "condo" if re.search(r"CONDO|TOWN", cls) else "single family"
        rows.append({"COUNTY_PIN": g("PIN"), "ANUMBER": str(int(m.group(1))), "ST_NAME": m.group(2),
                     "CTU_NAME": g("PHYADDR_CITY").title(), "ZIP": g("PHYADDR_ZIP")[:5], "CO_NAME": "Durham",
                     "EMV_TOTAL": value, "TOTAL_TAX": dollars(g("ORIGINAL_BILL_AMOUNT")), "FIN_SQ_FT": size,
                     "YEAR_BUILT": p[1] or None, "USECLASS1": "Residential", "DWELL_TYPE": kind,
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": p[0][0], "LAT": p[0][1], "VALUE_YEAR": int(g("YEAR") or vy)})
    print(f"  Durham: land classes {classes.most_common(25)}; {missing} homes without a state map point; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Durham")))


STANDALONE["Durham NC"] = fetch_durham_nc


WAKE_PARCELS = "https://maps.wakegov.com/arcgis/rest/services/Property/Parcels/MapServer/0"


def fetch_wake_nc(out: Path) -> int:
    """Wake County's public parcel layer (maps.wakegov.com; maps.wake.gov and services.wake.gov time out from GitHub):
    assessed value, heated area, year built, last sale, site address, city and ZIP per parcel. Owner fields are never
    requested. No sale-qualification code, so a sale counts only between half and twice the current value."""
    from collections import Counter
    from datetime import datetime, timezone
    want = ["PIN_NUM", "TOTAL_VALUE_ASSD", "HEATEDAREA", "YEAR_BUILT", "TOTSALPRICE", "SALE_DATE", "SITE_ADDRESS",
            "CITY_DECODE", "ZIPNUM", "TYPE_USE_DECODE", "DESIGN_STYLE_DECODE", "UNITS", "TOTSTRUCTS"]
    rows, styles = [], Counter()
    for r in table_rows(WAKE_PARCELS, want, where="HEATEDAREA > 0", oid="OBJECTID", geom=True):
        if str(r.get("TYPE_USE_DECODE") or "").strip().upper() != "SINGLFAM" or int(r.get("TOTSTRUCTS") or 0) > 1 \
                or float(r.get("UNITS") or 0) > 1:
            continue
        style = str(r.get("DESIGN_STYLE_DECODE") or "").strip()
        styles[style] += 1
        size, value = dollars(r.get("HEATEDAREA")), dollars(r.get("TOTAL_VALUE_ASSD"))
        m = re.match(r"(\d+)\s+(.+)$", " ".join(str(r.get("SITE_ADDRESS") or "").upper().split()))
        if not m or not int(m.group(1)) or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        price, when = dollars(r.get("TOTSALPRICE")), None
        if r.get("SALE_DATE"):
            when = datetime.fromtimestamp(int(r["SALE_DATE"]) / 1000, timezone.utc).strftime("%Y-%m-%d")
        sold = price >= 10000 and when and value / 2 <= price <= value * 2
        rows.append({"COUNTY_PIN": str(r.get("PIN_NUM") or "").strip(), "ANUMBER": str(int(m.group(1))), "ST_NAME": m.group(2),
                     "CTU_NAME": " ".join(str(r.get("CITY_DECODE") or "").split()).title(),
                     "ZIP": str(r.get("ZIPNUM") or "").strip()[:5], "CO_NAME": "Wake", "EMV_TOTAL": value, "TOTAL_TAX": 0,
                     "FIN_SQ_FT": size, "YEAR_BUILT": r.get("YEAR_BUILT"), "USECLASS1": "Residential",
                     "DWELL_TYPE": "condo" if re.search(r"CONDO|TOWN", style.upper()) else "single family",
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    print(f"  Wake: styles {styles.most_common(15)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Wake")))


STANDALONE["Wake NC"] = fetch_wake_nc


IREDELL_PARCELS = "https://maps.iredellcountync.gov/server/rest/services/Data/TaxSQL_Parcels/FeatureServer/0"


def fetch_iredell_nc(out: Path) -> int:
    """Iredell County's public tax parcel layer (maps.iredellcountync.gov TaxSQL_Parcels): value, heated area, actual
    year built, last sale with its qualification code (Q = qualified), site address. Its CITY/ZIP columns are the
    owner's mailing address, so the site city and ZIP come from the state's NC OneMap layer (PIN = parno). Owner and
    mailing fields are never requested."""
    from collections import Counter
    from datetime import datetime
    places = nc1map_points("Iredell")
    want = ["PIN", "HouseNumber", "SDIR", "STREET", "STYPE", "ST_SUFFIX", "CityLocationDescription", "Total_Value",
            "Actual_Heated_Area", "AYB", "Sale_Date", "Sales_Price", "QualifiedCode", "Building_Use", "Tax_Year"]
    seen, recs = Counter(), []
    for r in table_rows(IREDELL_PARCELS, want, where="Actual_Heated_Area > 0", oid="OBJECTID", geom=True):
        pin = re.sub(r"\D", "", str(r.get("PIN") or "").split(".")[0])
        seen[pin] += 1
        recs.append((pin, r))
    rows, years = [], Counter()
    for pin, r in recs:
        if seen[pin] != 1 or str(r.get("Building_Use") or "").strip() != "01":
            continue  # 01 = single-family dwelling; a parcel listed twice has two buildings
        years[r.get("Tax_Year")] += 1
        num = re.sub(r"\D", "", str(r.get("HouseNumber") or ""))
        street = " ".join(str(r.get(k) or "").strip() for k in ("SDIR", "STREET", "STYPE", "ST_SUFFIX")).upper()
        street = " ".join(street.split())
        size, value = dollars(r.get("Actual_Heated_Area")), dollars(r.get("Total_Value"))
        pt = r.get("_pt")
        if not num or not int(num) or not street or size < 300 or value <= 0 or not pt:
            continue
        place = places.get(pin) or (None, 0, "", "")
        town = str(r.get("CityLocationDescription") or "").strip()
        city = town if re.fullmatch(r"[A-Za-z .]+", town) else place[2]
        when = None
        try:
            when = datetime.strptime(str(r.get("Sale_Date") or "").strip()[:10], "%m/%d/%Y").strftime("%Y-%m-%d")
        except ValueError:
            pass
        price = dollars(r.get("Sales_Price"))
        sold = price >= 10000 and when and str(r.get("QualifiedCode") or "").strip().upper() == "Q"
        rows.append({"COUNTY_PIN": pin, "ANUMBER": str(int(num)), "ST_NAME": street, "CTU_NAME": city.title(),
                     "ZIP": place[3], "CO_NAME": "Iredell", "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size,
                     "YEAR_BUILT": r.get("AYB"), "USECLASS1": "Residential", "DWELL_TYPE": "single family",
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": pt[0], "LAT": pt[1], "VALUE_YEAR": int(r.get("Tax_Year") or 2026)})
    print(f"  Iredell: tax years {years.most_common(3)}; {len(rows)} homes; "
          f"{sum(1 for r in rows if r['ZIP'])} with a state ZIP")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Iredell")))


STANDALONE["Iredell NC"] = fetch_iredell_nc


ZCTA_FILE = "https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_zcta520_500k.zip"


def zips_at(points: list) -> list[str]:
    """The Census ZIP code tabulation area holding each (lon, lat), or "" (for files with no site ZIP)."""
    return areas_at(ZCTA_FILE, "ZCTA5", points)


def places_at(points: list, state_fips: str) -> list[str]:
    """The Census place (city, town or census-designated place) holding each (lon, lat), or "" outside every place
    (for files with no site city)."""
    return areas_at(f"https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_{state_fips}_place_500k.zip", "NAME", points)


def areas_at(file_url: str, field: str, points: list) -> list[str]:
    """The value of `field` (first column whose name starts with it) for the Census shape holding each (lon, lat)."""
    import io
    import shapefile
    if not points:
        return []
    z = open_zip(file_url)
    names = z.namelist()
    shp = shapefile.Reader(shp=io.BytesIO(z.read(next(n for n in names if n.endswith(".shp")))),
                           dbf=io.BytesIO(z.read(next(n for n in names if n.endswith(".dbf")))))
    key = next(i for i, f in enumerate(shp.fields[1:]) if f[0].upper() == field) if any(
        f[0].upper() == field for f in shp.fields[1:]) else next(i for i, f in enumerate(shp.fields[1:]) if f[0].upper().startswith(field))
    x0, x1 = min(p[0] for p in points) - 0.2, max(p[0] for p in points) + 0.2
    y0, y1 = min(p[1] for p in points) - 0.2, max(p[1] for p in points) + 0.2
    grid: dict[tuple, list] = {}
    for sr in shp.iterShapeRecords():
        b = sr.shape.bbox
        if b[2] < x0 or b[0] > x1 or b[3] < y0 or b[1] > y1:
            continue
        parts = list(sr.shape.parts) + [len(sr.shape.points)]
        rings = [sr.shape.points[parts[i]:parts[i + 1]] for i in range(len(parts) - 1)]
        item = (sr.record[key], b, rings)
        for gx in range(int(b[0] * 10) - 1, int(b[2] * 10) + 1):
            for gy in range(int(b[1] * 10) - 1, int(b[3] * 10) + 1):
                grid.setdefault((gx, gy), []).append(item)

    def inside(x, y, rings):
        hit = False
        for ring in rings:
            for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
                if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
                    hit = not hit
        return hit
    out = []
    for x, y in points:
        found = ""
        for code, b, rings in grid.get((int(x * 10), int(y * 10)), []):
            if b[0] <= x <= b[2] and b[1] <= y <= b[3] and inside(x, y, rings):
                found = str(code)
                break
        out.append(found)
    return out


CUMBERLAND_PARCELS = "https://gis.co.cumberland.nc.us/server/rest/services/Tax/Parcels/MapServer/0"


def fetch_cumberland_nc(out: Path) -> int:
    """Cumberland County's public tax parcel layer (gis.co.cumberland.nc.us Tax/Parcels): value, heated area, year
    built, building type, last sale, site address and centroid. HEATED_AREA is text there, so filtering is done here.
    CITY/ZIP are the owner's mailing address; the site city and ZIP come from the state's NC OneMap layer. Owner and
    mailing fields are never requested. No sale-qualification code: a sale counts only between half and twice the
    current value."""
    from collections import Counter
    want = ["PIN", "LOCATION_ADDR", "TOTAL_PROP_VALUE", "HEATED_AREA", "YEAR_BUILT", "PKG_SALE_DATE", "PKG_SALE_PRICE",
            "LAND_CLASS", "BLDG_TYPE", "UNITS", "CITY_LIMITS"]
    seen, recs, classes, types = Counter(), [], Counter(), Counter()
    for r in table_rows(CUMBERLAND_PARCELS, want, oid="OBJECTID", geom=True):
        if dollars(r.get("HEATED_AREA")) <= 0:
            continue
        pin = re.sub(r"\D", "", str(r.get("PIN") or ""))
        seen[pin] += 1
        recs.append((pin, r))
    rows = []
    for pin, r in recs:
        cls = " ".join(str(r.get("LAND_CLASS") or "").upper().split())
        btype = " ".join(str(r.get("BLDG_TYPE") or "").upper().split())
        classes[cls] += 1
        types[btype] += 1
        if seen[pin] != 1 or not re.match(r"[RF]\d+-(RES|RURAL)", cls) or \
                not re.match(r"(R1-SINGLE|R5-TOWN|RM-MODULAR|RL-RES-LOG)", btype):
            continue
        size, value, year = dollars(r.get("HEATED_AREA")), dollars(r.get("TOTAL_PROP_VALUE")), dollars(r.get("YEAR_BUILT"))
        m = re.match(r"(\d+)\s+(.+)$", " ".join(str(r.get("LOCATION_ADDR") or "").upper().split()))
        if not r.get("_pt"):
            continue
        lon, lat = r["_pt"]
        if not m or not int(m.group(1)) or size < 300 or value <= 0 or not (33 < lat < 37 and -80 < lon < -78):
            continue
        town = str(r.get("CITY_LIMITS") or r.get("City_Limits") or "").split(",")[0].replace(" TWN", "").strip()
        when = str(r.get("PKG_SALE_DATE") or "").replace("/", "-")[:10]
        if isinstance(r.get("PKG_SALE_DATE"), (int, float)):
            from datetime import datetime, timezone
            when = datetime.fromtimestamp(int(r["PKG_SALE_DATE"]) / 1000, timezone.utc).strftime("%Y-%m-%d")
        price = dollars(r.get("PKG_SALE_PRICE"))
        sold = price >= 10000 and re.fullmatch(r"\d{4}-\d\d-\d\d", when) and value / 2 <= price <= value * 2
        rows.append({"COUNTY_PIN": pin, "ANUMBER": str(int(m.group(1))), "ST_NAME": m.group(2), "CTU_NAME": town.title(),
                     "ZIP": "", "CO_NAME": "Cumberland", "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size,
                     "YEAR_BUILT": year or None, "USECLASS1": "Residential",
                     "DWELL_TYPE": "condo" if "TOWN" in btype else "single family",
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": lon, "LAT": lat, "VALUE_YEAR": 2026})
    print(f"  Cumberland: land classes {classes.most_common(15)}; building types {types.most_common(15)}; {len(rows)} homes")
    zips = zips_at([(r["LON"], r["LAT"]) for r in rows])
    for r, z in zip(rows, zips):
        r["ZIP"] = z
    print(f"  Cumberland: {sum(1 for z in zips if z)} homes placed in a ZIP area")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Cumberland")))


STANDALONE["Cumberland NC"] = fetch_cumberland_nc


ONSLOW_PARCELS = "https://gismaps.onslowcountync.gov/server/rest/services/WEB_PUBLICATIONS/County_Map_Layers/MapServer/0"


def fetch_onslow_nc(out: Path) -> int:
    """Onslow County's public parcel layer (gismaps.onslowcountync.gov County_Map_Layers): tax market value, heated
    square feet, year built, last sale with its sale code ("00-" = qualified), site address, city and ZIP. Owner and
    mailing fields are never requested."""
    from collections import Counter
    from datetime import datetime
    want = ["PIN", "ADRNO", "PHYSICALADDRESS", "PHYSICALCITY", "PHYSICALZIP", "TAXMARKETVALUE", "HEATEDSQUAREFEET",
            "YEARBUILT", "SALEDATE", "SALEPRICE", "SALECODE", "PROPERTYTYPE", "TOTALCARDS", "VALUEYEAR"]
    rows, kinds = [], Counter()
    for r in table_rows(ONSLOW_PARCELS, want, where="HEATEDSQUAREFEET > 0", oid="OBJECTID", geom=True):
        kinds[str(r.get("PROPERTYTYPE"))] += 1
        if str(r.get("PROPERTYTYPE") or "").strip().upper() != "R" or int(r.get("TOTALCARDS") or 0) != 1:
            continue
        size, value = dollars(r.get("HEATEDSQUAREFEET")), dollars(r.get("TAXMARKETVALUE"))
        m = re.match(r"(\d+)\s+(.+)$", " ".join(str(r.get("PHYSICALADDRESS") or "").upper().split()))
        if not m or not int(m.group(1)) or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        when = None
        try:
            when = datetime.strptime(str(r.get("SALEDATE") or "").strip().title(), "%d-%b-%y").strftime("%Y-%m-%d")
        except ValueError:
            pass
        price = dollars(r.get("SALEPRICE"))
        sold = price >= 10000 and when and str(r.get("SALECODE") or "").startswith("00-")
        rows.append({"COUNTY_PIN": str(r.get("PIN") or "").strip(), "ANUMBER": str(int(m.group(1))), "ST_NAME": m.group(2),
                     "CTU_NAME": " ".join(str(r.get("PHYSICALCITY") or "").split()).title().replace("N Topsail", "North Topsail"),
                     "ZIP": str(r.get("PHYSICALZIP") or "").strip()[:5], "CO_NAME": "Onslow", "EMV_TOTAL": value,
                     "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": dollars(r.get("YEARBUILT")) or None,
                     "USECLASS1": "Residential", "DWELL_TYPE": "single family",
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": int(r.get("VALUEYEAR") or 2026)})
    print(f"  Onslow: property types {kinds.most_common(8)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Onslow")))


STANDALONE["Onslow NC"] = fetch_onslow_nc

HENDERSON_PARCELS = "https://gisweb.hendersoncountync.gov/arcgis/rest/services/Parcels/FeatureServer/0"


def fetch_henderson_nc(out: Path) -> int:
    """Henderson County's public parcel layer (gisweb.hendersoncountync.gov Parcels): value, heated area, land class,
    last sale, site address, city, ZIP and centroid. It has no year built, so that comes from the state's NC OneMap
    layer (parno = PIN). Owner and mailing fields are never requested. No sale-qualification code: a sale counts only
    between half and twice the current value."""
    from collections import Counter
    from datetime import datetime, timezone
    places = nc1map_points("Henderson")
    want = ["PIN", "LOCATION_ADDR", "PHYADDR_CITY", "PHYADDR_ZIP", "LAND_CLASS", "TOTAL_PROP_VALUE", "HEATED_AREA",
            "PKG_SALE_DATE", "PKG_SALE_PRICE"]
    rows, classes, noyear = [], Counter(), 0
    for r in table_rows(HENDERSON_PARCELS, want, where="HEATED_AREA > 0", oid="OBJECTID", geom=True):
        cls = " ".join(str(r.get("LAND_CLASS") or "").upper().split())
        classes[cls] += 1
        if not cls.startswith("RES") or re.search(r"VAC|2-FAM|3-FAM|4-FAM|MULTI|DUPLEX|MOBILE|MANUF|COMMON|\bMH\b", cls):
            continue
        pin = str(r.get("PIN") or "").strip()
        size, value = dollars(r.get("HEATED_AREA")), dollars(r.get("TOTAL_PROP_VALUE"))
        m = re.match(r"(\d+)\s+(.+)$", " ".join(str(r.get("LOCATION_ADDR") or "").upper().split()))
        place = places.get(pin) or places.get(re.sub(r"\D", "", pin))
        if not place or place[1] < 1800:
            noyear += 1
            continue
        if not m or not int(m.group(1)) or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        sd, when = r.get("PKG_SALE_DATE"), None
        if isinstance(sd, (int, float)) and sd > 0:
            when = datetime.fromtimestamp(int(sd) / 1000, timezone.utc).strftime("%Y-%m-%d")
        elif sd and re.match(r"\d{4}[-/]\d\d[-/]\d\d", str(sd)):
            when = str(sd)[:10].replace("/", "-")
        price = dollars(r.get("PKG_SALE_PRICE"))
        sold = price >= 10000 and when and value / 2 <= price <= value * 2
        rows.append({"COUNTY_PIN": pin, "ANUMBER": str(int(m.group(1))), "ST_NAME": m.group(2),
                     "CTU_NAME": " ".join(str(r.get("PHYADDR_CITY") or "").split()).title(),
                     "ZIP": str(r.get("PHYADDR_ZIP") or "").strip()[:5], "CO_NAME": "Henderson", "EMV_TOTAL": value,
                     "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": place[1], "USECLASS1": "Residential",
                     "DWELL_TYPE": "condo" if re.search(r"CONDO|TOWN", cls) else "single family",
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    print(f"  Henderson: land classes {classes.most_common(15)}; {noyear} without a state year built; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Henderson")))


STANDALONE["Henderson NC"] = fetch_henderson_nc


PITT_PARCELS = "https://gis.pittcountync.gov/gis/rest/services/PittOpenData/CadastralPitt/MapServer/0"


def fetch_pitt_nc(out: Path) -> int:
    """Pitt County's open-data parcel layer (gis.pittcountync.gov CadastralPitt): current tax value, heated square
    feet, year built, use code, last sale month and price, site address, town. No site ZIP, so homes are placed in
    Census ZIP areas. Owner fields are never requested. No sale-qualification code: a sale counts only between half
    and twice the current value."""
    from collections import Counter
    want = ["NCPIN", "PhysicalAddress", "Municipality", "UseCode", "YearBuilt", "HeatedSqFt", "SalesMonthYear",
            "SalesPrice", "CurTaxValue", "NumBldgs"]
    rows, uses = [], Counter()
    for r in table_rows(PITT_PARCELS, want, where="HeatedSqFt > 0", oid="OBJECTID", geom=True):
        use = str(r.get("UseCode") or "").upper()
        uses[use] += 1
        m_use = re.search(r"\((\d+)-", use)
        code = m_use.group(1) if m_use else ""
        if not ((use.startswith("01-SFR") and code in ("01", "05", "07", "50", "51", "95")) or code == "04"):
            continue  # houses, patio homes, rural homesteads, modular, townhouses; 04 = condo/townhouse
        if int(r.get("NumBldgs") or 0) != 1:
            continue
        size, value = dollars(r.get("HeatedSqFt")), dollars(r.get("CurTaxValue"))
        m = re.match(r"(\d+)\s+(.+)$", " ".join(str(r.get("PhysicalAddress") or "").upper().split()))
        if not m or not int(m.group(1)) or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        sm = re.fullmatch(r"(\d\d)/(\d{4})", str(r.get("SalesMonthYear") or "").strip())
        when = f"{sm.group(2)}-{sm.group(1)}-15" if sm else None
        price = dollars(r.get("SalesPrice"))
        sold = price >= 10000 and when and value / 2 <= price <= value * 2
        rows.append({"COUNTY_PIN": str(r.get("NCPIN") or "").strip(), "ANUMBER": str(int(m.group(1))), "ST_NAME": m.group(2),
                     "CTU_NAME": " ".join(str(r.get("Municipality") or "").split()).title(), "ZIP": "", "CO_NAME": "Pitt",
                     "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": r.get("YearBuilt"),
                     "USECLASS1": "Residential", "DWELL_TYPE": "condo" if code in ("04", "51") else "single family",
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    zips = zips_at([(r["LON"], r["LAT"]) for r in rows])
    for r, z in zip(rows, zips):
        r["ZIP"] = z
    print(f"  Pitt: uses {uses.most_common(12)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Pitt")))


STANDALONE["Pitt NC"] = fetch_pitt_nc


CARTERET_PARCELS = "https://arcgisweb.carteretcountync.gov/arcgis/rest/services/Layers/Parceldata/FeatureServer/0"
CARTERET_HOME_USES = ("RESIDENTIAL PRIMARY", "WATER PROXIMITY PRIMARY", "CANALFRONT", "SOUNDFRONT", "WATERFRONT PRIMARY",
                      "RESIDENTIAL TOWNHOUSE", "OCEANFRONT", "GOLF COURSE LOT", "WATERFRONT HOMESITE",
                      "RESIDENTIAL AGRICULTURE FRONTAGE")


def fetch_carteret_nc(out: Path) -> int:
    """Carteret County's public tax parcel layer (arcgisweb.carteretcountync.gov Layers/Parceldata): market value,
    heated square feet, year built, use, building count, last sale with a qualified flag, site address and city.
    No site ZIP, so homes are placed in Census ZIP areas. Owner and mailing fields are never requested."""
    from collections import Counter
    from datetime import datetime, timezone
    want = ["PIN15", "SITE_HOUSE", "SITE_DIR", "SITE_ST", "SITE_STTYP", "SITE_CITY", "BuildingCount", "Y_BLT_HOUSE",
            "HtdSqFt", "Total_EMV", "SALE_PRICE", "SaleDate", "IsQualified", "Use_desc"]
    rows, uses = [], Counter()
    for r in table_rows(CARTERET_PARCELS, want, where="HtdSqFt > 0", oid="OBJECTID", geom=True):
        use = " ".join(str(r.get("Use_desc") or "").upper().split())
        uses[use] += 1
        if use not in CARTERET_HOME_USES or int(r.get("BuildingCount") or 0) != 1:
            continue
        num = re.sub(r"\D", "", str(r.get("SITE_HOUSE") or ""))
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("SITE_DIR", "SITE_ST", "SITE_STTYP")).upper().split())
        size, value = dollars(r.get("HtdSqFt")), dollars(r.get("Total_EMV"))
        if not num or not int(num) or not street or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        when = None
        if isinstance(r.get("SaleDate"), (int, float)) and r["SaleDate"] > 0:
            when = datetime.fromtimestamp(int(r["SaleDate"]) / 1000, timezone.utc).strftime("%Y-%m-%d")
        price = dollars(r.get("SALE_PRICE"))
        sold = price >= 10000 and when and int(r.get("IsQualified") or 0) == 1
        rows.append({"COUNTY_PIN": str(r.get("PIN15") or "").strip(), "ANUMBER": str(int(num)), "ST_NAME": street,
                     "CTU_NAME": " ".join(str(r.get("SITE_CITY") or "").split()).title(), "ZIP": "", "CO_NAME": "Carteret",
                     "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": r.get("Y_BLT_HOUSE"),
                     "USECLASS1": "Residential", "DWELL_TYPE": "condo" if "TOWNHOUSE" in use else "single family",
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    zips = zips_at([(r["LON"], r["LAT"]) for r in rows])
    for r, z in zip(rows, zips):
        r["ZIP"] = z
    print(f"  Carteret: uses {uses.most_common(12)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Carteret")))


STANDALONE["Carteret NC"] = fetch_carteret_nc


MOORE_PARCELS = "https://services2.arcgis.com/qTcTE4YvZO9zWz6t/arcgis/rest/services/MoorePublic_AGO/FeatureServer/2"
MOORE_TOWNS = {"PH": "Pinehurst", "SP": "Southern Pines", "AB": "Aberdeen", "WP": "Whispering Pines", "CG": "Carthage",
               "FF": "Foxfire", "PB": "Pinebluff", "VA": "Vass", "RB": "Robbins", "TT": "Taylortown", "CA": "Cameron"}


def fetch_moore_nc(out: Path) -> int:
    """Moore County's public parcel layer (MoorePublic_AGO Parcels): total value, living area, year built, class,
    town code, most recent sale with its validity (VS = valid), site address. No site ZIP, so homes are placed in
    Census ZIP areas. Owner and mailing fields are never requested."""
    from collections import Counter
    from datetime import datetime, timezone
    want = ["PIN", "PROPNUM", "PROPDIR", "PROPST", "CITY_CODE", "CLASS", "TOTAL_VAL", "TOTLVGAREA", "YEARBUILT",
            "RECENT_SALEDT", "RECENT_SALE_PRICE", "RECENT_VALIDITY"]
    seen, recs = Counter(), []
    for r in table_rows(MOORE_PARCELS, want, where="TOTLVGAREA > 0", oid="OBJECTID", geom=True):
        seen[str(r.get("PIN") or "").strip()] += 1
        recs.append(r)
    rows = []
    for r in recs:
        pin, cls = str(r.get("PIN") or "").strip(), str(r.get("CLASS") or "").strip().upper()
        if cls not in ("RI", "TH", "FI") or seen[pin] != 1:
            continue
        num = re.sub(r"\D", "", str(r.get("PROPNUM") or ""))
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("PROPDIR", "PROPST")).upper().split())
        size, value = dollars(r.get("TOTLVGAREA")), dollars(r.get("TOTAL_VAL"))
        if not num or not int(num) or not street or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        when = None
        if isinstance(r.get("RECENT_SALEDT"), (int, float)) and r["RECENT_SALEDT"] > 0:
            when = datetime.fromtimestamp(int(r["RECENT_SALEDT"]) / 1000, timezone.utc).strftime("%Y-%m-%d")
        price = dollars(r.get("RECENT_SALE_PRICE"))
        sold = price >= 10000 and when and str(r.get("RECENT_VALIDITY") or "").strip().upper() == "VS"
        rows.append({"COUNTY_PIN": pin, "ANUMBER": str(int(num)), "ST_NAME": street,
                     "CTU_NAME": MOORE_TOWNS.get(str(r.get("CITY_CODE") or "").strip().upper(), ""), "ZIP": "",
                     "CO_NAME": "Moore", "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size,
                     "YEAR_BUILT": dollars(r.get("YEARBUILT")) or None, "USECLASS1": "Residential",
                     "DWELL_TYPE": "condo" if cls == "TH" else "single family",
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    zips = zips_at([(r["LON"], r["LAT"]) for r in rows])
    for r, z in zip(rows, zips):
        r["ZIP"] = z
    print(f"  Moore: {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Moore")))


STANDALONE["Moore NC"] = fetch_moore_nc


# ---- Harnett County NC: the county's tax parcel layer (Tax/Parcels/MapServer/0): total market and land value, heated
# area, year built, parcel type, building count, acres, site address, city, ZIP, lon/lat and the last sale with its
# qualified code (Q counts). Owner and mailing fields are never requested.
HARNETT_NC = "https://gis.harnett.org/arcgis/rest/services/Tax/Parcels/MapServer/0"


def fetch_harnett_nc(out: Path) -> int:
    from collections import Counter
    kinds, rows, seen = Counter(), [], set()
    for r in table_rows(HARNETT_NC, ["PIN", "ParcelType", "HouseNumber", "StreetDirection", "StreetName", "StreetType",
                                     "StreetSuffix", "UnitNumber", "ParCity", "ParZipCode", "TotalMarketValue",
                                     "ParcelLandValue", "TotalAcutalAreaHeated", "ActualYearBuilt", "CalculatedLandArea",
                                     "SalePrice", "DeedDate", "QualifiedCode", "BuildingCount", "MobileHomeIndicator",
                                     "Longitude", "Latitude"], where="TotalAcutalAreaHeated > 300"):
        t = str(r.get("ParcelType") or "").strip().upper()
        kinds[t] += 1
        kind = "single family" if t == "SINGLE FAMILY" else "condo" if "TOWN" in t or "CONDO" in t else None
        pin, num = str(r.get("PIN") or "").strip(), str(r.get("HouseNumber") or "").strip()
        if not kind or not pin or pin in seen or not num.isdigit() or (r.get("BuildingCount") or 1) > 1 or \
                r.get("MobileHomeIndicator") or not r.get("Longitude") or not r.get("Latitude"):
            continue
        seen.add(pin)
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("StreetDirection", "StreetName", "StreetType",
                                                                  "StreetSuffix")).upper().split())
        value, land = dollars(r.get("TotalMarketValue")), dollars(r.get("ParcelLandValue"))
        d, p = any_date(r.get("DeedDate")), dollars(r.get("SalePrice"))
        ok = str(r.get("QualifiedCode") or "").strip().upper() == "Q"
        row = co_row("Harnett", pin, num, street, str(r.get("UnitNumber") or "").strip(),
                     " ".join(str(r.get("ParCity") or "").split()).title(), str(r.get("ParZipCode") or ""), kind, value,
                     dollars(r.get("TotalAcutalAreaHeated")), dollars(r.get("ActualYearBuilt")),
                     (d, p) if ok and d and p >= 10000 else None,
                     (round(float(r["Longitude"]), 6), round(float(r["Latitude"]), 6)), 2026,
                     land if 0 < land < value else 0, float(r.get("CalculatedLandArea") or 0) if kind == "single family" else 0)
        if value > 0:
            rows.append(row)
    print("  Harnett parcel types:", kinds.most_common(12))
    print(f"  Harnett NC: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Harnett")))


STANDALONE["Harnett NC"] = fetch_harnett_nc


# ---- Catawba County NC: the county's SearchLayers_Joined service: residential buildings (table 9: living area, year
# built, remodel year, grade, CDU condition, card), values and last sale (table 8: total, land, sale amount and date),
# site addresses (table 5: number, street, unit, city, ZIP, acres), parcel outlines (layer 1, by PIN) for map points.
# The tables have no object id, so they are paged by offset in pinc order. Owner, mailing and legal columns are never
# requested. No sale qualification code (0.5-2x rule). Parcels with more than one building card are left out.
CATAWBA_NC = "https://arcgis2.catawbacountync.gov/arcgis/rest/services/Search/SearchLayers_Joined/MapServer"


def fetch_catawba_nc(out: Path) -> int:
    from collections import Counter
    pts = {}
    for r in table_rows(f"{CATAWBA_NC}/1", ["PIN"], geom=True):
        if r.get("PIN") and r.get("_pt"):
            pts[str(r["PIN"]).strip()] = r["_pt"]
    print(f"  Catawba parcel points: {len(pts)}")
    res, cards = {}, Counter()
    for r in offset_rows(f"{CATAWBA_NC}/9", ["pinc", "year_built", "year_remodeled", "tot_living_area", "card", "grade",
                                             "cdu"], "tot_living_area > 300", "pinc", page=2000):
        pinc = str(r.get("pinc") or "").strip()
        cards[pinc[:12]] += 1
        res[pinc] = r
    vals = {}
    for r in offset_rows(f"{CATAWBA_NC}/8", ["pinc", "class", "land_value", "total_value", "sale_amount", "sale_date"],
                         "total_value > 0", "pinc", page=2000):
        vals[str(r.get("pinc") or "").strip()] = r
    print("  Catawba classes:", Counter(str(v.get("class")) for k, v in vals.items() if k in res).most_common(12))
    rows, seen = [], set()
    for r in offset_rows(f"{CATAWBA_NC}/5", ["pinc", "bldg_no", "unit_no", "street_comp", "city", "zip", "calcac"],
                         "bldg_no IS NOT NULL", "pinc", page=2000):
        pinc = str(r.get("pinc") or "").strip()
        b, v = res.get(pinc), vals.get(pinc)
        num = str(r.get("bldg_no") or "").strip()
        pt = pts.get(pinc) or pts.get(pinc[:12])
        if not b or not v or pinc in seen or cards[pinc[:12]] != 1 or not num.isdigit() or not int(num) or not pt:
            continue
        seen.add(pinc)
        value, land = dollars(v.get("total_value")), dollars(v.get("land_value"))
        d, p = any_date(v.get("sale_date")), dollars(v.get("sale_amount"))
        unit = str(r.get("unit_no") or "").strip()
        kind = "condo" if unit else "single family"
        row = co_row("Catawba", pinc, str(int(num)), " ".join(str(r.get("street_comp") or "").upper().split()), unit,
                     " ".join(str(r.get("city") or "").split()).title(), str(r.get("zip") or ""), kind, value,
                     dollars(b.get("tot_living_area")), dollars(b.get("year_built")),
                     (d, p) if d and p >= 10000 else None, pt, 2026, land if 0 < land < value else 0,
                     float(r.get("calcac") or 0) if kind == "single family" else 0)
        row["COND_SCALE"], row["GRADE_SCALE"] = cond_num(b.get("cdu")), grade_num(b.get("grade"))
        row["EFF_YEAR"] = eff_year(b.get("year_built"), b.get("year_remodeled"))
        if value > 0:
            rows.append(row)
    print(f"  Catawba NC: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Catawba")))


STANDALONE["Catawba NC"] = fetch_catawba_nc


# ---- Wilson County NC: the county's tax parcel layer (Tax/Taxparcels/MapServer/0): current market and land value,
# finished area and year built of the first building, quality grade, deed acres, site address, town (blank outside
# town limits), last sale. No site ZIP (Census ZIP areas) and no sale qualification code (0.5-2x rule). Parcels with
# more than one building are left out. Owner and mailing fields are never requested.
WILSON_NC = "https://gis.wilson-co.com/arcgis/rest/services/Tax/Taxparcels/MapServer/0"
WILSON_NC_KINDS = {"RESIDENTIAL SINGLE FAMILY": "single family", "MODULAR HOME": "single family", "PATIO HOME": "condo"}


def fetch_wilson_nc(out: Path) -> int:
    rows, seen = [], set()
    for r in table_rows(WILSON_NC, ["PIN", "PhysLcStreetNumber", "PhysLcStrDirection", "PhysLcStreetName",
                                    "PhysLcStrType", "PhysLcUnitNumber", "CityCodeDesc", "TotalFMVCurrent", "LandFMVCur",
                                    "FinishedArea1Imp", "YearActuallyBuilt1Imp", "DeedAcres", "QualityGradeCode1Imp",
                                    "SalesAmount", "SaleDate", "Description1", "MultipleImprovements", "TaxYear"],
                        where="FinishedArea1Imp > 300 AND TotalFMVCurrent > 0", oid="OBJECTID_1", geom=True):
        kind = WILSON_NC_KINDS.get(str(r.get("Description1") or "").strip().upper())
        pin, num = str(r.get("PIN") or "").strip(), str(r.get("PhysLcStreetNumber") or "").strip()
        if not kind or not pin or pin in seen or not num.isdigit() or not int(num) or not r.get("_pt") or \
                str(r.get("MultipleImprovements") or "0").strip() not in ("0", ""):
            continue
        seen.add(pin)
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("PhysLcStrDirection", "PhysLcStreetName",
                                                                  "PhysLcStrType")).upper().split())
        value, land = dollars(r.get("TotalFMVCurrent")), dollars(r.get("LandFMVCur"))
        d, p = any_date(r.get("SaleDate")), dollars(r.get("SalesAmount"))
        row = co_row("Wilson", pin, str(int(num)), street, str(r.get("PhysLcUnitNumber") or "").strip(),
                     " ".join(str(r.get("CityCodeDesc") or "").split()).title(), "", kind, value,
                     dollars(r.get("FinishedArea1Imp")), dollars(r.get("YearActuallyBuilt1Imp")),
                     (d, p) if d and "2000" <= d <= "2027" and p >= 10000 else None, r["_pt"], 2026,
                     land if 0 < land < value else 0, float(r.get("DeedAcres") or 0) if kind == "single family" else 0)
        row["GRADE_SCALE"] = grade_num(r.get("QualityGradeCode1Imp"))
        rows.append(row)
    for r, z in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
        r["ZIP"] = z
    print(f"  Wilson NC: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Wilson")))


STANDALONE["Wilson NC"] = fetch_wilson_nc


# ---- Duplin County NC: the county's tax parcel layer (TaxMapping/Parcels/MapServer/0, every value stored as text):
# total market and land value, heated area (one card), year built, acres, valuation model (C* = commercial, left
# out), site street address, last sale (no qualification code: 0.5-2x rule). No site city or ZIP: homes are placed in
# Census places and ZIP areas. Owner and mailing fields are never requested.
DUPLIN_NC = "https://gis.duplinnc.gov/server/rest/services/TaxMapping/Parcels/MapServer/0"


def fetch_duplin_nc(out: Path) -> int:
    from collections import Counter
    models, rows, seen = Counter(), [], set()
    for r in table_rows(DUPLIN_NC, ["PIN", "FormattedPropertyAddress", "TotalMarketValue", "ParcelLandValue",
                                    "HeatedAreaCard", "ActualYearBuilt", "TOTAL_ACRES", "SalePrice", "DeedDate",
                                    "ValuationModel"], where="HeatedAreaCard IS NOT NULL", geom=True):
        model = str(r.get("ValuationModel") or "").strip().upper()
        models[model] += 1
        pin = str(r.get("PIN") or "").strip()
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("FormattedPropertyAddress") or "").upper().split()))
        if model not in ("1", "2", "3") or not pin or pin in seen or not m or not int(m.group(1)) or not r.get("_pt"):
            continue
        seen.add(pin)
        value, land = dollars(r.get("TotalMarketValue")), dollars(r.get("ParcelLandValue"))
        d, p = any_date(r.get("DeedDate")), dollars(r.get("SalePrice"))
        row = co_row("Duplin", pin, str(int(m.group(1))), m.group(2), "", "", "", "single family", value,
                     dollars(r.get("HeatedAreaCard")), dollars(r.get("ActualYearBuilt")),
                     (d, p) if d and p >= 10000 else None, r["_pt"], 2026, land if 0 < land < value else 0,
                     float(r.get("TOTAL_ACRES") or 0))
        if value > 0 and row["FIN_SQ_FT"] >= 300:
            rows.append(row)
    pts = [(r["LON"], r["LAT"]) for r in rows]
    for r, c, z in zip(rows, places_at(pts, "37"), zips_at(pts)):
        r["CTU_NAME"], r["ZIP"] = c, z
    print("  Duplin valuation models:", models.most_common(14))
    print(f"  Duplin NC: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Duplin")))


STANDALONE["Duplin NC"] = fetch_duplin_nc


# ---- Currituck County NC: the county's posted tax parcel files (currituckcountync.gov Tax Parcel Data Files, "Updated"
# set): parcel file (total and land value, acres, site address, city, ZIP, last sale with the county's qualified flag,
# Global PIN) and dwelling file (living area, year built, effective year, one row per card). Map points from the state's
# NC OneMap parcel layer by PIN. Owner, mailing and legal columns are never kept. Parcels with two cards are left out.
CURRITUCK_NC = "https://www.currituckcountync.gov/wp-content/uploads/aa502nccur-updated-{}.xlsx"


def fetch_currituck_nc(out: Path) -> int:
    from collections import Counter
    dwell, cards = {}, Counter()
    for r in xlsx_rows(CURRITUCK_NC.format("dwelling"), ["Parcel ID", "Record Type", "Year Built", "Effective Year Built",
                                                         "Living Area - Sqft"]):
        if str(r.get("Record Type") or "").strip().upper() == "RES_BLDG":
            pid = str(r.get("Parcel ID") or "").strip()
            cards[pid] += 1
            dwell[pid] = r
    pts = nc1map_points("Currituck")
    rows = []
    for r in xlsx_rows(CURRITUCK_NC.format("parcel"), ["C_PARID", "TOTAL_LAND", "TOTAL_VALU", "ACREAGE", "STREET_NUM",
                                                       "STREET_PRE", "STREET_NAM", "STREET_TYP", "STREET_SUFFIX",
                                                       "SECONDARY_", "CITY", "ZIP_CODE", "SALE_DATE", "SALE_PRICE",
                                                       "QUALIFIED_", "GLOBAL_PIN"]):
        pid, gpin = str(r.get("C_PARID") or "").strip(), str(r.get("GLOBAL_PIN") or "").strip()
        b, num = dwell.get(pid), str(r.get("STREET_NUM") or "").strip()
        hit = pts.get(gpin) or pts.get(re.sub(r"\D", "", gpin)) or pts.get(pid)
        if not b or cards[pid] != 1 or not num.isdigit() or not int(num) or not hit:
            continue
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("STREET_PRE", "STREET_NAM", "STREET_TYP",
                                                                  "STREET_SUFFIX")).upper().split())
        value, land = dollars(r.get("TOTAL_VALU")), dollars(r.get("TOTAL_LAND"))
        d, p = any_date(r.get("SALE_DATE")), dollars(r.get("SALE_PRICE"))
        ok = str(r.get("QUALIFIED_") or "").strip().upper() == "Y"
        city = " ".join(str(r.get("CITY") or "").split()).title() or hit[2]
        row = co_row("Currituck", pid, str(int(num)), street, str(r.get("SECONDARY_") or "").strip(), city,
                     str(r.get("ZIP_CODE") or "").strip() or hit[3], "single family", value,
                     dollars(b.get("Living Area - Sqft")), dollars(b.get("Year Built")) or hit[1],
                     (d, p) if ok and d and p >= 10000 else None, hit[0], 2026, land if 0 < land < value else 0,
                     float(r.get("ACREAGE") or 0))
        row["EFF_YEAR"] = eff_year(b.get("Year Built"), b.get("Effective Year Built"))
        if value > 0 and row["FIN_SQ_FT"] >= 300:
            rows.append(row)
    print(f"  Currituck NC: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Currituck")))


STANDALONE["Currituck NC"] = fetch_currituck_nc


# Craven County, North Carolina (New Bern): the county GIS office's free daily files (gis.cravencountync.gov
# downloads-zip-files.aspx; the page asks visitors to accept a plain accuracy/liability disclaimer, no fee or login).
# parcels_with_bldgs_info.csv has one row per structure: total, land and building values, acres, site address,
# structure type (BDSTYP RES = house), year built, quality, and areas (BTOAR, the structure's total area; BBSAR is
# its first floor only). Sales_For_Current_Calendar_Year.csv gives this year's deed-stamp sales (straight transfers
# only). Owner, mailing, buyer and seller columns are never read. Points, city and ZIP from NC OneMap (parno = PID).
CRAVEN_NC = "https://gis.cravencountync.gov/Downloads/CSV_files/{}.csv"


def fetch_craven_nc(out: Path) -> int:
    from collections import Counter
    pts = nc1map_points("Craven")
    flat = {re.sub(r"\s+", "", k): v for k, v in pts.items()}
    sales = {}
    try:
        for r in url_csv(CRAVEN_NC.format("Sales_For_Current_Calendar_Year"), ["Parcel_Id", "Sale_Date", "Sale_Price",
                                                                               "Sale_Type"]):
            if len(sales) < 1 and not getattr(fetch_craven_nc, "shown", 0):
                fetch_craven_nc.shown = 1
                print("  Craven sale sample:", {k: r.get(k) for k in ("Parcel_Id", "Sale_Date", "Sale_Price", "Sale_Type")})
            d, p = any_date(r.get("Sale_Date")), dollars(r.get("Sale_Price"))
            if d and p >= 10000 and "STRAIGHT" in str(r.get("Sale_Type") or "").upper():
                sales[re.sub(r"\s+", "", r["Parcel_Id"])] = (d, p)
    except Exception as e:  # sales are a bonus; homes still build without them
        print("  Craven sales failed:", repr(e)[:200])
    parcels, homes, types = {}, Counter(), Counter()
    for r in url_csv(CRAVEN_NC.format("parcels_with_bldgs_info"),
                     ["PID", "PASTNU", "PASTDR", "PASTNA", "PASTAB", "PACREA", "PACUSE", "PAEXMP", "totlnd", "totval",
                      "BTYPE", "BDSTYP", "BYRBL", "BTOAR", "BBSAR", "BDQLCD", "BPCON"]):
        pid = re.sub(r"\s+", "", r["PID"])
        if r["BTYPE"].strip().upper() == "U":
            types[r["BDSTYP"].strip().upper()] += 1
        if r["BTYPE"].strip().upper() == "U" and re.match(r"(RES|MF|MH|DUP|CON|TH|APT)", r["BDSTYP"].strip().upper()):  # dwellings only
            homes[pid] += 1
            if r["BDSTYP"].strip().upper() == "RES":
                parcels[pid] = r
    print("  Craven structure types:", types.most_common(20))
    rows = []
    for pid, r in parcels.items():
        hit = pts.get(r["PID"].strip()) or flat.get(pid) or pts.get(re.sub(r"\D", "", pid))
        num = r["PASTNU"].strip()
        if homes[pid] != 1 or not num.isdigit() or not int(num) or not hit or r["PAEXMP"].strip():
            continue
        street = " ".join(" ".join(r[k] for k in ("PASTDR", "PASTNA", "PASTAB")).upper().split())
        value, land = dollars(r["totval"]), dollars(r["totlnd"])
        row = co_row("Craven", pid, str(int(num)), street, "", hit[2] or "Craven County", hit[3], "single family", value,
                     dollars(r["BTOAR"]), dollars(r["BYRBL"]) or hit[1], sales.get(pid), hit[0], 2026,
                     land if 0 < land < value else 0, float(r["PACREA"] or 0))
        row["GRADE_SCALE"] = grade_num(r["BDQLCD"])
        if value > 0 and row["FIN_SQ_FT"] >= 300:
            rows.append(row)
    print(f"  Craven NC: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale ({len(sales)} sales read)")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Craven")))


STANDALONE["Craven NC"] = fetch_craven_nc


ALAMANCE_PARCELS = "https://apps.alamance-nc.com/arcgis/rest/services/Tax/AlamanceParcels/FeatureServer/0"
ALAMANCE_HOME_STYLES = ("RANCH", "COLONIAL", "CONTEMPORARY", "CONVENTIONAL", "CAPE", "TOWNHOUSE", "TOWNHOME", "RESIDENTAL",
                        "RESIDENTIAL", "MODULAR", "CONDO", "SPLIT", "BUNGALOW", "COTTAGE", "VICTORIAN", "TUDOR", "LOG",
                        "FARMHOUSE", "A-FRAME", "A FRAME", "BI-LEVEL", "TRI-LEVEL", "SALTBOX", "TRADITIONAL", "CRAFTSMAN",
                        "GEORGIAN", "DUTCH", "GAMBREL", "CHALET", "PATIO", "STORY", "MEDITERRANEAN", "FRENCH")


def fetch_alamance_nc(out: Path) -> int:
    """Alamance County's public tax parcel layer (apps.alamance-nc.com Tax/AlamanceParcels): total market value,
    finished area and year built of the main dwelling, style, last sale with its qualify code (blank = qualified),
    site address and city/tax district. No site ZIP, so homes are placed in Census ZIP areas. Owner, grantor and
    mailing fields are never requested."""
    from collections import Counter
    want = ["PIN", "AKPST_", "AKPDIR", "AKPSTN", "AKPSTP", "AKPDSX", "XXCYDS", "JMTCTM", "AHFNAR", "AHFNA2", "AHACYR",
            "AHDESC", "AMSLAM", "AMDTSL", "AMQFCD"]
    seen, recs = Counter(), []
    for r in table_rows(ALAMANCE_PARCELS, want, where="AHFNAR > 0", oid="OBJECTID_1", geom=True):
        seen[str(r.get("PIN") or "").strip()] += 1
        recs.append(r)
    rows, skipped = [], Counter()
    for r in recs:
        pin, style = str(r.get("PIN") or "").strip(), " ".join(str(r.get("AHDESC") or "").upper().split())
        if not any(k in style for k in ALAMANCE_HOME_STYLES) or "MH" in style.split():
            skipped[style] += 1
            continue
        if seen[pin] != 1 or dollars(r.get("AHFNA2")) > 0:
            continue
        num = dollars(r.get("AKPST_"))
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("AKPDIR", "AKPSTN", "AKPSTP", "AKPDSX")).upper().split())
        size, value = dollars(r.get("AHFNAR")), dollars(r.get("JMTCTM"))
        if not num or not street or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        town = " ".join(str(r.get("XXCYDS") or "").upper().split()).replace(" CITY", "")
        if "ALAMANCE" in town and town != "VILLAGE OF ALAMANCE" or "MULTIPLE" in town:
            town = ""
        d = str(int(r.get("AMDTSL") or 0))
        when = f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else None
        price = dollars(r.get("AMSLAM"))
        sold = price >= 10000 and when and not str(r.get("AMQFCD") or "").strip()
        rows.append({"COUNTY_PIN": pin, "ANUMBER": str(num), "ST_NAME": street,
                     "CTU_NAME": town.replace("VILLAGE OF ", "").title(), "ZIP": "", "CO_NAME": "Alamance",
                     "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": dollars(r.get("AHACYR")) or None,
                     "USECLASS1": "Residential",
                     "DWELL_TYPE": "condo" if ("TOWN" in style or "CONDO" in style) else "single family",
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    zips = zips_at([(r["LON"], r["LAT"]) for r in rows])
    for r, z in zip(rows, zips):
        r["ZIP"] = z
    print(f"  Alamance: skipped styles {skipped.most_common(40)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Alamance")))


STANDALONE["Alamance NC"] = fetch_alamance_nc


HAYWOOD_PARCELS = "https://maps.haywoodcountync.gov/arcgis/rest/services/Land_Records/Open_Data/MapServer/3"
HAYWOOD_HOME_USES = {"DWELLING": "single family", "MODULAR": "single family", "CONDO/TWNHSE/TIMESHR": "condo"}
HAYWOOD_PLACES = ("MAGGIE VALLEY", "LAKE JUNALUSKA", "WAYNESVILLE", "CANTON", "CLYDE", "CANDLER", "CRUSO", "HAZELWOOD",
                  "SYLVA", "LEICESTER", "BALSAM", "DELLWOOD")


def fetch_haywood_nc(out: Path) -> int:
    """Haywood County's public open-data parcel layer (maps.haywoodcountync.gov Land_Records/Open_Data): market
    value, heated area, year built, building use, last sale with its valid-sale code (Y), site address with town and
    ZIP. Owner, mailing and legal fields are never requested."""
    from collections import Counter
    from datetime import datetime, timezone
    want = ["ALPHA", "Prop_Addr", "Sale_Date", "Sale_Price", "Mkt_Value", "Heated_Area", "Yr_Built", "Township",
            "Bldg_Use_Desc", "VALID_SALE_CODE", "Taxbill1_Amt"]
    rows, uses = [], Counter()
    for r in table_rows(HAYWOOD_PARCELS, want, where="Heated_Area > 0", oid="OBJECTID", geom=True):
        use = " ".join(str(r.get("Bldg_Use_Desc") or "").upper().split())
        uses[use] += 1
        if use not in HAYWOOD_HOME_USES:
            continue
        addr = " ".join(str(r.get("Prop_Addr") or "").upper().split())
        m = re.match(r"^(\d+)\s+(.+?)(?:\s+NC)?(?:\s+(\d{5})(?:-\d{4})?)?$", addr)
        if not m:
            continue
        num, rest, zipc = m.group(1), m.group(2), m.group(3) or ""
        town = ""
        for place in HAYWOOD_PLACES:
            if rest.endswith(" " + place):
                town, rest = place, rest[: -len(place) - 1].strip()
                break
        if not town:
            twp = str(r.get("Township") or "")
            town = twp[8:].upper() if twp.startswith("Town of ") else ""
        town = "MAGGIE VALLEY" if town == "MAGGIE" else town
        size, value = dollars(r.get("Heated_Area")), dollars(r.get("Mkt_Value"))
        if not int(num) or not rest or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        when = None
        if isinstance(r.get("Sale_Date"), (int, float)) and r["Sale_Date"] > 0:
            when = datetime.fromtimestamp(int(r["Sale_Date"]) / 1000, timezone.utc).strftime("%Y-%m-%d")
        price = dollars(r.get("Sale_Price"))
        sold = price >= 10000 and when and str(r.get("VALID_SALE_CODE") or "").strip().upper() == "Y"
        rows.append({"COUNTY_PIN": str(r.get("ALPHA") or "").strip(), "ANUMBER": str(int(num)), "ST_NAME": rest,
                     "CTU_NAME": town.title(), "ZIP": zipc, "CO_NAME": "Haywood", "EMV_TOTAL": value,
                     "TOTAL_TAX": dollars(r.get("Taxbill1_Amt")), "FIN_SQ_FT": size,
                     "YEAR_BUILT": dollars(r.get("Yr_Built")) or None, "USECLASS1": "Residential",
                     "DWELL_TYPE": HAYWOOD_HOME_USES[use], "SALE_DATE": when if sold else None,
                     "SALE_VALUE": price if sold else None, "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    missing = [r for r in rows if not r["ZIP"]]
    for r, z in zip(missing, zips_at([(r["LON"], r["LAT"]) for r in missing])):
        r["ZIP"] = z
    print(f"  Haywood: uses {uses.most_common(10)}; {len(rows)} homes, {len(missing)} without a site ZIP")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Haywood")))


STANDALONE["Haywood NC"] = fetch_haywood_nc


# ---- Virginia ----
CHESTERFIELD_PARCELS = "https://services3.arcgis.com/TsynfzBSE6sXfoLq/arcgis/rest/services/Cadastral_ProdA/FeatureServer/3"
CHESTERFIELD_HOME_USES = {"SD": "single family", "TH": "condo", "TN": "condo", "CD": "condo", "CN": "condo"}


def fetch_chesterfield_va(out: Path) -> int:
    """Chesterfield County's public enriched parcel layer (Cadastral_ProdA ParcelsEnriched): assessment year, total
    assessment (Virginia assesses at full market value), finished area, year built, use code, last sale, site address
    and ZIP. No sale qualification code, so a sale counts only at 0.5-2x the current value. Owner fields are never
    requested."""
    from collections import Counter
    want = ["TaxID", "AssessmentYear", "TotalAssessment", "FinishedArea", "YearBuilt", "UseCode", "SaleDate",
            "SalePrice", "HouseNum", "StreetDir", "StreetName", "StreetType", "Zip"]
    seen, recs = Counter(), []
    for r in table_rows(CHESTERFIELD_PARCELS, want, where="FinishedArea > 0", oid="OBJECTID", geom=True):
        seen[str(r.get("TaxID") or "")] += 1
        recs.append(r)
    years = Counter(int(r.get("AssessmentYear") or 0) for r in recs)
    year = years.most_common(1)[0][0]
    rows = []
    for r in recs:
        use = str(r.get("UseCode") or "").strip().upper()
        pin = str(r.get("TaxID") or "")
        if use not in CHESTERFIELD_HOME_USES or seen[pin] != 1 or int(r.get("AssessmentYear") or 0) != year:
            continue
        num = dollars(r.get("HouseNum"))
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("StreetDir", "StreetName", "StreetType")).upper().split())
        size, value = dollars(r.get("FinishedArea")), dollars(r.get("TotalAssessment"))
        if not num or not street or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        when = str(r.get("SaleDate") or "")[:10] or None
        price = dollars(r.get("SalePrice"))
        sold = price >= 10000 and when and re.match(r"\d{4}-\d\d-\d\d$", when) and 0.5 * value <= price <= 2 * value
        rows.append({"COUNTY_PIN": pin, "ANUMBER": str(num), "ST_NAME": street, "CTU_NAME": "Chesterfield",
                     "ZIP": str(r.get("Zip") or "").strip()[:5], "CO_NAME": "Chesterfield", "EMV_TOTAL": value,
                     "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": dollars(r.get("YearBuilt")) or None,
                     "USECLASS1": "Residential", "DWELL_TYPE": CHESTERFIELD_HOME_USES[use],
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": year})
    print(f"  Chesterfield: years {years.most_common(3)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Chesterfield VA"] = fetch_chesterfield_va


FAIRFAX_TABLES = "https://services1.arcgis.com/ioennV6PpG5Xodq0/arcgis/rest/services/"
FAIRFAX_HOME_USES = {"SINGLE-FAMILY, DETACHED": "single family", "SINGLE-FAMILY, SEMIDETACHED,GARDEN COURT": "single family",
                     "TOWNHOUSE IN OWNERSHIP DEVELOPMENT": "condo", "TOWNHOUSE IN CONDOMINIUM DEVELOPMENT": "condo"}


def fetch_fairfax_va(out: Path) -> int:
    """Fairfax County Department of Tax Administration's open data tables, joined by parcel id: land use (Parcels
    Data), assessed total (Assessed Values), living area and year built (Dwelling Data), site address, city and ZIP
    (Legal Data), verified sales (Sales Data), and the county's address points for the map position. Condominium
    flats have no dwelling record there and are left out. Owner fields are never requested."""
    from collections import Counter
    from datetime import datetime, timezone
    key = lambda v: " ".join(str(v or "").split())
    t = lambda name: FAIRFAX_TABLES + name + "/FeatureServer/0"
    use = {}
    for r in table_rows(t("Tax_Administration_Real_Estate_Parcels_Data"), ["PARID", "LUC_DESC"]):
        u = " ".join(str(r.get("LUC_DESC") or "").upper().split())
        if u in FAIRFAX_HOME_USES:
            use[key(r["PARID"])] = FAIRFAX_HOME_USES[u]
    print(f"  Fairfax: {len(use)} house and townhouse parcels")
    cards, dwell = Counter(), {}
    for r in table_rows(t("Tax_Administration_Real_Estate_Dwelling_Data"), ["PARID", "SFLA", "YRBLT"]):
        k = key(r["PARID"])
        if k in use:
            cards[k] += 1
            dwell[k] = (dollars(r.get("SFLA")), dollars(r.get("YRBLT")))
    value, vyear = {}, Counter()
    for r in table_rows(t("Tax_Administration_Real_Estate_Assessed_Values"), ["PARID", "TAXYR", "APRTOT"]):
        k = key(r["PARID"])
        if k in dwell:
            value[k] = (dollars(r.get("APRTOT")), int(r.get("TAXYR") or 0))
            vyear[int(r.get("TAXYR") or 0)] += 1
    year = vyear.most_common(1)[0][0]
    addr = {}
    for r in table_rows(t("Tax_Administration_Real_Estate_Legal_Data"),
                        ["PARID", "ADRNO", "ADRADD", "ADRDIR", "ADRSTR", "ADRSUF", "ADRSUF2", "CITYNAME", "ZIP1"]):
        k = key(r["PARID"])
        if k in dwell:
            street = " ".join(" ".join(str(r.get(f) or "") for f in ("ADRDIR", "ADRSTR", "ADRSUF", "ADRSUF2")).upper().split())
            addr[k] = (dollars(r.get("ADRNO")), street, " ".join(str(r.get("CITYNAME") or "").split()).title(),
                       str(r.get("ZIP1") or "").strip()[:5])
    sales = {}
    for r in table_rows(t("Tax_Administration_Real_Estate_Sales_Data"), ["PARID", "SALEDT", "PRICE", "SALEVAL_DESC"],
                        where="SALEDT >= DATE '2023-01-01' AND SALEVAL_DESC = 'Valid and verified sale'"):
        k = key(r["PARID"])
        if k in dwell and isinstance(r.get("SALEDT"), (int, float)):
            when = datetime.fromtimestamp(int(r["SALEDT"]) / 1000, timezone.utc).strftime("%Y-%m-%d")
            if when > sales.get(k, ("",))[0]:
                sales[k] = (when, dollars(r.get("PRICE")))
    pts, npts = {}, Counter()
    for r in table_rows(t("Address_Points"), ["PARCEL_PIN", "ADDRESS_STATUS"], where="ADDRESS_STATUS = 'Current'",
                        geom=True):
        k = key(r.get("PARCEL_PIN"))
        if k in dwell and r.get("_pt"):
            npts[k] += 1
            pts.setdefault(k, r["_pt"])
    rows = []
    for k, (size, built) in dwell.items():
        if cards[k] != 1 or k not in value or k not in addr or k not in pts or value[k][1] != year:
            continue
        num, street, city, zipc = addr[k]
        v = value[k][0]
        if not num or not street or size < 300 or v <= 0:
            continue
        when, price = sales.get(k, (None, 0))
        sold = price >= 10000 and when
        rows.append({"COUNTY_PIN": k, "ANUMBER": str(num), "ST_NAME": street, "CTU_NAME": city, "ZIP": zipc,
                     "CO_NAME": "Fairfax", "EMV_TOTAL": v, "TOTAL_TAX": 0, "FIN_SQ_FT": size,
                     "YEAR_BUILT": built or None, "USECLASS1": "Residential", "DWELL_TYPE": use[k],
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": pts[k][0], "LAT": pts[k][1], "VALUE_YEAR": year})
    print(f"  Fairfax: dwellings {len(dwell)}, values {len(value)} (years {vyear.most_common(3)}), addresses {len(addr)}, "
          f"sales {len(sales)}, points {len(pts)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Fairfax")))


STANDALONE["Fairfax VA"] = fetch_fairfax_va


ALBEMARLE = "https://services2.arcgis.com/khVz7mitcPJHUnlM/arcgis/rest/services/"


def fetch_albemarle_va(out: Path) -> int:
    """Albemarle County's public open data: card-level building data (parcel_info: finished area, year built, use)
    joined by parcel id to the parcel layer (redacted_parcels: total assessed value, last sale, site address, post
    office city, ZIP). No sale qualification code, so a sale counts only at 0.5-2x the current value. Owner fields are
    never requested."""
    from collections import Counter
    from datetime import datetime, timezone
    oid = lambda url: get_json(url, {"f": "json"}).get("objectIdField") or "OBJECTID"
    cards_url, parcels_url = ALBEMARLE + "parcel_info/FeatureServer/0", ALBEMARLE + "redacted_parcels/FeatureServer/0"
    cards, card, uses = Counter(), {}, Counter()
    for r in table_rows(cards_url, ["TMP", "CardType", "YearBuilt", "UseCode", "FinSqFt"], oid=oid(cards_url)):
        k = str(r.get("TMP") or "").strip()
        cards[k] += 1
        use = " ".join(str(r.get("UseCode") or "").upper().split())
        uses[use] += 1
        card[k] = (use, dollars(r.get("FinSqFt")), dollars(r.get("YearBuilt")))
    print(f"  Albemarle: card uses {uses.most_common(20)}")
    rows = []
    want = ["parcelid", "houseno", "street", "city", "zip", "lastsaledate", "lastsaleprice", "totalvalue", "status"]
    for r in table_rows(parcels_url, want, oid=oid(parcels_url), geom=True):
        k = str(r.get("parcelid") or "").strip()
        if cards[k] != 1 or not r.get("_pt"):
            continue
        use, size, built = card[k]
        if "SINGLE FAMILY" in use:
            kind = "single family"
        elif "TOWN" in use or "CONDO" in use or "ROW" in use:
            kind = "condo"
        else:
            continue
        num, street = dollars(r.get("houseno")), " ".join(str(r.get("street") or "").upper().split())
        value = dollars(r.get("totalvalue"))
        if not num or not street or size < 300 or value <= 0:
            continue
        when = None
        if isinstance(r.get("lastsaledate"), (int, float)) and r["lastsaledate"] > 0:
            when = datetime.fromtimestamp(int(r["lastsaledate"]) / 1000, timezone.utc).strftime("%Y-%m-%d")
        price = dollars(r.get("lastsaleprice"))
        sold = price >= 10000 and when and 0.5 * value <= price <= 2 * value
        rows.append({"COUNTY_PIN": k, "ANUMBER": str(num), "ST_NAME": street,
                     "CTU_NAME": " ".join(str(r.get("city") or "").split()).title(),
                     "ZIP": str(r.get("zip") or "").strip()[:5], "CO_NAME": "Albemarle", "EMV_TOTAL": value,
                     "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": built or None, "USECLASS1": "Residential",
                     "DWELL_TYPE": kind, "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    print(f"  Albemarle: {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Albemarle")))


STANDALONE["Albemarle VA"] = fetch_albemarle_va


MONTGOMERY_VA = "https://services5.arcgis.com/IZ8QFYP84iubFqmi/arcgis/rest/services/Parcels_Open_Data/FeatureServer/0"


def fetch_montgomery_va(out: Path) -> int:
    """Montgomery County (Blacksburg, Christiansburg) public tax parcel open data: total value, living area, year
    built, last sale, site address, town, class. No sale qualification code (0.5-2x rule) and no site ZIP (Census ZIP
    areas). Owner fields are never requested."""
    from datetime import datetime, timezone
    want = ["PARCEL_ID", "SITE_ADD1", "TOTAL_VALU", "SALE_DATE", "SALE_PRICE", "YEARBLT", "SFLA", "COMMYRBLT",
            "JURISDICTI", "EX_CLASSD"]
    seen, recs = {}, []
    for r in table_rows(MONTGOMERY_VA, want, where="SFLA > 0", geom=True):
        k = str(r.get("PARCEL_ID") or "").strip()
        seen[k] = seen.get(k, 0) + 1
        recs.append(r)
    rows = []
    for r in recs:
        k = str(r.get("PARCEL_ID") or "").strip()
        if seen[k] != 1 or not str(r.get("EX_CLASSD") or "").startswith("Single Family") or dollars(r.get("COMMYRBLT")):
            continue
        m = re.match(r"^(\d+)\s+(.+)$", " ".join(str(r.get("SITE_ADD1") or "").upper().split()))
        size, value = dollars(r.get("SFLA")), dollars(r.get("TOTAL_VALU"))
        if not m or not int(m.group(1)) or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        d, when = r.get("SALE_DATE"), None
        if isinstance(d, (int, float)) and d > 0:
            when = datetime.fromtimestamp(int(d) / 1000, timezone.utc).strftime("%Y-%m-%d")
        elif isinstance(d, str) and re.match(r"\d{4}-\d\d-\d\d", d):
            when = d[:10]
        elif isinstance(d, str) and re.match(r"\d{1,2}/\d{1,2}/\d{4}", d):
            mo, da, yr = d.split()[0].split("/")
            when = f"{yr}-{int(mo):02d}-{int(da):02d}"
        elif isinstance(d, str) and re.match(r"\d{1,2}-[A-Za-z]{3}-\d{2}$", d.strip()):
            when = datetime.strptime(d.strip().title(), "%d-%b-%y").strftime("%Y-%m-%d")
        price = dollars(r.get("SALE_PRICE"))
        sold = price >= 10000 and when and 0.5 * value <= price <= 2 * value
        town = str(r.get("JURISDICTI") or "").strip().title()
        rows.append({"COUNTY_PIN": k, "ANUMBER": str(int(m.group(1))), "ST_NAME": m.group(2),
                     "CTU_NAME": "Montgomery County" if town in ("", "Montgomery") else town, "ZIP": "",
                     "CO_NAME": "Montgomery", "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size,
                     "YEAR_BUILT": dollars(r.get("YEARBLT")) or None, "USECLASS1": "Residential",
                     "DWELL_TYPE": "single family", "SALE_DATE": when if sold else None,
                     "SALE_VALUE": price if sold else None, "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    for r, z in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
        r["ZIP"] = z
    print(f"  Montgomery VA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Montgomery VA"] = fetch_montgomery_va


JAMES_CITY = "https://property.jamescitycountyva.gov/arcgis/rest/services/JCC/GIS_Data/FeatureServer/17"


def fetch_james_city_va(out: Path) -> int:
    """James City County's public GIS and real estate layer (one record per parcel): current total assessment,
    finished size, year built, property class, last sale, site address, post office city and ZIP. No sale
    qualification code (0.5-2x rule). Owner and mailing fields are never requested."""
    from collections import Counter
    from datetime import datetime, timezone
    want = ["PIN", "ADDR", "Street_Name", "LocCity", "Zip_Code", "PCDesc", "YrBuilt", "FinSize", "Sale1D", "Sale1Amt",
            "CurTot"]
    seen, recs = Counter(), []
    for r in table_rows(JAMES_CITY, want, where="FinSize > 0", geom=True):
        seen[str(r.get("PIN") or "").strip()] += 1
        recs.append(r)
    rows = []
    for r in recs:
        pin = str(r.get("PIN") or "").strip()
        if seen[pin] != 1 or not str(r.get("PCDesc") or "").strip().startswith("Single Family"):
            continue
        num, street = dollars(r.get("ADDR")), " ".join(str(r.get("Street_Name") or "").upper().split())
        size, value = dollars(r.get("FinSize")), dollars(r.get("CurTot"))
        if not num or not street or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        when = None
        if isinstance(r.get("Sale1D"), (int, float)) and r["Sale1D"] > 0:
            when = datetime.fromtimestamp(int(r["Sale1D"]) / 1000, timezone.utc).strftime("%Y-%m-%d")
        price = dollars(r.get("Sale1Amt"))
        sold = price >= 10000 and when and 0.5 * value <= price <= 2 * value
        city = " ".join(str(r.get("LocCity") or "").split()).title().replace("Williasmburg", "Williamsburg")
        rows.append({"COUNTY_PIN": pin, "ANUMBER": str(num), "ST_NAME": street, "CTU_NAME": city,
                     "ZIP": str(r.get("Zip_Code") or "").strip()[:5], "CO_NAME": "James City", "EMV_TOTAL": value,
                     "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": dollars(r.get("YrBuilt")) or None,
                     "USECLASS1": "Residential", "DWELL_TYPE": "single family", "SALE_DATE": when if sold else None,
                     "SALE_VALUE": price if sold else None, "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    print(f"  James City: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "James City")))


STANDALONE["James City VA"] = fetch_james_city_va


# ---- Bedford County VA: the county's open-data property service. Master table (/9) holds site address, city, ZIP,
# property class and the newest reassessment (TotVal1, dated Assmnt1D); Improvements (/7) holds each dwelling's
# finished size and year; County Parcels (/0) holds the shape and the last sales, keyed RPC = Master PIN. No sale
# qualification code (0.5-2x rule). Owner, mailing and grantor fields are never requested.
BEDFORD_VA = "https://webgis.bedfordcountyva.gov/arcgis/rest/services/OpenData/OpenDataProperty/MapServer/"


def fetch_bedford_va(out: Path) -> int:
    from collections import Counter
    from datetime import datetime
    master = {}
    for r in table_rows(BEDFORD_VA + "9", ["PIN", "PropertyStreet", "PropertyCity", "PropertyZip", "PCDesc", "Assmnt1D",
                                          "TotVal1"], page=1000):
        master[str(r.get("PIN") or "").strip()] = r
    dwell, count = {}, Counter()
    for r in table_rows(BEDFORD_VA + "7", ["PIN", "ImprType", "UseDesc", "YrBuilt", "FinSize"], page=1000):
        pin = str(r.get("PIN") or "").strip()
        if str(r.get("ImprType") or "").strip().upper() != "DWELLING":
            continue
        count[pin] += 1
        dwell[pin] = r
    rows, done = [], set()
    for r in table_rows(BEDFORD_VA + "0", ["RPC", "Sale1D", "Sale1Amt"], page=1000, geom=True):
        pin = str(r.get("RPC") or "").strip()
        m, d = master.get(pin), dwell.get(pin)
        # The parcel map draws some parcels as several shapes: keep one record per parcel.
        if not m or not d or count[pin] != 1 or not r.get("_pt") or pin in done:
            continue
        done.add(pin)
        use = str(d.get("UseDesc") or "").strip().lower()
        kind = "single family" if use.startswith("single") else "condo" if ("town" in use or "condo" in use) else None
        addr = re.match(r"^(\d+)[A-Z]?\s+(.+)$", " ".join(str(m.get("PropertyStreet") or "").upper().split()))
        size, value = dollars(d.get("FinSize")), dollars(m.get("TotVal1"))
        if not kind or not addr or size < 300 or value <= 0:
            continue
        vy = str(m.get("Assmnt1D") or "")[-4:]
        when = None
        try:
            when = datetime.strptime(str(r.get("Sale1D") or "").strip(), "%m/%d/%Y").strftime("%Y-%m-%d")
        except ValueError:
            pass
        price = dollars(r.get("Sale1Amt"))
        sold = price >= 10000 and when and 0.5 * value <= price <= 2 * value
        rows.append({"COUNTY_PIN": pin, "ANUMBER": addr.group(1), "ST_NAME": addr.group(2),
                     "CTU_NAME": " ".join(re.sub(r"[^A-Za-z .'-]", " ", str(m.get("PropertyCity") or "")).split()).title(),
                     "ZIP": str(m.get("PropertyZip") or "").strip()[:5], "CO_NAME": "Bedford", "EMV_TOTAL": value,
                     "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": dollars(d.get("YrBuilt")) or None,
                     "USECLASS1": "Residential", "DWELL_TYPE": kind, "SALE_DATE": when if sold else None,
                     "SALE_VALUE": price if sold else None, "LON": r["_pt"][0], "LAT": r["_pt"][1],
                     "VALUE_YEAR": int(vy) if vy.isdigit() else 2026})
    print(f"  Bedford VA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale, value years "
          f"{Counter(r['VALUE_YEAR'] for r in rows).most_common(3)}")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Bedford")))


STANDALONE["Bedford VA"] = fetch_bedford_va


# ---- Fauquier County VA: the county's tax parcel download layer (Vision appraisal): fair market value (Final_Valu;
# Total_ASSE is the land-use-deferred taxable value), living area, year built, use, last sale and site address.
# PSTLCITY/PSTLZIP5 are mailing fields, so the ZIP comes from the parcel's location and the city is the most common
# mailing city of owner-occupied homes in that ZIP. No sale qualification code (0.5-2x rule). Owner fields never asked.
FAUQUIER_VA = "https://services.arcgis.com/oAoeYJ1kqmAwcEC2/arcgis/rest/services/Tax_Parcels_DL/FeatureServer/0"


def fetch_fauquier_va(out: Path) -> int:
    from collections import Counter, defaultdict
    want = ["PARCELID", "SITEADDRES", "PSTLADDRES", "PSTLCITY", "Primary__1", "LASTSALEDA", "LASTSALEPR", "Final_Valu",
            "Living_Are", "Year_Built"]
    seen, recs = Counter(), []
    for r in table_rows(FAUQUIER_VA, want, where="Living_Are <> ' '", oid="FID", geom=True):
        seen[str(r.get("PARCELID") or "").strip()] += 1
        recs.append(r)
    rows, home_city = [], []
    for r in recs:
        pin = str(r.get("PARCELID") or "").strip()
        use = str(r.get("Primary__1") or "").upper()
        kind = "condo" if ("TOWN" in use or "CONDO" in use) else "single family" if use.startswith("SFD") else None
        site = " ".join(str(r.get("SITEADDRES") or "").upper().split())
        addr = re.match(r"^(\d+)[A-Z]?\s+(.+)$", site)
        size, value = dollars(r.get("Living_Are")), dollars(r.get("Final_Valu"))
        if seen[pin] != 1 or not kind or not addr or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        when = str(r.get("LASTSALEDA") or "").strip()[:10] or None
        price = dollars(r.get("LASTSALEPR"))
        sold = price >= 10000 and when and 0.5 * value <= price <= 2 * value
        own = site == " ".join(str(r.get("PSTLADDRES") or "").upper().split())
        home_city.append(" ".join(str(r.get("PSTLCITY") or "").split()).title() if own else "")
        rows.append({"COUNTY_PIN": pin, "ANUMBER": addr.group(1), "ST_NAME": addr.group(2), "CTU_NAME": "",
                     "ZIP": "", "CO_NAME": "Fauquier", "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size,
                     "YEAR_BUILT": dollars(r.get("Year_Built")) or None, "USECLASS1": "Residential", "DWELL_TYPE": kind,
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    by_zip = defaultdict(Counter)
    for r, z, c in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows]), home_city):
        r["ZIP"] = z
        if c:
            by_zip[z][c] += 1
    for r in rows:
        r["CTU_NAME"] = by_zip[r["ZIP"]].most_common(1)[0][0] if by_zip[r["ZIP"]] else "Fauquier County"
    print(f"  Fauquier VA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Fauquier")))


STANDALONE["Fauquier VA"] = fetch_fauquier_va


# ---- York County VA: the county's land records layer (one row per parcel): 2026 market value (MVAL2026, falling
# back to currTotalVal), living area, year built, use, last transfer and price, site address and ZIP. No site city
# (the county is all Yorktown, Seaford, Grafton, Williamsburg or Newport News post offices): homes are grouped
# under "York County". Sales marked "Qualifying Sale - Arms Length" only. Owner fields are never requested.
YORK_KINDS = {"SINGLE FAMILY IMPROVED": "single family", "WATERFRONT IMPROVED": "single family",
              "LAKEFRONT IMPROVED": "single family", "MODULAR": "single family", "TOWNHOUSE IMPROVED": "condo",
              "CONDO IMPROVED": "condo"}
YORK_VA = "https://maps.yorkcounty.gov/arcgis/rest/services/AGOservices/Landrecords_Service/FeatureServer/7"


def fetch_york_va(out: Path) -> int:
    from collections import Counter
    from datetime import datetime, timezone
    want = ["GPIN", "ADDRESS", "propertyZipCode", "useDescription", "livingArea", "yearBuilt", "MVAL2026",
            "currTotalVal", "consideration", "transferDate", "validityCodeDesc"]
    seen, recs = Counter(), []
    for r in table_rows(YORK_VA, want, where="livingArea > 0", geom=True):
        seen[str(r.get("GPIN") or "").strip()] += 1
        recs.append(r)
    rows = []
    for r in recs:
        pin = str(r.get("GPIN") or "").strip()
        use = str(r.get("useDescription") or "").upper()
        kind = YORK_KINDS.get(use.strip())
        addr = re.match(r"^(\d+)\s+(?:[A-Z]\s+)?(.+)$", " ".join(str(r.get("ADDRESS") or "").upper().split()))
        size = dollars(r.get("livingArea"))
        value = dollars(r.get("MVAL2026")) or dollars(r.get("currTotalVal"))
        if seen[pin] != 1 or not kind or not addr or size < 300 or value <= 0 or not r.get("_pt"):
            continue
        when = None
        if isinstance(r.get("transferDate"), (int, float)) and r["transferDate"] > 0:
            when = datetime.fromtimestamp(int(r["transferDate"]) / 1000, timezone.utc).strftime("%Y-%m-%d")
        price = dollars(r.get("consideration"))
        sold = price >= 10000 and when and str(r.get("validityCodeDesc") or "").startswith("Qualifying")
        rows.append({"COUNTY_PIN": pin, "ANUMBER": addr.group(1), "ST_NAME": addr.group(2), "CTU_NAME": "York County",
                     "ZIP": str(r.get("propertyZipCode") or "").strip()[:5], "CO_NAME": "York", "EMV_TOTAL": value,
                     "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": dollars(r.get("yearBuilt")) or None,
                     "USECLASS1": "Residential", "DWELL_TYPE": kind, "SALE_DATE": when if sold else None,
                     "SALE_VALUE": price if sold else None, "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    print(f"  York VA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["York VA"] = fetch_york_va


# ---- Henrico County VA (suburbs around Richmond): the county's public "Tax Parcels and CAMA Data External" layer (one
# row per parcel): tax year, current land + improvement value (Virginia assesses at full market value), finished
# square feet, year built, use code, last sale with the county's sale classification (0 = the common open-market code),
# site address and postal city. Owner and legal fields are never requested.
HENRICO_VA = "https://portal.henrico.gov/mapping/rest/services/Layers/Tax_Parcels_and_CAMA_Data_External/FeatureServer/0"
HENRICO_HOME_USES = {"210": "single family", "223": "single family", "224": "single family", "225": "single family",
                     "226": "single family", "227": "single family", "270": "single family", "280": "condo"}


def fetch_henrico_va(out: Path) -> int:
    from collections import Counter
    from datetime import datetime, timezone
    fields = ["PID", "GPIN", "CITY", "ZIP_CODE", "LAST_SALE_DATE", "LAST_SALE_PRICE", "USE_CODE", "TAX_YEAR",
              "LAND_VALUE_CURRENT", "IMPROVEMENTS_VALUE_CURRENT", "HOUSE_NUMBER", "PRE_DIR", "ST_NAME", "ST_TYPE",
              "SUF_DIR", "UNIT", "NUMBER_PROPERTY_CARDS", "SALE_CLASSIFICATION_CODE", "SQFT_FINISHED", "YEAR_BUILT",
              "PARCEL_ACREAGE"]
    years, codes, rows, seen = Counter(), Counter(), [], set()
    for r in table_rows(HENRICO_VA, fields, where="RESIDENTIAL_COMMERCIAL = 'R'", page=2000, geom=True):
        kind = HENRICO_HOME_USES.get(str(r.get("USE_CODE") or "").strip())
        pin = str(r.get("PID") or "").strip()
        num = str(r.get("HOUSE_NUMBER") or "").strip()
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("PRE_DIR", "ST_NAME", "ST_TYPE", "SUF_DIR")).upper().split())
        land, imp = dollars(r.get("LAND_VALUE_CURRENT")), dollars(r.get("IMPROVEMENTS_VALUE_CURRENT"))
        size = dollars(r.get("SQFT_FINISHED"))
        if (not kind or not pin or pin in seen or not num.isdigit() or not street or imp <= 0 or size < 300
                or not r.get("_pt") or (r.get("NUMBER_PROPERTY_CARDS") or 1) > 1):
            continue
        seen.add(pin)
        years[str(r.get("TAX_YEAR") or "")] += 1
        code = str(r.get("SALE_CLASSIFICATION_CODE") or "").strip()
        codes[code] += 1
        when = None
        if isinstance(r.get("LAST_SALE_DATE"), (int, float)) and r["LAST_SALE_DATE"] > 0:
            when = datetime.fromtimestamp(int(r["LAST_SALE_DATE"]) / 1000, timezone.utc).strftime("%Y-%m-%d")
        price = dollars(r.get("LAST_SALE_PRICE"))
        sale = (when, price) if when and price >= 10000 and code == "0" else None
        city = re.sub(r"\s+VA$", "", " ".join(str(r.get("CITY") or "").split())).title()
        rows.append(co_row("Henrico", pin, num, street, str(r.get("UNIT") or "").strip(), city,
                           str(r.get("ZIP_CODE") or "").strip(), kind, land + imp, size, dollars(r.get("YEAR_BUILT")),
                           sale, r["_pt"], int(years.most_common(1)[0][0] or 2026), land,
                           float(r.get("PARCEL_ACREAGE") or 0) if kind == "single family" else 0))
    year = int(years.most_common(1)[0][0] or 2026)
    for r in rows:
        r["VALUE_YEAR"] = year
    print(f"  Henrico years {years.most_common(3)}; sale codes {codes.most_common(8)}")
    print(f"  Henrico VA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Henrico")))


STANDALONE["Henrico VA"] = fetch_henrico_va


# ---- Newport News VA: the city's operational parcel layer (one row per parcel): current land + improvement value,
# residential floor area and year built, use, last sale, site address and a parcel point. No sale qualification code
# (0.5-2x rule). Owner and mailing fields are never requested.
NEWPORT_NEWS_VA = "https://maps.nnva.gov/gis/rest/services/Operational/Parcel/MapServer/0"
NEWPORT_NEWS_KINDS = {"SINGLE FAMILY DETACHED": "single family", "PRD (DETACHED)": "single family",
                      "CONDOMINIUM": "condo", "PRD (ATTACHED)": "condo", "SINGLE FAMILY ATTACHED": "condo"}


def fetch_newport_news_va(out: Path) -> int:
    from collections import Counter
    from datetime import datetime, timezone
    want = ["PARCELID", "SITEADDRESS", "USEDSCRP", "RESFLRAREA", "RESYRBLT", "CNTLNDVAL", "CNTIMPVAL", "LIVUNIT",
            "LATITUDE", "LONGITUDE", "LASTSALEDATE", "LASTSALEPRICE"]
    seen, recs = Counter(), []
    for r in table_rows(NEWPORT_NEWS_VA, want, where="RESFLRAREA > 0"):
        seen[str(r.get("PARCELID") or "").strip()] += 1
        recs.append(r)
    rows = []
    for r in recs:
        pin = str(r.get("PARCELID") or "").strip()
        kind = NEWPORT_NEWS_KINDS.get(str(r.get("USEDSCRP") or "").strip().upper())
        addr = re.match(r"^(\d+)[A-Z]?\s+(.+)$", " ".join(str(r.get("SITEADDRESS") or "").upper().split()))
        size = dollars(r.get("RESFLRAREA"))
        value = dollars(r.get("CNTLNDVAL")) + dollars(r.get("CNTIMPVAL"))
        lat, lon = r.get("LATITUDE"), r.get("LONGITUDE")
        if seen[pin] != 1 or not kind or not addr or size < 300 or value <= 0 or not lat or not lon \
                or (r.get("LIVUNIT") or 1) > 1:
            continue
        when = None
        if isinstance(r.get("LASTSALEDATE"), (int, float)) and r["LASTSALEDATE"] > 0:
            when = datetime.fromtimestamp(int(r["LASTSALEDATE"]) / 1000, timezone.utc).strftime("%Y-%m-%d")
        price = dollars(r.get("LASTSALEPRICE"))
        sold = price >= 10000 and when and 0.5 * value <= price <= 2 * value
        rows.append({"COUNTY_PIN": pin, "ANUMBER": addr.group(1), "ST_NAME": addr.group(2), "CTU_NAME": "Newport News",
                     "ZIP": "", "CO_NAME": "Newport News City", "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size,
                     "YEAR_BUILT": dollars(r.get("RESYRBLT")) or None, "USECLASS1": "Residential", "DWELL_TYPE": kind,
                     "SALE_DATE": when if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": round(float(lon), 6), "LAT": round(float(lat), 6), "VALUE_YEAR": 2026})
    for r, z in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
        r["ZIP"] = z
    print(f"  Newport News VA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Newport News City VA"] = fetch_newport_news_va


# ---- Norfolk VA: the city's open data (data.norfolk.gov): assessment roll qva7-tzrf (fiscal year 2027 values, as of
# January 1, 2026: total and land value, finished living area, year built, use, acres, site address, last transfer
# date and price) joined by GPIN to the city's address table ere7-kake for parcel centres. Owner, grantor, grantee and
# legal columns are never requested. No sale qualification code (0.5-2x rule).
NORFOLK_VA = "https://data.norfolk.gov/resource/qva7-tzrf.csv"
NORFOLK_POINTS = "https://data.norfolk.gov/resource/ere7-kake.csv"


def fetch_norfolk_va(out: Path) -> int:
    from collections import Counter
    pts = {}
    for r in csv_query_rows(NORFOLK_POINTS, "gpin,parcel_centroid_latitude,parcel_centroid_longitude",
                            "parcel_centroid_latitude IS NOT NULL", "gpin"):
        try:
            pts.setdefault(r["gpin"].strip(), (round(float(r["parcel_centroid_longitude"]), 6),
                                               round(float(r["parcel_centroid_latitude"]), 6)))
        except (KeyError, ValueError):
            pass
    print(f"  Norfolk parcel points: {len(pts)}")
    uses, rows, seen = Counter(), [], set()
    for r in csv_query_rows(NORFOLK_VA, "lrsn,parcel_id,gpin,property_street_number,property_street_direction,"
                                        "property_street_name,property_street_type,property_street_suffix,unit_number,"
                                        "property_zip,acreage,property_use,residential_finished_living,"
                                        "improvement_year_built,current_land_value,current_total_value,transfer_date,"
                                        "consideration", "residential_finished_living > 0", "lrsn"):
        use = str(r.get("property_use") or "").strip()
        uses[use] += 1
        u = use.upper()
        kind = "single family" if u.startswith("SINGLE FAMILY - DETACHED") else \
            "condo" if "CONDO" in u or "TOWN" in u or u.startswith("SINGLE FAMILY") else None
        pin, num = str(r.get("parcel_id") or "").strip(), str(r.get("property_street_number") or "").strip()
        pt = pts.get(str(r.get("gpin") or "").strip())
        if not kind or not pin or pin in seen or not num.isdigit() or not pt:
            continue
        seen.add(pin)
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("property_street_direction", "property_street_name",
                                                                  "property_street_type", "property_street_suffix")).upper().split())
        value, land = dollars(r.get("current_total_value")), dollars(r.get("current_land_value"))
        d, p = any_date(str(r.get("transfer_date") or "")[:10]), dollars(r.get("consideration"))
        row = co_row("Norfolk City", pin, num, street, str(r.get("unit_number") or "").strip(), "Norfolk",
                     str(r.get("property_zip") or ""), kind, value, dollars(r.get("residential_finished_living")),
                     dollars(r.get("improvement_year_built")), (d, p) if d and d >= "2000" and p >= 10000 else None, pt,
                     2026, land if 0 < land < value else 0, float(r.get("acreage") or 0) if kind == "single family" else 0)
        if value > 0 and row["FIN_SQ_FT"] >= 300:
            rows.append(row)
    print("  Norfolk uses:", uses.most_common(15))
    print(f"  Norfolk VA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Norfolk City VA"] = fetch_norfolk_va


# ---- Roanoke County VA (with the Town of Vinton): the county's Parcel_Report layer (one row per building card):
# market total and land value for all cards, finished area, year built, building type, acres, site address, ZIP city,
# lat/lon and the last sale with its validity (QUALIFIED counts). Owner and mailing fields are never requested.
ROANOKE_CO_VA = "https://arcgis.roanokecountyva.gov/public/rest/services/Published_Geodata/RealEstate/MapServer/24"
ROANOKE_CO_KINDS = {"SINGLE FAMILY RESIDENCE": "single family", "SINGLE FAMILY SMALL": "single family",
                    "RURAL HOMESITE": "single family", "RURAL HOMESITE / SMALL": "single family",
                    "PATIO HOME": "single family", "TOWNHOUSE": "condo", "CONDOMINIUM": "condo"}


def fetch_roanoke_county_va(out: Path) -> int:
    from collections import Counter
    recs, cards = [], Counter()
    for r in table_rows(ROANOKE_CO_VA, ["ParcelID", "MaxOfCardNumber", "BuildingTypeDescription", "TotalFinSqFt",
                                        "YearBuilt", "SumAllCardsTotalMarketValue", "SumAllCardsLandOnlyValue",
                                        "Calc_Acreage", "Address_Number", "Prefix_Directional", "Street_Name",
                                        "Street_Suffix", "Unit_Number", "Zip_City", "Zip_Code", "LATITUDE", "LONGITUDE",
                                        "TaxYearForValue", "SalePrice1", "SaleDateYMD1", "SaleValidityDescription1"],
                        where="TotalFinSqFt > 0"):
        cards[str(r.get("ParcelID") or "").strip()] += 1
        recs.append(r)
    rows = []
    for r in recs:
        pin = str(r.get("ParcelID") or "").strip()
        kind = ROANOKE_CO_KINDS.get(str(r.get("BuildingTypeDescription") or "").strip().upper())
        num = str(r.get("Address_Number") or "").strip()
        if not kind or cards[pin] != 1 or (r.get("MaxOfCardNumber") or 1) > 1 or not num.isdigit() or \
                not r.get("LATITUDE") or not r.get("LONGITUDE"):
            continue
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("Prefix_Directional", "Street_Name",
                                                                  "Street_Suffix")).upper().split())
        value, land = dollars(r.get("SumAllCardsTotalMarketValue")), dollars(r.get("SumAllCardsLandOnlyValue"))
        d, p = any_date(r.get("SaleDateYMD1")), dollars(r.get("SalePrice1"))
        ok = str(r.get("SaleValidityDescription1") or "").strip().upper() == "QUALIFIED"
        row = co_row("Roanoke", pin, num, street, str(r.get("Unit_Number") or "").strip(),
                     " ".join(str(r.get("Zip_City") or "").split()).title(), str(r.get("Zip_Code") or ""), kind, value,
                     dollars(r.get("TotalFinSqFt")), dollars(r.get("YearBuilt")),
                     (d, p) if ok and d and p >= 10000 else None,
                     (round(float(r["LONGITUDE"]), 6), round(float(r["LATITUDE"]), 6)),
                     int(r.get("TaxYearForValue") or 2026), land if 0 < land < value else 0,
                     float(r.get("Calc_Acreage") or 0) if kind == "single family" else 0)
        if value > 0 and row["FIN_SQ_FT"] >= 300:
            rows.append(row)
    print(f"  Roanoke County VA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Roanoke")))


STANDALONE["Roanoke VA"] = fetch_roanoke_county_va


# ---- Lynchburg VA: the city assessor's parcel layer (Property/MapServer/13): current total and land value, finished
# size, year built, property class, legal acres, site address and the last sale (no qualification code: 0.5-2x rule).
# Owner and mailing fields are never requested.
LYNCHBURG_VA = "https://mapviewer.lynchburgva.gov/arcgis/rest/services/Property/Property/MapServer/13"
LYNCHBURG_KINDS = {"RESIDENTIAL - DETACHED SNG FAM": "single family", "RESIDENTIAL - ATTACHED SNG FAM": "condo",
                   "RESIDENTIAL - TOWNHOUSE": "condo", "RESIDENTIAL - CONDOMINIUM": "condo"}


def fetch_lynchburg_va(out: Path) -> int:
    from collections import Counter
    recs, seen = [], Counter()
    for r in table_rows(LYNCHBURG_VA, ["Parcel_ID", "LocNum", "LocStrtName", "LocStrtType", "LocUnitNum", "LocZip",
                                       "Current_Total", "Current_Land", "FinSize", "YrBuilt", "LegalAc", "Sale1Amt",
                                       "Sale1dt", "PCDesc", "NumDwlg"], where="FinSize > 0", geom=True):
        seen[str(r.get("Parcel_ID") or "").strip()] += 1
        recs.append(r)
    rows = []
    for r in recs:
        pin, num = str(r.get("Parcel_ID") or "").strip(), str(r.get("LocNum") or "").strip()
        kind = LYNCHBURG_KINDS.get(str(r.get("PCDesc") or "").strip().upper())
        if not kind or seen[pin] != 1 or (r.get("NumDwlg") or 1) > 1 or not num.isdigit() or not r.get("_pt"):
            continue
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("LocStrtName", "LocStrtType")).upper().split())
        value, land = dollars(r.get("Current_Total")), dollars(r.get("Current_Land"))
        d, p = any_date(r.get("Sale1dt")), dollars(r.get("Sale1Amt"))
        row = co_row("Lynchburg City", pin, num, street, str(r.get("LocUnitNum") or "").strip(), "Lynchburg",
                     str(r.get("LocZip") or ""), kind, value, dollars(r.get("FinSize")), dollars(r.get("YrBuilt")),
                     (d, p) if d and p >= 10000 else None, r["_pt"], 2026, land if 0 < land < value else 0,
                     float(r.get("LegalAc") or 0) if kind == "single family" else 0)
        if value > 0 and row["FIN_SQ_FT"] >= 300:
            rows.append(row)
    print(f"  Lynchburg VA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Lynchburg City VA"] = fetch_lynchburg_va


# ---- Winchester VA: the city's parcel layer (Winchester/Parcels/MapServer/0): total and land value, living area
# (text), year built, condition and grade, acres, site address, last sale (no qualification code: 0.5-2x rule).
# Owner, grantor and mailing fields are never requested.
WINCHESTER_VA = "https://gis.winchesterva.gov/arcgis/rest/services/Winchester/Parcels/MapServer/0"


def fetch_winchester_va(out: Path) -> int:
    rows, seen = [], set()
    for r in table_rows(WINCHESTER_VA, ["PID", "MHSE_", "MDIRCT", "MSTRT", "MSTTYP", "MPRZP1", "MTOTPR", "MTOTLD",
                                        "MTOTA", "MYRBLT", "MACRE", "CONDDESC", "CLASSDESC", "MSELLP", "DATESOLD",
                                        "OCCDESC"], where="OCCDESC IN ('DWELLING', 'TOWNHOUSE-CONDOMINUM')", geom=True):
        pin, num = str(r.get("PID") or "").strip(), str(r.get("MHSE_") or "").strip()
        if not pin or pin in seen or not num.isdigit() or not int(num) or not r.get("_pt"):
            continue
        seen.add(pin)
        kind = "single family" if str(r.get("OCCDESC")).strip().upper() == "DWELLING" else "condo"
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("MDIRCT", "MSTRT", "MSTTYP")).upper().split())
        value, land = dollars(r.get("MTOTPR")), dollars(r.get("MTOTLD"))
        d, p = any_date(r.get("DATESOLD")), dollars(r.get("MSELLP"))
        row = co_row("Winchester City", pin, num, street, "", "Winchester", str(r.get("MPRZP1") or ""), kind, value,
                     dollars(r.get("MTOTA")), dollars(r.get("MYRBLT")), (d, p) if d and p >= 10000 else None, r["_pt"],
                     2026, land if 0 < land < value else 0, float(r.get("MACRE") or 0) if kind == "single family" else 0)
        row["COND_SCALE"] = cond_num(r.get("CONDDESC"))
        row["GRADE_SCALE"] = grade_num(re.sub(r"(?i)^grade\s*", "", str(r.get("CLASSDESC") or "")))
        if value > 0 and row["FIN_SQ_FT"] >= 300:
            rows.append(row)
    print(f"  Winchester VA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, rows)


STANDALONE["Winchester City VA"] = fetch_winchester_va


# ---- Charlottesville VA: the city's open data tables (OpenData_2): residential details (/17: finished living area,
# year built, use, street address, unit), current assessments (/1), base data (/8: parcel number -> GPIN) and all
# recorded sales (/3, latest kept); home locations from the parcel boundary layer (OpenData_1/43, by GPIN). No sale
# qualification code (0.5-2x rule). No owner fields are requested.
CHARLOTTESVILLE_VA = "https://gisweb.charlottesville.org/arcgis/rest/services/"
CHARLOTTESVILLE_KINDS = {"single family": "single family", "single family attached": "condo",
                         "condominium": "condo"}


def fetch_charlottesville_va(out: Path) -> int:
    from collections import Counter
    from datetime import datetime, timezone
    t2 = CHARLOTTESVILLE_VA + "OpenData_2/MapServer/"
    details, seen = {}, Counter()
    for r in table_rows(t2 + "17", ["ParcelNumber", "SquareFootageFinishedLiving", "YearBuilt", "UseCode",
                                    "StreetNumber", "StreetName", "Unit"], oid="RecordID_Int"):
        pin = str(r.get("ParcelNumber") or "").strip()
        seen[pin] += 1
        details[pin] = r
    value = {str(r.get("ParcelNumber") or "").strip(): dollars(r.get("CurrentAssessedValue"))
             for r in table_rows(t2 + "1", ["ParcelNumber", "CurrentAssessedValue"])}
    gpin = {str(r.get("ParcelNumber") or "").strip(): r.get("GPIN")
            for r in table_rows(t2 + "8", ["ParcelNumber", "GPIN"], oid="RecordID_Int")}
    sale = {}
    for r in table_rows(t2 + "3", ["ParcelNumber", "SaleAmount", "SaleDate"], where="SaleAmount > 0",
                        oid="RecordID_Int"):
        pin, d = str(r.get("ParcelNumber") or "").strip(), r.get("SaleDate")
        if isinstance(d, (int, float)) and (pin not in sale or d > sale[pin][0]):
            sale[pin] = (d, dollars(r.get("SaleAmount")))
    where = {}
    for r in table_rows(CHARLOTTESVILLE_VA + "OpenData_1/MapServer/43", ["GPIN"], page=1000, geom=True):
        if r.get("_pt") and r.get("GPIN") is not None:
            where[r["GPIN"]] = r["_pt"]
    rows = []
    for pin, r in details.items():
        kind = CHARLOTTESVILLE_KINDS.get(str(r.get("UseCode") or "").strip().lower())
        num, street = str(r.get("StreetNumber") or "").strip(), " ".join(str(r.get("StreetName") or "").upper().split())
        unit = str(r.get("Unit") or "").strip()
        size, val, pt = dollars(r.get("SquareFootageFinishedLiving")), value.get(pin, 0), where.get(gpin.get(pin))
        if seen[pin] != 1 or not kind or not re.fullmatch(r"\d+", num) or not street or size < 300 or val <= 0 \
                or not pt:
            continue
        when, price = None, 0
        if pin in sale:
            when = datetime.fromtimestamp(int(sale[pin][0]) / 1000, timezone.utc).strftime("%Y-%m-%d")
            price = sale[pin][1]
        sold = price >= 10000 and when and 0.5 * val <= price <= 2 * val
        rows.append({"COUNTY_PIN": pin, "ANUMBER": num, "ST_NAME": street + (f" UNIT {unit}" if unit else ""),
                     "CTU_NAME": "Charlottesville", "ZIP": "", "CO_NAME": "Charlottesville City", "EMV_TOTAL": val,
                     "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": dollars(r.get("YearBuilt")) or None,
                     "USECLASS1": "Residential", "DWELL_TYPE": kind, "SALE_DATE": when if sold else None,
                     "SALE_VALUE": price if sold else None, "LON": pt[0], "LAT": pt[1], "VALUE_YEAR": 2026})
    for r, z in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
        r["ZIP"] = z
    print(f"  Charlottesville VA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, rows)


STANDALONE["Charlottesville City VA"] = fetch_charlottesville_va


# ---- King County WA (Seattle): the Assessor's free data download extracts (aqua.kingcounty.gov/extranet/assessor):
# Residential Building (finished living area, year built, site address, ZIP, living units), Real Property Account
# (appraised land + improvement value, bill year; the "NoName" file without taxpayer names), Parcel (present use)
# Value History (the newest valuation, ahead of the account file), and Real Property Sales (arm's-length
# single-parcel residential sales). Map points, city and ZIP from the county's
# Parcel Address layer. Buyer and seller names in the sales file are never read.
KING_WA = "https://aqua.kingcounty.gov/extranet/assessor/"
KING_WA_POINTS = "https://services.arcgis.com/Ej0PsM5Aw677QF1W/arcgis/rest/services/PARCEL_ADDRESS_4CO_AREA_2876/FeatureServer/0"
KING_WA_USES = {"2": "single family", "6": "single family", "29": "condo"}  # 29 = townhouse plat


def fetch_king_wa(out: Path) -> int:
    from collections import Counter
    from datetime import datetime
    pin = lambda r: r["Major"].zfill(6) + r["Minor"].zfill(4)
    use = {pin(r): r["PresentUse"] for r in zip_csv(open_zip(KING_WA + "Parcel.zip"), "EXTR_Parcel.csv",
                                                     ["Major", "Minor", "PresentUse"])}
    value, bill = {}, Counter()
    for r in zip_csv(open_zip(KING_WA + "Real%20Property%20Account.zip"), "EXTR_RPAcct_NoName.csv",
                     ["Major", "Minor", "BillYr", "ApprLandVal", "ApprImpsVal"]):
        p, y = pin(r), dollars(r["BillYr"])
        if p not in value or y > value[p][0]:
            value[p] = (y, dollars(r["ApprLandVal"]) + dollars(r["ApprImpsVal"]), "")
    # The account file still carries the values being billed (tax year 2026). The newer valuation (valued year 2026,
    # for 2027 taxes, on this year's notices) is in the value history: keep each parcel's newest tax year, latest change.
    for r in zip_csv(open_zip(KING_WA + "Value%20History.zip"), "EXTR_ValueHistory_V.csv",
                     ["Major", "Minor", "TaxYr", "OmitYr", "ApprLandVal", "ApprImpsVal", "ChangeDate"]):
        p, y = pin(r), dollars(r["TaxYr"])
        if p not in value or dollars(r["OmitYr"]) or y < value[p][0]:
            continue
        if y > value[p][0] or r["ChangeDate"] >= value[p][2]:
            value[p] = (y, dollars(r["ApprLandVal"]) + dollars(r["ApprImpsVal"]), r["ChangeDate"])
    bldg, count = {}, Counter()
    for r in zip_csv(open_zip(KING_WA + "Residential%20Building.zip"), "EXTR_ResBldg.csv",
                     ["Major", "Minor", "NbrLivingUnits", "BuildingNumber", "Fraction", "DirectionPrefix",
                      "StreetName", "StreetType", "DirectionSuffix", "ZipCode", "SqFtTotLiving", "YrBuilt"]):
        p = pin(r)
        count[p] += 1
        bldg[p] = r
    sales, per_doc = {}, Counter()
    srows = []
    for r in zip_csv(open_zip(KING_WA + "Real%20Property%20Sales.zip"), "EXTR_RPSale.csv",
                     ["ExciseTaxNbr", "Major", "Minor", "DocumentDate", "SalePrice", "PrincipalUse", "SaleReason",
                      "SaleInstrument"]):
        if r["PrincipalUse"].strip() == "6" and r["SaleReason"].strip() == "1" and dollars(r["SalePrice"]) >= 10000:
            per_doc[r["ExciseTaxNbr"]] += 1
            srows.append(r)
    for r in srows:
        if per_doc[r["ExciseTaxNbr"]] != 1:
            continue
        d = r["DocumentDate"].strip()[:10]
        try:
            d = datetime.strptime(d, "%m/%d/%Y").strftime("%Y-%m-%d") if "/" in d else d
        except ValueError:
            continue
        p = pin(r)
        if d > sales.get(p, ("", 0))[0]:
            sales[p] = (d, dollars(r["SalePrice"]))
    where = {}
    for r in table_rows(KING_WA_POINTS, ["PIN", "CITY", "ZIP"], where="COUNTY = 'KING'", page=1000, geom=True):
        if r.get("_pt"):
            where[str(r.get("PIN") or "").strip()] = r
    print(f"  King WA: {len(bldg)} buildings, {len(value)} accounts, {len(sales)} sold parcels, {len(where)} points, "
          f"bill years {Counter(v[0] for v in value.values()).most_common(3)}")
    rows = []
    for p, b in bldg.items():
        kind, w, v = KING_WA_USES.get(use.get(p, "").strip()), where.get(p), value.get(p)
        num = b["BuildingNumber"].strip()
        street = " ".join(" ".join([b["DirectionPrefix"], b["StreetName"], b["StreetType"],
                                    b["DirectionSuffix"]]).upper().split())
        size = dollars(b["SqFtTotLiving"])
        if count[p] != 1 or not kind or not w or not v or v[1] <= 0 or dollars(b["NbrLivingUnits"]) != 1 \
                or not num.isdigit() or not street or size < 300:
            continue
        s = sales.get(p)
        sold = s and 0.5 * v[1] <= s[1] <= 2 * v[1]
        rows.append({"COUNTY_PIN": p, "ANUMBER": num, "ST_NAME": street,
                     "CTU_NAME": " ".join(str(w.get("CITY") or "").split()).title(),
                     "ZIP": (str(w.get("ZIP") or "").strip() or b["ZipCode"].strip())[:5], "CO_NAME": "King",
                     "EMV_TOTAL": v[1], "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": dollars(b["YrBuilt"]) or None,
                     "USECLASS1": "Residential", "DWELL_TYPE": kind, "SALE_DATE": s[0] if sold else None,
                     "SALE_VALUE": s[1] if sold else None, "LON": w["_pt"][0], "LAT": w["_pt"][1],
                     "VALUE_YEAR": v[0] - 1})
    print(f"  King WA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "King")))


STANDALONE["King WA"] = fetch_king_wa


# ---- Pierce County WA (Tacoma): the Assessor-Treasurer's weekly data mart (online.co.pierce.wa.us/datamart), headerless
# pipe-delimited text files whose column orders are in the data mart's metadata PDFs. tax_account: site address, use
# code, prior and current tax year values (current tax year 2027 = valued 2026). improvement: square feet and primary
# occupancy. improvement_builtas: year built and units. sale: excise sales (grantor/grantee columns never read).
# Map points, city and ZIP from the same four-county address layer as King County.
PIERCE_WA = "https://online.co.pierce.wa.us/datamart/"


def zip_pipe(z, member: str):
    """Rows (lists) of a headerless pipe-delimited text file inside a zip."""
    import io
    name = next(n for n in z.namelist() if n.lower() == member.lower())
    with z.open(name) as raw:
        for line in io.TextIOWrapper(raw, encoding="latin-1", newline=""):
            yield [c.strip() for c in line.rstrip("\r\n").split("|")]


def fetch_pierce_wa(out: Path) -> int:
    from collections import Counter
    from datetime import datetime
    acct, uses = {}, Counter()
    for r in zip_pipe(open_zip(PIERCE_WA + "tax_account.zip"), "tax_account.txt"):
        if len(r) < 21 or r[1] != "REAL":
            continue
        uses[f"{r[4]} {r[5]}"] += 1
        acct[r[0]] = (r[3], r[4], dollars(r[14]), dollars(r[20]))
    imp, nimp, occ = {}, Counter(), Counter()
    for r in zip_pipe(open_zip(PIERCE_WA + "improvement.zip"), "improvement.txt"):
        if len(r) < 12:
            continue
        occ[r[11]] += 1
        o = r[11].upper()
        if any(k in o for k in ("SINGLE FAMILY", "CONDO", "TOWNHOUSE", "DUPLEX", "MOBILE", "APT", "APARTMENT")):
            nimp[r[0]] += 1  # living buildings only: a detached garage or shed doesn't make it a two-house parcel
            imp[r[0]] = (r[2], dollars(r[5]), r[11])
    built = {}
    for r in zip_pipe(open_zip(PIERCE_WA + "improvement_builtas.zip"), "improvement_builtas.txt"):
        if len(r) >= 20 and r[0] not in built:
            built[r[0]] = (dollars(r[16]), dollars(r[19]))
    per_doc, srows, valid = Counter(), [], Counter()
    for r in zip_pipe(open_zip(PIERCE_WA + "sale.zip"), "sale.txt"):
        if len(r) < 11:
            continue
        valid[(r[8], r[9][:20])] += 1
        if dollars(r[1]) == 1 and r[8].upper() in ("1", "V", "VALID", "Y") and dollars(r[4]) >= 10000:
            srows.append(r)
    sales = {}
    for r in srows:
        try:
            d = datetime.strptime(r[3][:10], "%m/%d/%Y").strftime("%Y-%m-%d")
        except ValueError:
            continue
        if d > sales.get(r[2], ("", 0))[0]:
            sales[r[2]] = (d, dollars(r[4]))
    where = {}
    for r in table_rows(KING_WA_POINTS, ["PIN", "CITY", "ZIP"], where="COUNTY = 'PIERCE'", page=1000, geom=True):
        if r.get("_pt"):
            where[str(r.get("PIN") or "").strip()] = r
    print(f"  Pierce WA: {len(acct)} accounts, {len(imp)} improved, {len(built)} built-as, {len(sales)} sold, "
          f"{len(where)} points; tax years {Counter(a[2] for a in acct.values()).most_common(3)}")
    print("  uses:", uses.most_common(25))
    print("  occupancy:", occ.most_common(25))
    print("  sale flags:", valid.most_common(15))
    rows = []
    for p, (ptype, size, occupancy) in imp.items():
        a, w, b = acct.get(p), where.get(p), built.get(p)
        o = occupancy.upper()
        kind = "condo" if "CONDO" in o or "TOWNHOUSE" in o else "single family" if "SINGLE FAMILY" in o else None
        if not a or not w or not kind or nimp[p] != 1 or a[3] <= 0 or size < 300 or (b and b[0] > 1):
            continue
        addr = " ".join(a[0].upper().split())
        m = re.match(r"(\d+)\s+(.+)", addr)
        if not m or "XXX" in addr:
            continue
        s = sales.get(p)
        sold = s and 0.5 * a[3] <= s[1] <= 2 * a[3]
        rows.append({"COUNTY_PIN": p, "ANUMBER": m.group(1), "ST_NAME": m.group(2),
                     "CTU_NAME": " ".join(str(w.get("CITY") or "").split()).title() or "Pierce County",
                     "ZIP": str(w.get("ZIP") or "").strip()[:5], "CO_NAME": "Pierce",
                     "EMV_TOTAL": a[3], "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": (b[1] if b else 0) or None,
                     "USECLASS1": "Residential", "DWELL_TYPE": kind, "SALE_DATE": s[0] if sold else None,
                     "SALE_VALUE": s[1] if sold else None, "LON": w["_pt"][0], "LAT": w["_pt"][1],
                     "VALUE_YEAR": a[2] - 1})
    print(f"  Pierce WA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Pierce")))


STANDALONE["Pierce WA"] = fetch_pierce_wa


# ---- Kitsap County WA (Bremerton): the Assessor's weekly tab-delimited downloads (kitsap.gov/assessor/Documents).
# Dwellings: living square feet by level, year built. Valuations: market value per tax year (newest = valued the year
# before). Property_addresses: site address with postal city and ZIP. No sales file is posted. Map points from the
# four-county address layer.
KITSAP_WA = "https://kitsap.gov/assessor/Documents/"


def kitsap_rows(url: str):
    import csv
    import io
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=900) as r:
        text = r.read().decode("latin-1")
    for row in csv.DictReader(io.StringIO(text), delimiter="\t"):
        yield {k.strip(): (v or "").strip() for k, v in row.items() if k}


def fetch_kitsap_wa(out: Path) -> int:
    from collections import Counter
    digits = lambda t: re.sub(r"\D", "", t or "")
    dw, n = {}, Counter()
    for r in kitsap_rows(KITSAP_WA + "Dwellings.txt"):
        n[r["rp_acct_id"]] += 1
        size = sum(dollars(r[k]) for k in ("above_lvg_sf", "lower_lvg_sf", "bsmt_lvg_sf")) or dollars(r["tot_lvg"])
        dw[r["rp_acct_id"]] = (r["acct_no"], size, dollars(r["yr_blt"]), r["house_type"])
    value, classes = {}, Counter()
    for r in kitsap_rows(KITSAP_WA + "Valuations.txt"):
        y = dollars(r["tax_yr"])
        if r["rp_acct_id"] in dw and y >= value.get(r["rp_acct_id"], (0,))[0]:
            value[r["rp_acct_id"]] = (y, dollars(r["market_value"]), r["property_class"])
    addr, na = {}, Counter()
    for r in kitsap_rows(KITSAP_WA + "Property_addresses.txt"):
        na[r["rp_acct_id"]] += 1
        addr[r["rp_acct_id"]] = r
    where = {}
    for r in table_rows(KING_WA_POINTS, ["PIN", "CITY", "ZIP"], where="COUNTY = 'KITSAP'", page=1000, geom=True):
        if r.get("_pt"):
            where[digits(str(r.get("PIN") or ""))] = r
    for v in value.values():
        classes[v[2]] += 1
    print(f"  Kitsap WA: {len(dw)} dwellings, {len(value)} valued, {len(addr)} addresses, {len(where)} points; "
          f"tax years {Counter(v[0] for v in value.values()).most_common(3)}; classes {classes.most_common(12)}")
    rows, unmatched = [], 0
    for acct, (no, size, yb, htype) in dw.items():
        v, a = value.get(acct), addr.get(acct)
        if n[acct] != 1 or not v or v[1] <= 0 or not a or na[acct] != 1 or size < 300 or not v[2].startswith("11"):
            continue
        w = where.get(digits(no))
        if not w:
            unmatched += 1
            continue
        num = a["st_no"]
        street = " ".join(" ".join([a["prefix"], a["street_name"], a["identifier"], a["suffix"]]).upper().split())
        if not num.isdigit() or not street:
            continue
        if a["suite_unit"]:
            street += f" UNIT {a['suite_unit']}"
        rows.append({"COUNTY_PIN": no, "ANUMBER": num, "ST_NAME": street, "CTU_NAME": a["city"].title(),
                     "ZIP": a["zip_code"][:5], "CO_NAME": "Kitsap", "EMV_TOTAL": v[1], "TOTAL_TAX": 0,
                     "FIN_SQ_FT": size, "YEAR_BUILT": yb or None, "USECLASS1": "Residential",
                     "DWELL_TYPE": "condo" if v[2] in ("141", "142", "143") else "single family", "SALE_DATE": None,
                     "SALE_VALUE": None, "LON": w["_pt"][0], "LAT": w["_pt"][1], "VALUE_YEAR": v[0] - 1})
    print(f"  Kitsap WA: {len(rows)} homes ({unmatched} without a map point)")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Kitsap")))


STANDALONE["Kitsap WA"] = fetch_kitsap_wa


# ---- Snohomish County WA (Everett): the Assessor's open data on the county hub (owner SnocoGIS). Parcel_Centroids:
# 2026 tax-year market value (MKTTL, land MKLND; values set January 1, 2025), site address, use code and a point.
# "Snohomish County Improvement Records" (xlsx item 3c5edc98...): one row per building with use, finished size, year
# built and condition, keyed by PIN. Recent_Property_Sales: price and transfer date by parcel. Owner, taxpayer and
# mailing columns are never requested.
SNOHOMISH_WA = "https://services6.arcgis.com/z6WYi9VRHfgwgtyW/arcgis/rest/services/"
SNOHOMISH_WA_IMPR = "https://www.arcgis.com/sharing/rest/content/items/3c5edc985cec4fba8b3938d16ed1d3c3/data"


def fetch_snohomish_wa(out: Path) -> int:
    from collections import Counter
    digits = lambda t: re.sub(r"\D", "", str(t or ""))
    dw, n, types = {}, Counter(), Counter()
    for r in xlsx_rows(SNOHOMISH_WA_IMPR, ["PIN", "ImprType", "UseDesc", "BldgType", "YrBuilt", "FinSize", "CondCode", "ImpStat"]):
        if str(r.get("ImprType") or "").strip().upper() != "DWELLING":
            continue
        pin = digits(r.get("PIN"))
        n[pin] += 1
        btype = str(r.get("BldgType") or "").strip()
        types[(str(r.get("UseDesc") or "").strip(), re.sub(r"^\d+\s+", "", btype)[:14])] += 1
        dw[pin] = (dollars(r.get("FinSize")), dollars(r.get("YrBuilt")), btype, str(r.get("UseDesc") or ""), r.get("CondCode"))
    print(f"  Snohomish WA: {len(dw)} dwelling parcels; kinds {types.most_common(25)}")
    sales = {}
    for r in table_rows(SNOHOMISH_WA + "Recent_Property_Sales/FeatureServer/0", ["PARCEL_ID", "SALE_PRICE", "TRNSF_DATE"], page=2000):
        pin, price = digits(r.get("PARCEL_ID")), dollars(str(r.get("SALE_PRICE") or "").replace(",", ""))
        m = re.fullmatch(r"([A-Za-z]{3})-(\d{4})", str(r.get("TRNSF_DATE") or "").strip())  # 'Oct-2025': month only
        mon = "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC".find(m.group(1).upper()) // 3 + 1 if m else 0
        day = f"{m.group(2)}-{mon:02d}-15" if m and mon > 0 else None
        if pin and price >= 10000 and day and (pin not in sales or day > sales[pin][0]):
            sales[pin] = (day, price)
    print(f"  Snohomish WA: {len(sales)} parcels with a recent sale, e.g. {list(sales.values())[:3]}")
    rows, uses, years = [], Counter(), Counter()
    for r in table_rows(SNOHOMISH_WA + "Parcel_Centroids/FeatureServer/0",
                        ["PARCEL_ID", "USECODE", "MKTTL", "MKLND", "TAX_YEAR", "SITUSHOUSE", "SITUSPREFX", "SITUSSTRT",
                         "SITUSSTTYP", "SITUSPOSTD", "SITUSUNIT", "SITUSCITY", "SITUSZIP", "GIS_ACRES"],
                        where="MKTTL > 0", page=2000, geom=True):
        pin, use = digits(r.get("PARCEL_ID")), str(r.get("USECODE") or "").strip()
        uses[use[:3]] += 1
        d = dw.get(pin)
        if not d or n[pin] != 1 or not r.get("_pt") or not (use.startswith("11") or use[:3] in ("141", "142", "143")):
            continue
        size, year, btype, udesc, cond = d
        if size < 300 or re.search(r"\b(SW|DW|TW)\b|MOBILE|MANUF", btype.upper()):
            continue
        num = str(r.get("SITUSHOUSE") or "").strip()
        if not num.isdigit() or not int(num):
            continue
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("SITUSPREFX", "SITUSSTRT", "SITUSSTTYP", "SITUSPOSTD")).upper().split())
        condo = use[:3] in ("141", "142", "143")
        ty = dollars(r.get("TAX_YEAR")) or 2026
        years[ty] += 1
        row = co_row("Snohomish", pin, str(int(num)), street, str(r.get("SITUSUNIT") or "").strip(),
                     str(r.get("SITUSCITY") or "").strip().title(), str(r.get("SITUSZIP") or "").strip(),
                     "condo" if condo else "single family", dollars(r.get("MKTTL")), size, year, sales.get(pin), r["_pt"],
                     ty - 1, 0 if condo else dollars(r.get("MKLND")), 0 if condo else float(r.get("GIS_ACRES") or 0))
        c = cond_num(cond)
        if c:
            row["COND_SCALE"] = c
        rows.append(row)
    print(f"  Snohomish WA uses: {uses.most_common(15)}; tax years {dict(years)}")
    print(f"  Snohomish WA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Snohomish")))


STANDALONE["Snohomish WA"] = fetch_snohomish_wa


# ---- Thurston County WA (Olympia): the Assessor's extended property table (map.co.thurston.wa.us/assessors/apte.zip),
# an Access database read with mdbtools. Table residence: finished area by floor, year built, number of families.
# Table apte: site address, building and land value for SIGMA_YEAR (the tax year; valued the year before), last sale.
# Owner and mailing columns are never read. Map points are the county parcel map's shape centers.
THURSTON_WA = "https://map.co.thurston.wa.us/assessors/apte.zip"
THURSTON_WA_PARCELS = "https://map.co.thurston.wa.us/arcgis/rest/services/Thurston/Thurston_Parcels/MapServer/0"


def mdb_table(path: str, table: str):
    import csv
    import io
    import subprocess
    out = subprocess.run(["mdb-export", "-D", "%Y-%m-%d", path, table], capture_output=True, check=True).stdout
    for row in csv.DictReader(io.StringIO(out.decode("latin-1"))):
        yield {k: (v or "").strip() for k, v in row.items()}


def fetch_thurston_wa(out: Path) -> int:
    import tempfile
    from collections import Counter
    z = open_zip(THURSTON_WA)
    with tempfile.TemporaryDirectory() as d:
        path = z.extract(next(n for n in z.namelist() if n.lower().endswith(".accdb")), d)
        res, n = {}, Counter()
        for r in mdb_table(path, "residence"):
            n[r["PARCEL_NO"]] += 1
            res[r["PARCEL_NO"]] = r
        acct = {r["PARCEL_NO"]: r for r in mdb_table(path, "apte") if r["PARCEL_NO"] in res}
    where = {}
    for r in table_rows(THURSTON_WA_PARCELS, ["PARCEL_NO"], page=1000, geom=True):
        if r.get("_pt"):
            where[str(r.get("PARCEL_NO") or "").strip()] = r
    print(f"  Thurston WA: {len(res)} residences, {len(acct)} accounts, {len(where)} points; years "
          f"{Counter(a['SIGMA_YEAR'] for a in acct.values()).most_common(3)}; uses "
          f"{Counter(a['CODE2'] for a in acct.values()).most_common(8)}; sale codes "
          f"{Counter(a['SALE_VRFY'] for a in acct.values()).most_common(10)}")
    rows = []
    for p, r in res.items():
        a, w = acct.get(p), where.get(p)
        if n[p] != 1 or not a or not w or dollars(r["NUM_FAMILI"]) > 1 or a["PACT_CODE"] != "REAL":
            continue
        value = dollars(a["TOTAL_VALU"])
        size = dollars(r["MAIN_FN_AR"]) + dollars(r["UPPR_FN_AR"]) + dollars(r["FN_BSMT_AR"])
        m = re.match(r"(\d+)\s+(.+)", " ".join(a["SITUS_STRE"].upper().split()))
        if value <= 0 or size < 300 or not m:
            continue
        d, price = a["SALE_DATE"][:10], dollars(a["SALE_PRICE"])
        if "/" in d:
            d = oracle_date(d) or ""
        sold = bool(re.match(r"\d{4}-\d\d-\d\d$", d)) and a["MULT_PARCL"] != "Y" and 0.5 * value <= price <= 2 * value
        rows.append({"COUNTY_PIN": p, "ANUMBER": m.group(1), "ST_NAME": m.group(2),
                     "CTU_NAME": a["SITUS_CITY"].title(), "ZIP": a["SITUS_ZIP"][:5], "CO_NAME": "Thurston",
                     "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size,
                     "YEAR_BUILT": dollars(r["YEAR_BUILT"]) or None, "USECLASS1": "Residential",
                     "DWELL_TYPE": "single family", "SALE_DATE": d if sold else None,
                     "SALE_VALUE": price if sold else None, "LON": w["_pt"][0], "LAT": w["_pt"][1],
                     "VALUE_YEAR": dollars(a["SIGMA_YEAR"]) - 1})
    print(f"  Thurston WA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Thurston")))


STANDALONE["Thurston WA"] = fetch_thurston_wa


# ---- Whatcom County WA (Bellingham): the county's public tax parcel layer (wcgis.whatcomcounty.us WhatcomCo_Property
# MapServer/1): market value, living area, year built, use code, site address and city. Valued 2026 for 2027 taxes
# (the layer links each parcel to the 2026 roll). Taxpayer and owner columns are in the layer and are never requested.
# No site ZIP (placed in Census ZIP areas) and no sales.
WHATCOM_WA = "https://wcgis.whatcomcounty.us/arcgis/rest/services/EnterprisePublishing/WhatcomCo_Property/MapServer/1"


def fetch_whatcom_wa(out: Path) -> int:
    from collections import Counter
    fields = ["prop_id", "geo_id", "property_type", "situs_num", "situs_street_prefix", "situs_street", "situs_unit",
              "situs_city", "property_use_cd", "property_use_description", "market", "imprv_type", "yr_blt", "sqft_la"]
    rows, uses, seen = [], Counter(), set()
    for r in table_rows(WHATCOM_WA, fields, page=2000, geom=True):
        use = str(r.get("property_use_cd") or "").strip()
        desc = str(r.get("property_use_description") or "").upper()
        uses[f"{use} {desc}"] += 1
        kind = "single family" if use.startswith("11") else "condo" if use == "1410" else None  # not marine/storage/time-share
        num, value, size = str(r.get("situs_num") or "").strip(), dollars(r.get("market")), dollars(r.get("sqft_la"))
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("situs_street_prefix", "situs_street")).upper().split())
        pid = str(r.get("prop_id") or "")
        if not kind or not r.get("_pt") or not num.isdigit() or not street or value <= 0 or size < 300 or pid in seen:
            continue
        seen.add(pid)
        if r.get("situs_unit"):
            street += f" UNIT {str(r['situs_unit']).strip()}"
        rows.append({"COUNTY_PIN": str(r.get("geo_id") or pid), "ANUMBER": num, "ST_NAME": street,
                     "CTU_NAME": " ".join(str(r.get("situs_city") or "").split()).title(), "ZIP": "",
                     "CO_NAME": "Whatcom", "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size,
                     "YEAR_BUILT": dollars(r.get("yr_blt")) or None, "USECLASS1": "Residential", "DWELL_TYPE": kind,
                     "SALE_DATE": None, "SALE_VALUE": None, "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2026})
    for r, z in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
        r["ZIP"] = z
    print("  Whatcom uses:", uses.most_common(20))
    print(f"  Whatcom WA: {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Whatcom")))


STANDALONE["Whatcom WA"] = fetch_whatcom_wa


# ---- Skagit County WA (Mount Vernon, Anacortes, Burlington): the county's public tax parcel layer (geo.skagitcountywa.gov
# PortalServiceLayers/Tax_Parcels MapServer/0): total market value with land, living area, year built, land use, site
# address with city and ZIP, last sale with deed type, appraisal year. Owner columns are in the layer and never requested.
SKAGIT_WA = "https://geo.skagitcountywa.gov/server/rest/services/PortalServiceLayers/Tax_Parcels/MapServer/0"


def fetch_skagit_wa(out: Path) -> int:
    from collections import Counter
    fields = ["PARCELID", "SitusStNo", "SitusStName", "SitusCSZ", "Unit", "LandUse", "TotalMktValue", "ImprLandValue",
              "Acres", "SaleDate", "SalePrice", "SaleDeedType", "YearBuilt", "EffYearBuilt", "LivingArea", "AppraisalYear"]
    uses, deeds, years, rows, seen = Counter(), Counter(), Counter(), [], set()
    for r in table_rows(SKAGIT_WA, fields, geom=True):
        use = str(r.get("LandUse") or "").strip()
        uses[use[:40]] += 1
        code = (re.search(r"\d+", use) or [""])[0]
        kind = "single family" if code.startswith("11") else "condo" if code.startswith("14") else None
        pid = str(r.get("PARCELID") or "").strip()
        num, value, size = str(r.get("SitusStNo") or "").strip(), dollars(r.get("TotalMktValue")), dollars(r.get("LivingArea"))
        street = " ".join(str(r.get("SitusStName") or "").upper().split())
        if not kind or not r["_pt"] or not num.isdigit() or not street or value <= 0 or size < 300 or pid in seen:
            continue
        seen.add(pid)
        years[str(r.get("AppraisalYear") or "")] += 1
        m = re.match(r"\s*(.*?),?\s+WA\s+(\d{5})", str(r.get("SitusCSZ") or "").upper())
        deed = str(r.get("SaleDeedType") or "").strip().upper()
        deeds[deed] += 1
        d, price = any_date(r.get("SaleDate")), dollars(r.get("SalePrice"))
        sale = (d, price) if d and price > 1000 and ("W" in deed or deed in ("", "DEED")) else None
        row = co_row("Skagit", pid, num, street, str(r.get("Unit") or "").strip(), (m.group(1).title() if m else ""),
                     (m.group(2) if m else ""), kind, value, size, dollars(r.get("YearBuilt")), sale, r["_pt"], 2026,
                     dollars(r.get("ImprLandValue")), float(r.get("Acres") or 0) if kind == "single family" else 0)
        row["EFF_YEAR"] = eff_year(r.get("YearBuilt"), r.get("EffYearBuilt"))
        rows.append(row)
    for r, z in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
        r["ZIP"] = r["ZIP"] or z
    print(f"  Skagit uses {uses.most_common(15)}; deeds {deeds.most_common(8)}; appraisal years {years.most_common(3)}")
    print(f"  Skagit WA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Skagit")))


STANDALONE["Skagit WA"] = fetch_skagit_wa


# ---- Colorado. Counties reappraise every odd year (values as of June 30 of the even year before); the value on a
# 2026 tax bill is the 2025 reappraisal. Next notices: May 1, 2027.
def url_csv(url: str, want: list[str]):
    """Rows of a plain CSV file on the web, as dicts holding only the wanted columns."""
    import csv
    import io
    import tempfile
    tmp = tempfile.TemporaryFile()
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=1800) as r:
        while chunk := r.read(1 << 20):
            tmp.write(chunk)
    tmp.seek(0)
    rd = csv.reader(io.TextIOWrapper(tmp, encoding="utf-8-sig", errors="replace", newline=""))
    header = [h.strip() for h in next(rd)]
    keep = [(header.index(w), w) for w in want]
    for row in rd:
        yield {w: (row[i].strip() if i < len(row) else "") for i, w in keep}


# Larimer County (Fort Collins, Loveland): the Assessor's public data center files (storage.googleapis.com/lc-public/
# asr): account (site address, city, ZIP, account type), improvement (square feet above ground, year built, occupancy),
# value detail (actual value pieces per account, summed), sales (price, date; grantor/grantee never read). Map points
# from the county parcel map by parcel number. No sale qualification code: a sale counts only between half and twice
# the current value.
LARIMER_CO = "https://storage.googleapis.com/lc-public/asr/assessor-public-"
LARIMER_CO_PARCELS = "https://maps1.larimer.org/arcgis/rest/services/MapServices/Parcels/MapServer/3"


def fetch_larimer_co(out: Path) -> int:
    from collections import Counter
    acct = {r["ACCOUNTNO"]: r for r in url_csv(LARIMER_CO + "account.csv",
            ["PARCELNO", "ACCOUNTNO", "ACCTTYPE", "SITUSSTREETNO", "SITUSADDRESS", "SITUSUNIT", "SITUSCITY",
             "SITUSZIPCODE", "TAXYEAR", "LANDGROSSACRES"]) if r["ACCTTYPE"] == "Residential"}
    imp, n, occ = {}, Counter(), Counter()
    for r in url_csv(LARIMER_CO + "improvement.csv", ["ACCOUNTNO", "PROPERTYTYPE", "OCCDESCRIPTION", "SF",
                                                      "CONDOIMPSF", "BLTASYEARBUILT"]):
        if r["ACCOUNTNO"] not in acct or r["PROPERTYTYPE"] != "Residential":
            continue
        occ[r["OCCDESCRIPTION"]] += 1
        n[r["ACCOUNTNO"]] += 1
        imp[r["ACCOUNTNO"]] = r
    value, years, landv = Counter(), Counter(), Counter()
    for r in url_csv(LARIMER_CO + "value-detail.csv", ["ACCOUNTNO", "ACTUALVALUE", "TAXYEAR", "VALUETYPE"]):
        if r["ACCOUNTNO"] in imp:
            value[r["ACCOUNTNO"]] += dollars(r["ACTUALVALUE"])
            if r["VALUETYPE"].upper() == "LAND":
                landv[r["ACCOUNTNO"]] += dollars(r["ACTUALVALUE"])
            years[r["TAXYEAR"]] += 1
    sales = {}
    for r in url_csv(LARIMER_CO + "sales.csv", ["ACCOUNTNO", "SALEPRICE", "SALEDATE", "DEEDCODE"]):
        d, price = r["SALEDATE"][:10], dollars(r["SALEPRICE"])
        if r["ACCOUNTNO"] in imp and price >= 10000 and d > sales.get(r["ACCOUNTNO"], ("", 0))[0]:
            sales[r["ACCOUNTNO"]] = (d, price)
    where = {}
    for r in table_rows(LARIMER_CO_PARCELS, ["PARCELNUM"], oid="OBJECTID_1", page=1000, geom=True):
        if r.get("_pt"):
            where[str(r.get("PARCELNUM") or "").strip()] = r["_pt"]
    print(f"  Larimer CO: {len(acct)} residential accounts, {len(imp)} with a house, {len(where)} points, "
          f"years {years.most_common(3)}; occupancy {occ.most_common(15)}")
    rows = []
    for a, i in imp.items():
        r, v = acct[a], value[a]
        pt = where.get(r["PARCELNO"])
        o = i["OCCDESCRIPTION"].upper()
        kind = "condo" if "CONDO" in o or "TOWN" in o else "single family" if "SINGLE" in o or "RESIDENTIAL" in o else None
        size = dollars(i["SF"]) or dollars(i["CONDOIMPSF"])
        m = re.match(r"(\d+)\s+(.+)", " ".join(r["SITUSADDRESS"].upper().split()))
        if n[a] != 1 or not kind or not pt or v <= 0 or size < 300 or not m:
            continue
        street = m.group(2)
        if r["SITUSUNIT"] and r["SITUSUNIT"].upper() not in street:
            street += f" UNIT {r['SITUSUNIT'].upper()}"
        s = sales.get(a)
        sold = s and 0.5 * v <= s[1] <= 2 * v
        rows.append({"COUNTY_PIN": r["PARCELNO"] or a, "ANUMBER": m.group(1), "ST_NAME": street,
                     "CTU_NAME": r["SITUSCITY"].title(), "ZIP": r["SITUSZIPCODE"][:5], "CO_NAME": "Larimer",
                     "EMV_TOTAL": v, "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": dollars(i["BLTASYEARBUILT"]) or None,
                     "USECLASS1": "Residential", "DWELL_TYPE": kind, "SALE_DATE": s[0] if sold else None,
                     "SALE_VALUE": s[1] if sold else None, "LON": pt[0], "LAT": pt[1],
                     "VALUE_YEAR": dollars(r["TAXYEAR"]) or 2026, "EMV_LAND": landv[a],
                     "ACRES": float(r["LANDGROSSACRES"] or 0) if kind == "single family" else 0})
    print(f"  Larimer CO: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Larimer")))


STANDALONE["Larimer CO"] = fetch_larimer_co


# Denver: the city's July 2025 single-family parcel layer on ArcGIS Online (Parcels_BldgAreas_20250711, from the
# Assessor's parcel data): appraised total value (2025 reappraisal), above-ground area, year built, last sale, site
# address. Owner columns are in the layer and are never requested. Sales kept only between half and twice the value.
DENVER_CO = "https://services1.arcgis.com/zdB7qR0BtYrg0Xpl/arcgis/rest/services/Parcels_BldgAreas_20250711/FeatureServer/0"


def fetch_denver_co(out: Path) -> int:
    from collections import Counter
    rows, seen, classes = [], set(), Counter()
    for r in table_rows(DENVER_CO, ["SCHEDNUM", "SITUS_ADDRESS_LINE1", "SITUS_CITY", "SITUS_ZIP", "D_CLASS_CN",
                                    "APPRAISED_TOTAL_VALUE", "RES_ORIG_YEAR_BUILT", "RES_ABOVE_GRADE_AREA",
                                    "SALE_YEAR", "SALE_MONTHDAY", "SALE_PRICE", "TOT_UNITS", "APPRAISED_LAND_VALUE",
                                    "LAND_AREA"],
                        oid="OBJECTID_12_13_14", page=2000, geom=True):
        classes[str(r.get("D_CLASS_CN"))] += 1
        pin = str(r.get("SCHEDNUM") or "")
        value, size = dollars(r.get("APPRAISED_TOTAL_VALUE")), dollars(r.get("RES_ABOVE_GRADE_AREA"))
        m = re.match(r"(\d+)\s+(.+)", " ".join(str(r.get("SITUS_ADDRESS_LINE1") or "").upper().split()))
        if not m or not r.get("_pt") or value <= 0 or size < 300 or pin in seen or dollars(r.get("TOT_UNITS")) > 1:
            continue
        seen.add(pin)
        y, md, price = str(r.get("SALE_YEAR") or ""), str(r.get("SALE_MONTHDAY") or "").zfill(4), dollars(r.get("SALE_PRICE"))
        date = f"{y}-{md[:2]}-{md[2:]}" if len(y) == 4 and md.strip("0") else None
        sold = bool(date) and 0.5 * value <= price <= 2 * value
        rows.append({"COUNTY_PIN": pin, "ANUMBER": m.group(1), "ST_NAME": m.group(2),
                     "CTU_NAME": str(r.get("SITUS_CITY") or "Denver").title(), "ZIP": str(r.get("SITUS_ZIP") or "")[:5],
                     "CO_NAME": "Denver", "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size,
                     "YEAR_BUILT": dollars(r.get("RES_ORIG_YEAR_BUILT")) or None, "USECLASS1": "Residential",
                     "DWELL_TYPE": "single family", "SALE_DATE": date if sold else None,
                     "SALE_VALUE": price if sold else None, "LON": r["_pt"][0], "LAT": r["_pt"][1], "VALUE_YEAR": 2025,
                     "EMV_LAND": dollars(r.get("APPRAISED_LAND_VALUE")), "ACRES": float(r.get("LAND_AREA") or 0) / 43560})
    print("  Denver classes:", classes.most_common(10))
    print(f"  Denver CO: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Denver")))


STANDALONE["Denver CO"] = fetch_denver_co


# Boulder County: the Assessor's public data files (assessor.boco.solutions/ASR_PublicDataFiles): Buildings (finished
# square feet, year built, design), Values (actual value by tax year), Sales (qualified sales marked Q), Owner_Address
# (only the site address columns are read; owner and mailing columns never are), Account_Parcels (account to parcel).
# Map points from a public copy of the county parcel map on ArcGIS Online, by parcel number. No site ZIP: placed in
# Census ZIP areas.
BOULDER_CO = "https://assessor.boco.solutions/ASR_PublicDataFiles/"
BOULDER_CO_PARCELS = "https://services1.arcgis.com/tfadxs1lcUTXwr5u/arcgis/rest/services/Boulder_County_Parcels/FeatureServer/0"


def fetch_boulder_co(out: Path) -> int:
    from collections import Counter
    from datetime import datetime
    parcel = {r["strap"]: r["Parcelno"] for r in url_csv(BOULDER_CO + "Account_Parcels.csv", ["strap", "Parcelno"])
              if r["strap"].startswith("R")}
    bld, n, designs = {}, Counter(), Counter()
    for r in url_csv(BOULDER_CO + "Buildings.csv", ["strap", "designCodeDscr", "bldgClassDscr", "builtYear",
                                                     "TotalFinishedSF", "mainfloorSF", "UnitCount", "status_cd"]):
        if r["strap"] in parcel and r["status_cd"].startswith("A"):
            n[r["strap"]] += 1
            bld[r["strap"]] = r
            designs[r["bldgClassDscr"]] += 1
    value, years = {}, Counter()
    for r in url_csv(BOULDER_CO + "Values.csv", ["strap", "tax_yr", "totalActualVal", "LandAcutalVal"]):
        y = dollars(r["tax_yr"])
        if r["strap"] in bld and y >= value.get(r["strap"], (0, 0))[0]:
            value[r["strap"]] = (y, dollars(r["totalActualVal"]), dollars(r["LandAcutalVal"]))
    for v in value.values():
        years[v[0]] += 1
    sales = {}
    for r in url_csv(BOULDER_CO + "Sales.csv", ["strap", "Tdate", "sales_cd", "price"]):
        if r["strap"] not in bld or r["sales_cd"].strip() != "Q" or dollars(r["price"]) < 10000:
            continue
        try:
            d = datetime.strptime(r["Tdate"].split()[0], "%m/%d/%Y").strftime("%Y-%m-%d")
        except ValueError:
            continue
        if d > sales.get(r["strap"], ("", 0))[0]:
            sales[r["strap"]] = (d, dollars(r["price"]))
    addr = {}
    for r in url_csv(BOULDER_CO + "Owner_Address.csv", ["strap", "str_num", "str_pfx", "str", "str_sfx", "str_unit",
                                                         "city"]):
        if r["strap"] in bld and r["strap"] not in addr:
            addr[r["strap"]] = r
    where = {}
    for r in table_rows(BOULDER_CO_PARCELS, ["PARCEL_NO"], oid="FID", page=2000, geom=True):
        if r.get("_pt"):
            where[str(r.get("PARCEL_NO") or "").strip()] = r["_pt"]
    print(f"  Boulder CO: {len(bld)} buildings, {len(value)} valued, {len(sales)} sold, {len(addr)} addresses, "
          f"{len(where)} points; years {years.most_common(3)}; classes {designs.most_common(15)}")
    rows = []
    for k, b in bld.items():
        v, a, pt = value.get(k), addr.get(k), where.get(parcel[k])
        cls = b["bldgClassDscr"].upper()
        kind = "condo" if cls.startswith("CONDOS") else "single family" if cls.startswith("SINGLE FAM") else None
        size = dollars(b["TotalFinishedSF"]) or dollars(b["mainfloorSF"])
        num = a["str_num"].strip() if a else ""
        street = " ".join(" ".join([a["str_pfx"], a["str"], a["str_sfx"]]).upper().split()) if a else ""
        if n[k] != 1 or not kind or not v or v[1] <= 0 or not pt or size < 300 or not num.isdigit() or not street:
            continue
        if a["str_unit"].strip():
            street += f" UNIT {a['str_unit'].strip().upper()}"
        s = sales.get(k)
        sold = s and 0.5 * v[1] <= s[1] <= 2 * v[1]
        rows.append({"COUNTY_PIN": parcel[k], "ANUMBER": num, "ST_NAME": street, "CTU_NAME": a["city"].title(),
                     "ZIP": "", "CO_NAME": "Boulder", "EMV_TOTAL": v[1], "TOTAL_TAX": 0, "FIN_SQ_FT": size,
                     "YEAR_BUILT": dollars(b["builtYear"]) or None, "USECLASS1": "Residential", "DWELL_TYPE": kind,
                     "SALE_DATE": s[0] if sold else None, "SALE_VALUE": s[1] if sold else None,
                     "LON": pt[0], "LAT": pt[1], "VALUE_YEAR": v[0], "EMV_LAND": v[2]})
    for r, z in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
        r["ZIP"] = z
    print(f"  Boulder CO: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Boulder")))


STANDALONE["Boulder CO"] = fetch_boulder_co


def plain_rows(url: str):
    """Rows (lists) of a headerless text file on the web; tab, pipe or comma separated (whichever the first line uses)."""
    import csv
    import io
    import tempfile
    tmp = tempfile.TemporaryFile()
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=1800) as r:
        while chunk := r.read(1 << 20):
            tmp.write(chunk)
    tmp.seek(0)
    t = io.TextIOWrapper(tmp, encoding="latin-1", newline="")
    first = t.readline()
    delim = max(("\t", "|", ","), key=first.count)
    yield [c.strip() for c in next(csv.reader([first], delimiter=delim))]
    for row in csv.reader(t, delimiter=delim):
        yield [c.strip() for c in row]


def window_rows(url: str, fields: list[str], where: str = "1=1", oid: str = "OBJECTID", step: int = 1000, geom: bool = False):
    """Every row of an ArcGIS layer read in object-id windows (no ordering), for slow servers that time out on paged
    ordered queries."""
    import json as _json
    top = get_json(url + "/query", {"where": "1=1", "f": "json", "outStatistics": _json.dumps(
        [{"statisticType": "max", "onStatisticField": oid, "outStatisticFieldName": "m"}])})
    hi = int(top["features"][0]["attributes"]["m"])
    shape = {"returnGeometry": "true", "outSR": 4326, "geometryPrecision": 5, "maxAllowableOffset": 0.001} if geom \
        else {"returnGeometry": "false"}
    for lo in range(0, hi + 1, step):
        data = get_json(url + "/query", {"where": f"({where}) AND {oid} > {lo} AND {oid} <= {lo + step}",
                                         "outFields": ",".join(fields), "f": "json", **shape}, tries=6, timeout=300)
        for f in data.get("features", []):
            if geom:
                f["attributes"]["_pt"] = center(f.get("geometry"))
            yield f["attributes"]


def co_row(county, pin, num, street, unit, city, zipcode, kind, value, size, year, sale, pt, value_year, land=0, acres=0):
    if unit and unit.upper() not in street:
        street += f" UNIT {unit.upper()}"
    sold = bool(sale) and 0.5 * value <= sale[1] <= 2 * value
    return {"COUNTY_PIN": pin, "ANUMBER": num, "ST_NAME": street, "CTU_NAME": city, "ZIP": (zipcode or "")[:5],
            "CO_NAME": county, "EMV_TOTAL": value, "TOTAL_TAX": 0, "FIN_SQ_FT": size, "YEAR_BUILT": year or None,
            "USECLASS1": "Residential", "DWELL_TYPE": kind, "SALE_DATE": sale[0] if sold else None,
            "SALE_VALUE": sale[1] if sold else None, "LON": pt[0], "LAT": pt[1], "VALUE_YEAR": value_year,
            "EMV_LAND": land, "ACRES": acres}


def one_account_sales(items) -> dict:
    """Newest sale per account from (account, receipt, date, price) rows, leaving out deeds that cover more than one
    account (bulk sales) and prices under $10,000."""
    from collections import defaultdict
    by_rec = defaultdict(set)
    items = list(items)
    for a, rec, d, p in items:
        if rec:
            by_rec[rec].add(a)
    best = {}
    for a, rec, d, p in items:
        if p >= 10000 and d and (not rec or len(by_rec[rec]) == 1) and d > best.get(a, ("", 0))[0]:
            best[a] = (d, p)
    return best


# Douglas County (Castle Rock, Highlands Ranch, Parker): the Assessor's data download text files (apps.douglasco.gov/
# realware/datadownloads, headerless, columns in the order the download page lists): Property_Location (site address),
# Property_Values (actual value pieces per account, summed), Property_Improvements (built-as, square feet, year),
# Property_Sales (date, price, deed type; grantor/grantee columns are never read). Map points from the county's parcel
# layer (Parcels_A_view, LATITUDE/LONGITUDE by account). No sale qualification code: one-account deeds between half
# and twice the value only.
DOUGLAS_CO = "https://apps.douglasco.gov/realware/datadownloads/Property_"
DOUGLAS_CO_PARCELS = "https://services.arcgis.com/seTexOicoRXDvRsJ/arcgis/rest/services/Parcels_A_view/FeatureServer/0"


def fetch_douglas_co(out: Path) -> int:
    from collections import Counter
    loc = {}
    for r in plain_rows(DOUGLAS_CO + "Location.txt"):
        if len(r) > 9 and r[0].startswith("R"):
            loc[r[0]] = r
    imp, n, types, built = {}, Counter(), Counter(), Counter()
    for r in plain_rows(DOUGLAS_CO + "Improvements.txt"):
        if len(r) < 27 or r[0] not in loc:
            continue
        types[r[7]] += 1
        if not any(w in r[7].upper() for w in ("RESID", "CONDO", "TOWN")):
            continue
        built[r[5]] += 1
        n[r[0]] += 1
        imp[r[0]] = r
    value, landv = Counter(), Counter()
    for r in plain_rows(DOUGLAS_CO + "Values.txt"):
        if len(r) > 1 and r[0] in imp:
            value[r[0]] += dollars(r[1])
            # Colorado valuation classes: 11xx = residential land, 12xx = residential improvements.
            if len(r) > 3 and r[3].startswith("11"):
                landv[r[0]] += dollars(r[1])
    sales = one_account_sales((r[0], r[8] if len(r) > 8 else "", r[1][:10], dollars(r[2]))
                              for r in plain_rows(DOUGLAS_CO + "Sales.txt") if len(r) > 3 and r[0] in imp)
    where = {}
    lots = {}
    for r in table_rows(DOUGLAS_CO_PARCELS, ["ACCOUNT_NO", "LATITUDE", "LONGITUDE", "TOTAL_NET_ACRES", "CALC_AREA"],
                        where="ACCOUNT_NO LIKE 'R%'", page=2000):
        if r.get("LATITUDE") and r.get("LONGITUDE"):
            where[str(r["ACCOUNT_NO"]).strip()] = (float(r["LONGITUDE"]), float(r["LATITUDE"]))
            lots[str(r["ACCOUNT_NO"]).strip()] = float(r.get("TOTAL_NET_ACRES") or 0) or float(r.get("CALC_AREA") or 0)
    print(f"  Douglas CO: {len(loc)} R accounts, {len(imp)} with a house, {len(where)} points; "
          f"types {types.most_common(10)}; built as {built.most_common(25)}")
    rows = []
    for a, i in imp.items():
        l, v, pt = loc[a], value[a], where.get(a)
        b = i[5].upper()
        kind = "condo" if "CONDO" in b or "TOWN" in b or "ROW" in b or "CONDO" in i[7].upper() or "TOWN" in i[7].upper() \
            else "single family"
        if "MOBILE" in b or "MOBILE" in i[7].upper():
            continue
        size, num = dollars(i[18]), l[3]
        street = " ".join(x for x in (l[4], l[5], l[6]) if x).upper()
        if n[a] != 1 or not pt or v <= 0 or size < 300 or not num.isdigit() or not street:
            continue
        rows.append(co_row("Douglas", l[2] or a, num, street, l[7], l[9].title(), l[8], kind, v, size,
                           dollars(i[26]), sales.get(a), pt, 2026, landv[a],
                           lots.get(a, 0) if kind == "single family" else 0))
    print(f"  Douglas CO: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Douglas")))


STANDALONE["Douglas CO"] = fetch_douglas_co


# Adams County (Thornton, Westminster, Brighton, Commerce City): the county's open data layers (services3.arcgis.com/
# 4PNQOtAivErR7nbT): Property_Values (account type, actual total value), Property_Improvements (built-as, property
# type, square feet, year built), Property_Sales (receipt, deed type, date, price; grantor/grantee never requested) and
# Parcels (site address, city, ZIP, shape). Owner columns are never requested. No sale qualification code: one-account
# deeds between half and twice the value only.
ADAMS_CO = "https://services3.arcgis.com/4PNQOtAivErR7nbT/arcgis/rest/services/"


def fetch_adams_co(out: Path) -> int:
    from collections import Counter
    vals = {}
    for r in table_rows(ADAMS_CO + "Property_Values/FeatureServer/0", ["ACCOUNTNO", "PARCELNB", "ACCTTYPE", "ACTTOTALVAL", "ACTLANDVAL",
                                                                  "LOTSIZE", "LOTMEASURE"],
                        where="ACCTTYPE = 'Residential'"):
        lot = float(r.get("LOTSIZE") or 0)
        acres = lot if str(r.get("LOTMEASURE") or "").upper().startswith("AC") else lot / 43560
        vals[r["ACCOUNTNO"]] = (str(r.get("PARCELNB") or ""), dollars(r.get("ACTTOTALVAL")), dollars(r.get("ACTLANDVAL")), acres)
    imp, n, built = {}, Counter(), Counter()
    for r in table_rows(ADAMS_CO + "Property_Improvements/FeatureServer/0",
                        ["accountno", "bltasdesc", "proptype", "yrblt", "sf"], where="proptype = 'Residential'"):
        a = r.get("accountno")
        if a in vals:
            built[str(r.get("bltasdesc"))] += 1
            n[a] += 1
            imp[a] = r
    sales = one_account_sales((r.get("accountno"), str(r.get("recptno") or ""), (epoch_date(r.get("saledt")) or ""),
                               dollars(r.get("salep")))
                              for r in table_rows(ADAMS_CO + "Property_Sales/FeatureServer/0",
                                                  ["accountno", "recptno", "saledt", "salep"], where="salep >= 10000")
                              if r.get("accountno") in imp)
    parcel = {}
    for r in table_rows(ADAMS_CO + "Parcels/FeatureServer/0", ["PARCELNB", "STREETNO", "STREETDIR", "STREETNAME",
                                                             "STREETSUF", "STREETPOSTDIR", "STREETALP", "LOCCITY", "LOCZIP"],
                        page=1000, geom=True):
        if r.get("_pt"):
            parcel[str(r.get("PARCELNB") or "")] = r
    print(f"  Adams CO: {len(vals)} residential accounts, {len(imp)} with a house, {len(parcel)} parcels; "
          f"built as {built.most_common(25)}")
    rows = []
    for a, i in imp.items():
        pin, v, land, acres = vals[a]
        p = parcel.get(pin)
        b = str(i.get("bltasdesc") or "").upper()
        if n[a] != 1 or not p or v <= 0 or "MOBILE" in b or "MANUF" in b:
            continue
        kind = "condo" if "CONDO" in b or "TOWN" in b or "ROW" in b else "single family"
        num = str(p.get("STREETNO") or "").strip()
        street = " ".join(str(p.get(k) or "").strip() for k in ("STREETDIR", "STREETNAME", "STREETSUF", "STREETPOSTDIR")).upper()
        street = " ".join(street.split())
        size = dollars(i.get("sf"))
        if not num.isdigit() or not street or size < 300:
            continue
        city = str(p.get("LOCCITY") or "").strip().title() or "Adams County"
        rows.append(co_row("Adams", pin, num, street, str(p.get("STREETALP") or "").strip(), city,
                           str(p.get("LOCZIP") or "").strip(), kind, v, size, dollars(i.get("yrblt")), sales.get(a),
                           p["_pt"], 2026, land, acres))
    missing = [r for r in rows if not r["ZIP"]]
    for r, z in zip(missing, zips_at([(r["LON"], r["LAT"]) for r in missing])):
        r["ZIP"] = z
    print(f"  Adams CO: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale, {len(missing)} ZIPs from map")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Adams")))


STANDALONE["Adams CO"] = fetch_adams_co


# Weld County (Greeley, Windsor, Evans): the Assessor's "All Data (CSV)" zip: AcctCurrentInvntry (account type, number
# of buildings, built-as, residential square feet, year built, site address, tax year), Ownership (land and
# improvement actual values only; name and mailing columns are never read), Sales (receipt, date, price, deed type;
# grantor/grantee never read). Map points from the county parcel layer (Parcels_open_data latitude/longitude) by
# parcel number. No sale qualification code:
# one-account deeds between half and twice the value only.
WELD_CO = "https://www.weld.gov/Government/Departments/Assessor/Data-Download/All-Data-CSV"
WELD_CO_PARCELS = "https://services.arcgis.com/ewjSqmSyHJnkfBLL/arcgis/rest/services/Parcels_open_data/FeatureServer/0"


def fetch_weld_co(out: Path) -> int:
    from collections import Counter
    z = open_zip(WELD_CO)
    inv, built = {}, Counter()
    for r in zip_csv(z, "AcctCurrentInvntry.csv", ["ACCOUNTNO", "PARCELNB", "ACCTTYPE", "BLDGS", "PROPTYPE", "BLTASID",
                                                   "YRBLT", "RESIDENTIALSF", "STREETNO", "STREETALP", "STREETDIR",
                                                   "STREETSUF", "STREETNAME", "LOCZIP", "LOCCITY", "TAXYEAR"]):
        if r["ACCOUNTNO"].startswith("R") and r["ACCTTYPE"] == "Residential":
            built[(r["PROPTYPE"], r["BLTASID"])] += 1
            inv[r["ACCOUNTNO"]] = r
    value, landv = {}, {}
    for r in zip_csv(z, "Ownership.csv", ["ACCOUNTNO", "LANDACT", "IMPACT"]):
        if r["ACCOUNTNO"] in inv and r["ACCOUNTNO"] not in value:
            value[r["ACCOUNTNO"]] = dollars(r["LANDACT"]) + dollars(r["IMPACT"])
            landv[r["ACCOUNTNO"]] = dollars(r["LANDACT"])
    sales = one_account_sales((r["ACCOUNTNO"], r["RECPTNO"], r["SALEDT"][:10], dollars(r["SALEP"]))
                              for r in zip_csv(z, "Sales.csv", ["ACCOUNTNO", "RECPTNO", "SALEP", "SALEDT", "IMPVAC"])
                              if r["ACCOUNTNO"] in inv and r["IMPVAC"] != "Vacant")
    where = {}
    lots = {}
    for r in table_rows(WELD_CO_PARCELS, ["PARCEL", "latitude", "longitude", "GIS_Acres"]):
        if r.get("latitude") and r.get("longitude"):
            where[str(r.get("PARCEL") or "").strip()] = (float(r["longitude"]), float(r["latitude"]))
            lots[str(r.get("PARCEL") or "").strip()] = float(r.get("GIS_Acres") or 0)
    print(f"  Weld CO: {len(inv)} residential accounts, {len(where)} points; built as {built.most_common(30)}")
    rows = []
    for a, r in inv.items():
        b, p = r["BLTASID"].upper(), r["PROPTYPE"].upper()
        if p not in ("RESIDENTIAL", "CONDO", "TOWNHOUSE") or "MOBILE" in b or "MNFCTRD" in b or "GARAGE" in b \
                or "PERMIT" in b or dollars(r["BLDGS"]) != 1:
            continue
        kind = "condo" if "CONDO" in p or "CONDO" in b or "TOWN" in b or "ROW" in b else "single family"
        v, size, pt, num = value.get(a, 0), dollars(r["RESIDENTIALSF"]), where.get(r["PARCELNB"]), r["STREETNO"]
        street = " ".join(x for x in (r["STREETDIR"], r["STREETNAME"], r["STREETSUF"]) if x).upper()
        if not pt or v <= 0 or size < 300 or not num.isdigit() or not street:
            continue
        city = r["LOCCITY"].title()
        rows.append(co_row("Weld", r["PARCELNB"] or a, num, street, r["STREETALP"], "Weld County" if city in ("Weld", "") else city,
                           r["LOCZIP"], kind, v, size, dollars(r["YRBLT"]), sales.get(a), pt, dollars(r["TAXYEAR"]) or 2026,
                           landv.get(a, 0), lots.get(r["PARCELNB"], 0) if kind == "single family" else 0))
    missing = [r for r in rows if not r["ZIP"]]
    for r, zc in zip(missing, zips_at([(r["LON"], r["LAT"]) for r in missing])):
        r["ZIP"] = zc
    print(f"  Weld CO: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale, {len(missing)} ZIPs from map")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Weld")))


STANDALONE["Weld CO"] = fetch_weld_co


# El Paso County (Colorado Springs): the Pikes Peak Area Council of Governments' 2025 parcel layer (PPACG_Parcels,
# built from the Assessor's parcel data): land use, building square feet, year built, property value (2025
# reappraisal), site address, city, ZIP. The Assessor's own files refuse automated downloads. No sales.
ELPASO_CO = "https://services1.arcgis.com/0plDVQODvYjBRQXP/arcgis/rest/services/PPACG_Parcels/FeatureServer/0"


def fetch_elpaso_co(out: Path, county: str = "El Paso") -> int:
    rows, seen = [], set()
    for r in table_rows(ELPASO_CO, ["Parcel_ID", "LU_Dscrptn", "NumHU", "BldSqFt", "BldConstYr", "PropValue", "StAddress",
                                    "City", "ZIP", "In_County", "Area_acres"],
                        where="LU_Dscrptn IN ('10 Single Family Housing', '12 Single Family w/ADU') AND In_County = '" + county + " County'",
                        page=2000, geom=True):
        pin = str(r.get("Parcel_ID") or "")
        value, size = dollars(r.get("PropValue")), dollars(r.get("BldSqFt"))
        m = re.match(r"(\d+)\s+(.+)", " ".join(str(r.get("StAddress") or "").upper().split()))
        if not m or not r.get("_pt") or value <= 0 or size < 300 or pin in seen:
            continue
        seen.add(pin)
        city = str(r.get("City") or "").strip()
        city = f"{county} County" if city in ("", "Unincorporated") else city
        rows.append(co_row(county, pin, m.group(1), m.group(2), "", city, str(r.get("ZIP") or ""), "single family",
                           value, size, dollars(r.get("BldConstYr")), None, r["_pt"], 2026, 0,
                           float(r.get("Area_acres") or 0)))
    print(f"  {county} CO: {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, county)))


STANDALONE["El Paso CO"] = fetch_elpaso_co
STANDALONE["Teller CO"] = lambda out: fetch_elpaso_co(out, "Teller")  # Woodland Park, Cripple Creek: same regional layer


# Jefferson County (Lakewood, Arvada, Westminster, Golden): the county's own parcel layer (gisportal.jeffco.us
# Parcel/FeatureServer/20): structure type and use, gross living area, year built, number of buildings, total actual
# value (2025 reappraisal), last sale with the Assessor's qualification code (QualifiedSale), site address, city, ZIP.
# Owner and mailing columns are never requested. (A 2017 copy on ArcGIS Online, Jeffco_Parcels, is stale: not used.)
JEFFERSON_CO = "https://gisportal.jeffco.us/server2/rest/services/Parcel/FeatureServer/20"


def fetch_jefferson_co(out: Path) -> int:
    from collections import Counter
    rows, seen, kinds = [], set(), Counter()
    for r in table_rows(JEFFERSON_CO, ["PIN", "PRPSTRNUM", "PRPSTRDIR", "PRPSTRNAM", "PRPSTRTYP", "PRPSTRSFX", "PRPSTRUNT",
                                       "PRPCTYNAM", "PRPZIP5", "STTSTRC", "STTTYPUSE", "STTYRBLT", "STTGRSAREA", "STTNBRBLDG",
                                       "STTNBRUNT", "STTSTRC2", "SLSDT", "SLSAMT", "SLSCD", "TOTACTVAL", "TOTACTLNDV", "TOTACR"],
                        where="STTGRSAREA > 0", page=2000, geom=True):
        st = str(r.get("STTSTRC") or "")
        kinds[st] += 1
        u = st.upper()
        kind = {"SINGLE FAMILY": "single family", "SINGLE FAMILY ROWHOUSE": "condo", "TOWNHOMES": "condo",
                "CONDO, RES: ATTACHED": "condo"}.get(u)
        pin = str(r.get("PIN") or "")
        value, size = dollars(r.get("TOTACTVAL")), dollars(r.get("STTGRSAREA"))
        num = str(r.get("PRPSTRNUM") or "").lstrip("0")
        street = " ".join(str(r.get(k) or "").strip() for k in ("PRPSTRDIR", "PRPSTRNAM", "PRPSTRTYP", "PRPSTRSFX")).upper()
        street = " ".join(street.split())
        if not kind or r.get("STTSTRC2") or dollars(r.get("STTNBRBLDG")) > 1 or not r.get("_pt") or value <= 0 \
                or size < 300 or not num.isdigit() or not street or pin in seen:
            continue
        seen.add(pin)
        d = str(r.get("SLSDT") or "")
        date = f"{d[4:]}-{d[:2]}-{d[2:4]}" if len(d) == 8 and d.isdigit() else ""
        sale = (date, dollars(r.get("SLSAMT"))) if date and r.get("SLSCD") == "QualifiedSale" else None
        rows.append(co_row("Jefferson", pin, num, street, str(r.get("PRPSTRUNT") or "").strip(),
                           str(r.get("PRPCTYNAM") or "").strip().title() or "Jefferson County", str(r.get("PRPZIP5") or ""),
                           kind, value, size, dollars(r.get("STTYRBLT")), sale, r["_pt"], 2026,
                           dollars(r.get("TOTACTLNDV")), float(r.get("TOTACR") or 0) if kind == "single family" else 0))
    print("  Jefferson structures:", kinds.most_common(15))
    print(f"  Jefferson CO: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Jefferson")))


STANDALONE["Jefferson CO"] = fetch_jefferson_co


# Arapahoe County (Aurora, Centennial, Littleton, Englewood): the Assessor's CAMA map layer (CustomCAMA_WM/MapServer/0:
# DOR code, building style, heated area, year built, market value, last sale with Q for qualified, parcel inside point)
# joined by parcel id to the county open data parcel layer for the site address, city and ZIP. Owner columns are never
# requested. DOR 1212 = single family, 1230 = condominium.
ARAPAHOE_CO = "https://gis.arapahoegov.com/arcgis/rest/services/CustomCAMA_WM/MapServer/0"
ARAPAHOE_CO_SITUS = "https://gis.arapahoegov.com/arcgis/rest/services/OpenDataService/FeatureServer/0"


# The situs layer runs some town names together or misspells them. "Denver" there is a Denver mailing address outside
# the City and County of Denver, so those homes are listed under the county.
ARAPAHOE_CITY_FIX = {"CHERRYHILLSVILLAGE": "Cherry Hills Village", "GREENWOODVILLAGE": "Greenwood Village",
                     "COLUMBINEVALLEY": "Columbine Valley", "DEERTRAIL": "Deer Trail", "AUROERA": "Aurora",
                     "DENVER": "Arapahoe County", "": "Arapahoe County"}


def arapahoe_city(text) -> str:
    key = " ".join(str(text or "").upper().split())
    return ARAPAHOE_CITY_FIX.get(key.replace(" ", ""), ARAPAHOE_CITY_FIX.get(key, key.title()))


def fetch_arapahoe_co(out: Path) -> int:
    situs = {}
    for r in window_rows(ARAPAHOE_CO_SITUS, ["PARCEL_ID", "Addr_NUM", "Pre_Dir", "Street", "St_Type", "Post_Dir", "Unit",
                                            "City", "Zip"], where="Addr_NUM <> '0'"):
        situs[str(r.get("PARCEL_ID") or "")] = r
    rows, seen = [], set()
    for r in window_rows(ARAPAHOE_CO, ["PARCEL_ID", "DOR_Code", "Bld_Style", "Heated_Area", "Yr_Built", "Market_Val",
                                      "Sale_Date", "Sale_Price", "QorU", "INSIDE_X", "INSIDE_Y", "Land_Val", "GIS_AREA2"],
                        where="DOR_Code IN ('1212', '1230')"):
        pin = str(r.get("PARCEL_ID") or "")
        s = situs.get(pin)
        value, size = dollars(r.get("Market_Val")), dollars(r.get("Heated_Area"))
        if not s or pin in seen or value <= 0 or size < 300 or not r.get("INSIDE_X"):
            continue
        num = str(s.get("Addr_NUM") or "").strip()
        street = " ".join(" ".join(str(s.get(k) or "").strip() for k in ("Pre_Dir", "Street", "St_Type", "Post_Dir")).upper().split())
        if not num.isdigit() or not street:
            continue
        seen.add(pin)
        d = epoch_date(r.get("Sale_Date"))
        sale = (d, dollars(r.get("Sale_Price"))) if d and r.get("QorU") == "Q" else None
        kind = "condo" if r.get("DOR_Code") == "1230" else "single family"
        rows.append(co_row("Arapahoe", pin, num, street, str(s.get("Unit") or "").strip(),
                           arapahoe_city(s.get("City")), str(s.get("Zip") or ""), kind,
                           value, size, dollars(r.get("Yr_Built")), sale,
                           (float(r["INSIDE_X"]), float(r["INSIDE_Y"])), 2026, dollars(r.get("Land_Val")),
                           float(r.get("GIS_AREA2") or 0) / 43560 if kind == "single family" else 0))
    print(f"  Arapahoe CO: {len(situs)} addressed parcels; {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Arapahoe")))


STANDALONE["Arapahoe CO"] = fetch_arapahoe_co


# Mesa County (Grand Junction, Fruita, Palisade): the county's open data tax parcel layer (Open_Data/FeatureServer/55):
# building use (DOR 1212 single family, 1230 condominium), heated square feet, year built, number of buildings, current
# total value, site address, last sale with the Assessor's qualification code (Q...) and parcel count. Owner, mailing,
# grantor and grantee columns are never requested.
MESA_CO = "https://mcgis.mesacounty.us/arcgis/rest/services/maps/Open_Data/FeatureServer/55"


def fetch_mesa_co(out: Path) -> int:
    rows, seen = [], set()
    for r in table_rows(MESA_CO, ["ACCOUNTNO", "BLDGUSE", "TOTHTSQF", "AYB1ST", "TOTNOBLDGS", "TOTVALCUR", "STRNUMBER",
                                  "STRDIR", "STRNAME", "STRMODE", "STRUNIT", "SITUS_CITY", "SITUS_ZIP", "SPRICE", "SDATE",
                                  "SQUAL", "SCOUNT", "LNDVALCUR", "Acres"],
                        where="BLDGUSE IN ('1212', '1230')", page=2000, geom=True):
        pin = str(r.get("ACCOUNTNO") or "")
        value, size = dollars(r.get("TOTVALCUR")), dollars(r.get("TOTHTSQF"))
        num = str(r.get("STRNUMBER") or "").strip()
        street = " ".join(" ".join(str(r.get(k) or "").strip() for k in ("STRDIR", "STRNAME", "STRMODE")).upper().split())
        if pin in seen or not r.get("_pt") or value <= 0 or size < 300 or not num.isdigit() or not street \
                or dollars(r.get("TOTNOBLDGS")) > 1:
            continue
        seen.add(pin)
        d = any_date(r.get("SDATE"))
        q = str(r.get("SQUAL") or "")
        sale = (d, dollars(r.get("SPRICE"))) if d and q.startswith("Q") and q != "QV" and dollars(r.get("SCOUNT")) <= 1 else None
        kind = "condo" if r.get("BLDGUSE") == "1230" else "single family"
        rows.append(co_row("Mesa", pin, num, street, str(r.get("STRUNIT") or "").strip(),
                           str(r.get("SITUS_CITY") or "").strip().title() or "Mesa County", str(r.get("SITUS_ZIP") or ""),
                           kind, value, size, dollars(r.get("AYB1ST")), sale, r["_pt"], 2026, dollars(r.get("LNDVALCUR")),
                           float(r.get("Acres") or 0) if kind == "single family" else 0))
    print(f"  Mesa CO: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Mesa")))


STANDALONE["Mesa CO"] = fetch_mesa_co


# La Plata County (Durango, Bayfield, Ignacio): the county's CityView parcel layer (gis.laplata.co.us JS_website/
# CityViewGIS/MapServer/0): actual land and improvement values (2025 reappraisal), improvement square feet, year built,
# building code (DOR 1212 single family, 1230 condominium), site address, city and ZIP, and the last sale price and date.
# No sale qualification code: warranty deeds only, and co_row keeps a sale only at 0.5x to 2x the value. Owner, mailing and legal columns are
# never requested.
LAPLATA_CO = "https://gis.laplata.co.us/arcgis/rest/services/JS_website/CityViewGIS/MapServer/0"


def fetch_laplata_co(out: Path) -> int:
    rows, seen = [], set()
    for r in table_rows(LAPLATA_CO, ["APN", "STREET_NO", "STREET_DIR", "STREET_NM", "STREETSUF", "UNIT_NO", "SITE_CITY",
                                     "SITE_ZIP", "YR_BLT", "IMPSQFT", "LANDACT", "IMPACT", "BUILDING_CODE", "SALEDT",
                                     "SALEP", "DEEDTYPE", "ACRES"],
                        where="BUILDING_CODE IN ('1212', '1230') AND IMPSQFT > 0", oid="OBJECTID", page=2000, geom=True):
        pin = str(r.get("APN") or "").strip()
        num = str(r.get("STREET_NO") or "").strip()
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("STREET_DIR", "STREET_NM", "STREETSUF")).upper().split())
        land, value, size = dollars(r.get("LANDACT")), dollars(r.get("LANDACT")) + dollars(r.get("IMPACT")), \
            dollars(r.get("IMPSQFT"))
        if not pin or pin in seen or not num.isdigit() or not int(num) or not street or not r.get("_pt") \
                or value <= 0 or size < 300:
            continue
        seen.add(pin)
        d = epoch_date(r.get("SALEDT"))
        deed = str(r.get("DEEDTYPE") or "").upper()
        sale = (d, dollars(r.get("SALEP"))) if d and deed.endswith("WD") and dollars(r.get("SALEP")) >= 10000 else None
        kind = "condo" if str(r.get("BUILDING_CODE")) == "1230" else "single family"
        rows.append(co_row("La Plata", pin, str(int(num)), street, str(r.get("UNIT_NO") or "").strip(),
                           str(r.get("SITE_CITY") or "").strip().title() or "La Plata County",
                           str(r.get("SITE_ZIP") or "").strip(), kind, value, size, dollars(r.get("YR_BLT")), sale,
                           r["_pt"], 2026, land if 0 < land < value else 0,
                           float(r.get("ACRES") or 0) if kind == "single family" else 0))
    print(f"  La Plata CO: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "La Plata")))


STANDALONE["La Plata CO"] = fetch_laplata_co


# Bannock County, Idaho (Pocatello, Chubbuck): the county's public parcel layer (maps.bannockcounty.us Parcels_Public/
# MapServer/0) carries the current market value (land and improvements), the current year's tax charge, year built and
# floor areas (first, second and third floor; BAS_SQFT is the basement and is not counted). The situs address holds the
# city and ZIP ("450 SWANSON LOOP, POCATELLO, ID 83202"); the City/Zip5 columns are the owner's mailing address and are
# never requested, nor are the owner, deed or legal columns. Idaho does not disclose sale prices: no sales. Parcels with
# a house record (FIRST_SQFT > 0) are homes; the layer has no use code, so parcels over 10 acres are left out.
BANNOCK_ID = "https://maps.bannockcounty.us/server/rest/services/Parcels_Public/MapServer/0"


def fetch_bannock_id(out: Path) -> int:
    rows, seen = [], set()
    for r in table_rows(BANNOCK_ID, ["PARCEL_NO", "YEAR_BUILT", "FIRST_SQFT", "SECOND_SQF", "THIRD_SQFT", "SitusAddress",
                                     "CurMktValueLand", "CurMktValue", "TaxChargeCurrentYear", "GIS_ACRES"],
                        where="FIRST_SQFT > 0 AND CurMktValue > 0", oid="OBJECTID", page=2000, geom=True):
        pin = str(r.get("PARCEL_NO") or "").strip()
        m = re.match(r"^\s*(\d+)\s+([^,]+?)\s*,\s*([^,]+?)\s*,\s*ID\s*(\d{5})?", str(r.get("SitusAddress") or "").upper())
        value, land = dollars(r.get("CurMktValue")), dollars(r.get("CurMktValueLand"))
        size = sum(dollars(r.get(k)) for k in ("FIRST_SQFT", "SECOND_SQF", "THIRD_SQFT"))
        acres = float(r.get("GIS_ACRES") or 0)
        if not pin or pin in seen or not m or not int(m.group(1)) or not r.get("_pt") or value <= 0 or size < 300 \
                or acres > 10:
            continue
        seen.add(pin)
        city = {"Mcammon": "McCammon", "Mccammon": "McCammon"}.get(m.group(3).title(), m.group(3).title())
        row = co_row("Bannock", pin, str(int(m.group(1))), " ".join(m.group(2).split()), "", city,
                     m.group(4) or "", "single family", value, size, dollars(r.get("YEAR_BUILT")), None, r["_pt"], 2026,
                     land if 0 < land < value else 0, acres)
        row["TOTAL_TAX"] = round(float(r.get("TaxChargeCurrentYear") or 0))
        rows.append(row)
    print(f"  Bannock ID: {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Bannock")))


STANDALONE["Bannock ID"] = fetch_bannock_id


# Kenosha County, Wisconsin: the county's public portal service (mapping.kenoshacountywi.gov SpecialAppData/PortalData/
# MapServer): 0 parcels (site address parts, municipality, 2026 land/total assessed value, shape), 2 assessments (class
# slots with land/improvement values, assessment year), 3 buildings (residential type, year built, total finished area).
# Owner, mailing and legal columns are never requested. Wisconsin municipalities assess at different levels of full value,
# so each municipality's 2026 assessments are scaled to full value: ratio = its 2026 real estate assessed total (sum of
# TotalAssessed in the assessments table; the table's class codes are empty) / its 2026 real estate equalized total from the
# Wisconsin DOR's Statement of Equalized Values for Kenosha County (dated 10/12/2026). The portal's sales table holds only the prior week: no sales.
KENOSHA_WI = "https://mapping.kenoshacountywi.gov/server/rest/services/SpecialAppData/PortalData/MapServer"
KENOSHA_EQ_RE_2026 = {"TOWN OF BRIGHTON": 364835900, "TOWN OF PARIS": 405919500, "TOWN OF RANDALL": 1018595300,
                      "TOWN OF SOMERS": 137344800, "TOWN OF WHEATLAND": 682114900, "VILLAGE OF BRISTOL": 1579147500,
                      "VILLAGE OF GENOA CITY": 540100, "VILLAGE OF PADDOCK LAKE": 541669400,
                      "VILLAGE OF PLEASANT PRAIRIE": 6764878200, "VILLAGE OF SALEM LAKES": 2576337800,
                      "VILLAGE OF SOMERS": 1897258000, "VILLAGE OF TWIN LAKES": 1770145500, "CITY OF KENOSHA": 13397436600}


def kenosha_place(muni: str) -> str:
    m = " ".join(str(muni or "").split()).title()
    for pre in ("City Of ", "Village Of ", "Town Of "):
        if m.startswith(pre):
            return m[len(pre):] + (" (town)" if pre == "Town Of " and m[len(pre):] == "Somers" else "")
    return m or "Kenosha County"


def fetch_kenosha_wi(out: Path) -> int:
    from collections import defaultdict
    assessed = defaultdict(int)
    newest = {}
    for r in table_rows(KENOSHA_WI + "/2", ["ParcelNumber", "MunicipalityDescription", "AssessmentYear", "TotalAssessed"]):
        pin, yr = r.get("ParcelNumber"), int(r.get("AssessmentYear") or 0)
        if pin and yr >= newest.get(pin, (0,))[0]:
            newest[pin] = (yr, " ".join(str(r.get("MunicipalityDescription") or "").upper().split()),
                           dollars(r.get("TotalAssessed")))
    for yr, muni, v in newest.values():
        if yr == 2026:
            assessed[muni] += v
    ratio = {m: assessed[m] / eq for m, eq in KENOSHA_EQ_RE_2026.items() if eq >= 50_000_000 and assessed[m] > 0}
    print("  Kenosha WI assessment ratios:", {m: round(v, 3) for m, v in sorted(ratio.items())})
    houses = defaultdict(list)
    for r in table_rows(KENOSHA_WI + "/3", ["ParcelNumber", "AssessmentYear", "BuildingNumber", "ResidentialType",
                                            "BuildingStyle", "YearBuilt", "TotalArea"]):
        houses[r.get("ParcelNumber")].append(r)
    for pin, blds in houses.items():  # the table keeps a record per assessment year: use each parcel's newest year,
        top = max(int(b.get("AssessmentYear") or 0) for b in blds)  # one row per building number
        houses[pin] = list({b.get("BuildingNumber"): b for b in blds if int(b.get("AssessmentYear") or 0) == top}.values())
    rows, seen = [], set()
    for r in table_rows(KENOSHA_WI + "/0", ["ParcelNum", "MunicipalityDescription", "PropHouseNumber", "PropPrefixDirection",
                                            "PropStreetname", "PropStreetType", "PropSuffixDirection", "TaxYear",
                                            "LandValue", "TotalValue", "Acres"], geom=True):
        pin = str(r.get("ParcelNum") or "").strip()
        muni = " ".join(str(r.get("MunicipalityDescription") or "").upper().split())
        blds = houses.get(pin, [])
        kinds = [str(b.get("ResidentialType") or "") for b in blds]
        styles = [str(b.get("BuildingStyle") or "") for b in blds]
        outb = re.compile(r"garage|shed|barn|pole|carport|utility|green ?house|silo|pool|gazebo|boat|stable|bin", re.I)
        res = [b for b, k, st in zip(blds, kinds, styles)
               if (re.search(r"single family|condo", k, re.I) or (k in ("", "Not Assigned") and st and not outb.search(st)))
               and not re.search(r"commerc|apart|duplex|multi|mobile|office|store|warehouse", st, re.I)]
        if any(re.search(r"commerc|multi", k, re.I) for k in kinds):
            res = []
        num = str(r.get("PropHouseNumber") or "").strip()
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("PropPrefixDirection", "PropStreetname", "PropStreetType",
                                                                   "PropSuffixDirection")).upper().split())
        if not pin or pin in seen or muni not in ratio or int(r.get("TaxYear") or 0) != 2026 or len(res) != 1 \
                or not num.isdigit() or not int(num) or not street or not r.get("_pt"):
            continue
        k = ratio[muni]
        value, land = round(dollars(r.get("TotalValue")) / k), round(dollars(r.get("LandValue")) / k)
        size = dollars(res[0].get("TotalArea"))
        if value <= 0 or size < 300:
            continue
        seen.add(pin)
        kind = "condo" if "condo" in str(res[0].get("ResidentialType")).lower() else "single family"
        rows.append(co_row("Kenosha", pin, str(int(num)), street, "", kenosha_place(muni), "", kind, value, size,
                           dollars(res[0].get("YearBuilt")), None, r["_pt"], 2026, land if 0 < land < value else 0,
                           float(r.get("Acres") or 0) if kind == "single family" else 0))
    for row, z in zip(rows, zips_at([(x["LON"], x["LAT"]) for x in rows])):
        row["ZIP"] = z or ""
    print(f"  Kenosha WI: {len(rows)} homes")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Kenosha WI"] = fetch_kenosha_wi


# Broomfield (City and County): its open data parcel layer (Parcels/FeatureServer/0): property use, living area, year
# built, final actual value, tax year, last sale (price, date, document type), site address. Owner columns are never
# requested. No sale qualification code: sales between half and twice the value only.
BROOMFIELD_CO = "https://services1.arcgis.com/vXSRPZbyyOmH9pek/arcgis/rest/services/Parcels/FeatureServer/0"


def fetch_broomfield_co(out: Path) -> int:
    from collections import Counter
    rows, seen, uses = [], set(), Counter()
    for r in table_rows(BROOMFIELD_CO, ["PARCELNUMBER", "ACCOUNTNUMBER", "PROPERTYUSE", "LIVINGAREA", "ACTUALYEARBUILT",
                                        "FINALACTUALVALUE", "TAXYEAR", "SALEDATE", "SALEPRICE", "SITUS_ADDRESS_NUMBER",
                                        "SITUS_STREET_PREDIRECTIONAL", "SITUS_STREET_NAME", "SITUS_STREET_POSTTYPE",
                                        "SITUS_STREET_POSTDIRECTIONAL", "SITUS_UNIT_IDENTIFIER", "UNITS", "LANDACTUAL",
                                        "GIS_ACRES"],
                        where="PROPERTYUSE LIKE 'Residential%'", page=2000, geom=True):
        use = str(r.get("PROPERTYUSE") or "")
        uses[use] += 1
        if any(w in use.upper() for w in ("LAND", "DUPLEX", "TRIPLEX", "GARAGE", "MOBILE")):
            continue
        pin = str(r.get("ACCOUNTNUMBER") or r.get("PARCELNUMBER") or "")
        value, size = dollars(r.get("FINALACTUALVALUE")), dollars(r.get("LIVINGAREA"))
        num = str(r.get("SITUS_ADDRESS_NUMBER") or "").split(".")[0]
        street = " ".join(" ".join(str(r.get(k) or "").strip() for k in ("SITUS_STREET_PREDIRECTIONAL", "SITUS_STREET_NAME",
                                   "SITUS_STREET_POSTTYPE", "SITUS_STREET_POSTDIRECTIONAL")).upper().split())
        if pin in seen or not r.get("_pt") or value <= 0 or size < 300 or not num.isdigit() or not street:
            continue
        seen.add(pin)
        d = epoch_date(r.get("SALEDATE"))
        kind = "condo" if "CONDO" in use.upper() or "TOWN" in use.upper() else "single family"
        rows.append(co_row("Broomfield", pin, num, street, str(r.get("SITUS_UNIT_IDENTIFIER") or "").strip(), "Broomfield",
                           "", kind, value, size, dollars(r.get("ACTUALYEARBUILT")),
                           (d, dollars(r.get("SALEPRICE"))) if d else None, r["_pt"], dollars(r.get("TAXYEAR")) or 2026,
                           dollars(r.get("LANDACTUAL")), float(r.get("GIS_ACRES") or 0) if kind == "single family" else 0))
    for r, zc in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
        r["ZIP"] = zc
    print("  Broomfield uses:", uses.most_common(12))
    print(f"  Broomfield CO: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, rows)


STANDALONE["Broomfield CO"] = fetch_broomfield_co


# Philadelphia: the Office of Property Assessment's public property file (opendata-downloads.s3.amazonaws.com, the
# city's open data download): market value for tax year 2027 (set 2026), land and building pieces, livable area, lot
# area, year built, quality grade, last sale. The file's point (shape, Pennsylvania South state plane feet) is the map
# point. Owner and mailing columns are never read. No sale qualification code: sales between half and twice the value.
PHILADELPHIA_PA = "https://opendata-downloads.s3.amazonaws.com/opa_properties_public.csv"


def fetch_philadelphia_pa(out: Path) -> int:
    from collections import Counter
    from pyproj import Transformer
    plane = Transformer.from_crs(2272, 4326, always_xy=True)
    rows, seen, cats = [], set(), Counter()
    for r in url_csv(PHILADELPHIA_PA, ["parcel_number", "category_code_description", "house_number", "location", "unit",
                                       "zip_code", "market_value", "taxable_land", "exempt_land", "total_livable_area",
                                       "total_area", "year_built", "sale_date", "sale_price", "quality_grade", "shape",
                                       "assessment_date"]):
        cats[r["category_code_description"]] += 1
        if r["category_code_description"] != "SINGLE FAMILY":
            continue
        pin, value, size = r["parcel_number"], dollars(r["market_value"]), dollars(r["total_livable_area"])
        m = re.match(r"(\d+)[A-Z]?(?:-\d+)?\s+(\S.*)$", " ".join(r["location"].upper().split()))
        p = re.search(r"POINT\(([-\d.]+) ([-\d.]+)\)", r["shape"])
        if pin in seen or not m or not p or value <= 0 or size < 300:
            continue
        seen.add(pin)
        lon, lat = plane.transform(float(p.group(1)), float(p.group(2)))
        unit = r["unit"].strip().lstrip("0") or ""
        kind = "condo" if unit else "single family"
        sale = (r["sale_date"][:10], dollars(r["sale_price"])) if r["sale_date"][:4].isdigit() else None
        row = co_row("Philadelphia", pin, m.group(1), m.group(2), unit, "Philadelphia", r["zip_code"], kind, value, size,
                     dollars(r["year_built"]), sale, (round(lon, 6), round(lat, 6)), 2026,
                     dollars(r["taxable_land"]) + dollars(r["exempt_land"]),
                     dollars(r["total_area"]) / 43560 if kind == "single family" else 0)
        row["GRADE_SCALE"] = grade_num(r["quality_grade"])
        rows.append(row)
    print("  Philadelphia categories:", cats.most_common(8))
    print(f"  Philadelphia PA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Philadelphia PA"] = fetch_philadelphia_pa


# Allegheny County (Pittsburgh): the Office of Property Assessments' file published by the Western Pennsylvania
# Regional Data Center (data.wprdc.org property assessments): fair market value with its land part, finished living
# area, lot area, year built, grade, condition. Allegheny still bills on its 2012 base-year values, so recent sale
# prices are left out: set beside 2012 values they would always look higher. Map points from the WPRDC parcel
# centroid file by parcel id. The change-notice (mailing) columns are never read.
ALLEGHENY_PA = "https://data.wprdc.org/dataset/2b3df818-601e-4f06-b150-643557229491/resource/9a1c60bd-f9f7-4aba-aeb7-af8c3aaa44e5/download/assessments.csv"
ALLEGHENY_PA_POINTS = "https://data.wprdc.org/dataset/2536e5e2-253b-4c58-969d-687828bb94c6/resource/3fab7152-3f11-4788-8372-4c33f86ea813/download/parcel_centroids_2025_march.csv"
ALLEGHENY_PA_PARCELS = "https://gisdata.alleghenycounty.us/arcgis/rest/services/OPENDATA/Parcels/MapServer/0"
ALLEGHENY_KINDS = {"SINGLE FAMILY": "single family", "TOWNHOUSE": "condo", "ROWHOUSE": "single family",
                   "CONDOMINIUM": "condo"}


def fetch_allegheny_pa(out: Path) -> int:
    from collections import Counter
    import csv
    import io
    import tempfile
    tmp = tempfile.TemporaryFile()
    with urllib.request.urlopen(urllib.request.Request(ALLEGHENY_PA_POINTS, headers=UA), timeout=1800) as r:
        while chunk := r.read(1 << 20):
            tmp.write(chunk)
    tmp.seek(0)
    rd = csv.DictReader(io.TextIOWrapper(tmp, encoding="utf-8-sig", errors="replace", newline=""))
    cols = rd.fieldnames or []
    print("  Allegheny centroid columns:", cols)
    pick = lambda *names: next((c for c in cols if c.upper() in names), None)
    kp, kx, ky = pick("PIN", "PARID", "MAPBLOCKLO"), pick("LONGITUDE", "LONG", "X", "LON", "INTPTLON"), pick("LATITUDE", "Y", "LAT", "INTPTLAT")
    pts = {}
    for r in rd:
        try:
            pts[r[kp].strip()] = (round(float(r[kx]), 6), round(float(r[ky]), 6))
        except (ValueError, TypeError, KeyError):
            continue
    print(f"  Allegheny points: {len(pts)} (keys {kp}, {kx}, {ky})")
    if len(pts) < 400000:  # centroid file missing or renamed: the county's parcel map instead
        for r in table_rows(ALLEGHENY_PA_PARCELS, ["PIN"], page=1000, geom=True):
            if r.get("_pt") and r.get("PIN"):
                pts.setdefault(str(r["PIN"]).strip(), r["_pt"])
        print(f"  Allegheny points with the parcel map: {len(pts)}")
    rows, seen, uses = [], set(), Counter()
    for r in url_csv(ALLEGHENY_PA, ["PARID", "PROPERTYHOUSENUM", "PROPERTYADDRESS", "PROPERTYCITY", "PROPERTYUNIT",
                                    "PROPERTYZIP", "CLASS", "USEDESC", "LOTAREA", "FAIRMARKETLAND", "FAIRMARKETTOTAL",
                                    "YEARBLT", "GRADE", "CONDITIONDESC", "FINISHEDLIVINGAREA", "CARDNUMBER", "TAXYEAR"]):
        if r["CLASS"] != "R":
            continue
        uses[r["USEDESC"]] += 1
        kind = ALLEGHENY_KINDS.get(r["USEDESC"].strip().upper())
        pin, value, size = r["PARID"], dollars(r["FAIRMARKETTOTAL"]), dollars(r["FINISHEDLIVINGAREA"])
        num, street = r["PROPERTYHOUSENUM"].strip(), " ".join(r["PROPERTYADDRESS"].upper().split())
        pt = pts.get(pin)
        if not kind or pin in seen or r["CARDNUMBER"] not in ("", "1") or not pt or value <= 0 or size < 300 \
                or not num.isdigit() or int(num) == 0 or not street:
            continue
        seen.add(pin)
        unit = re.sub(r"^(UNIT|APT|STE|#)\s*", "", r["PROPERTYUNIT"].strip().upper())
        row = co_row("Allegheny", pin, num, street, unit, " ".join(r["PROPERTYCITY"].split()).title(), r["PROPERTYZIP"],
                     kind, value, size, dollars(r["YEARBLT"]), None, pt, 2012, dollars(r["FAIRMARKETLAND"]),
                     dollars(r["LOTAREA"]) / 43560 if kind == "single family" else 0)
        row["COND_SCALE"], row["GRADE_SCALE"] = cond_num(r["CONDITIONDESC"]), grade_num(r["GRADE"])
        rows.append(row)
    print("  Allegheny uses:", uses.most_common(12))
    print(f"  Allegheny PA: {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Allegheny")))


STANDALONE["Allegheny PA"] = fetch_allegheny_pa


# Maricopa County (Phoenix): the Assessor's parcel layer (gis.mcassessor.maricopa.gov Parcels): full cash value for the
# current tax year (TAX_YR_CUR, 2027 on the notices mailed February 2026), living space, year built, lot size, site
# address, last sale, and the parcel's own longitude and latitude. Single-family use codes (01xx) only. Owner, mailing
# and subdivision columns are never requested. No land value split. No sale qualification code: sales between half and
# twice the value only.
MARICOPA_AZ = "https://gis.mcassessor.maricopa.gov/arcgis/rest/services/Parcels/MapServer/0"


def fetch_maricopa_az(out: Path) -> int:
    from collections import Counter
    rows, seen, years = [], set(), Counter()
    for r in table_rows(MARICOPA_AZ, ["APN", "PHYSICAL_STREET_NUM", "PHYSICAL_STREET_DIR", "PHYSICAL_STREET_NAME",
                                      "PHYSICAL_STREET_TYPE", "PHYSICAL_STREET_POSTDIR", "PHYSICAL_SUITE", "PHYSICAL_CITY",
                                      "PHYSICAL_ZIP", "LONGITUDE", "LATITUDE", "SALE_DATE", "SALE_PRICE", "LAND_SIZE",
                                      "CONST_YEAR", "LIVING_SPACE", "TAX_YR_CUR", "FCV_CUR", "PUC"],
                        where="PUC LIKE '01%'", page=1000):
        pin = str(r.get("APN") or "").strip()
        value, size = dollars(str(r.get("FCV_CUR") or "").replace(",", "").strip()), dollars(r.get("LIVING_SPACE"))
        num = str(r.get("PHYSICAL_STREET_NUM") or "").strip()
        street = " ".join(" ".join(str(r.get(k) or "").strip() for k in ("PHYSICAL_STREET_DIR", "PHYSICAL_STREET_NAME",
                          "PHYSICAL_STREET_TYPE", "PHYSICAL_STREET_POSTDIR")).upper().split())
        try:
            pt = (round(float(r["LONGITUDE"]), 6), round(float(r["LATITUDE"]), 6))
        except (TypeError, ValueError, KeyError):
            continue
        if pin in seen or value <= 0 or size < 300 or not num.isdigit() or not street or not pt[0]:
            continue
        seen.add(pin)
        ty = dollars(r.get("TAX_YR_CUR")) or 2027
        years[ty] += 1
        d = any_date(r.get("SALE_DATE"))
        rows.append(co_row("Maricopa", pin, num, street, str(r.get("PHYSICAL_SUITE") or "").strip(),
                           " ".join(str(r.get("PHYSICAL_CITY") or "").split()).title(), str(r.get("PHYSICAL_ZIP") or ""),
                           "single family", value, size, dollars(r.get("CONST_YEAR")),
                           (d, dollars(r.get("SALE_PRICE"))) if d else None, pt, ty, 0, dollars(r.get("LAND_SIZE")) / 43560))
    print("  Maricopa tax years:", years.most_common(4))
    print(f"  Maricopa AZ: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Maricopa")))


STANDALONE["Maricopa AZ"] = fetch_maricopa_az


# Pima County (Tucson): the Assessor's download files (asr.pima.gov/Downloads/Data): Mas27 (residential characteristics
# for tax year 2027: single-family or condo, living area, year built), Notice27 (the 2027 notice of value: full cash
# value with its land part, land measure, site address), the 2025 and 2026 sale files (only sales the Assessor marks
# "Good Sale"; buyer/seller columns never read). Map points and place from the county's parcel centroid layer; ZIP from
# the Census ZIP areas (the layer's ZIP column is the owner's mailing ZIP, never used).
PIMA_AZ = "https://www.asr.pima.gov/Downloads/Data/"
PIMA_AZ_POINTS = "https://gisdata.pima.gov/arcgis1/rest/services/GISOpenData/LandRecords/MapServer/0"


def fetch_pima_az(out: Path) -> int:
    from collections import Counter
    homes, many = {}, set()
    for r in zip_csv(open_zip(PIMA_AZ + "realprop/2027/noticeval/Mas27.ZIP"), "Mas27.csv",
                     ["PARCEL", "SFRCONDO", "SQFT", "YEAR"]):
        pin = r["PARCEL"]
        if not pin.isalnum() or r["SFRCONDO"] not in ("S", "C"):
            continue
        if pin in homes:
            many.add(pin)
        homes[pin] = r
    value = {r["Parcel"]: r for r in zip_csv(open_zip(PIMA_AZ + "realprop/2027/noticeval/Notice27.ZIP"), "Notice27.csv",
             ["Parcel", "CurrentFcv", "LandFcv", "LandMeas", "LANDUNIT", "StreetNo", "StreetDir", "StreetName"])
             if r["Parcel"] in homes}
    sales, why = {}, Counter()
    for year in (2025, 2026):
        try:
            z = open_zip(PIMA_AZ + f"sales/{year}//SALE{year}.ZIP")
        except Exception as e:  # noqa: BLE001
            print(f"  Pima sales {year}: {e}")
            continue
        for r in zip_csv(z, f"Sale{year}.csv", ["Parcel", "SaleDate", "SalePrice", "ValidationDescription"]):
            why[r["ValidationDescription"]] += 1
            d, price = r["SaleDate"], dollars(r["SalePrice"])
            if r["ValidationDescription"] != "Good Sale" or not re.fullmatch(r"\d{6}", d) or price < 10000:
                continue
            when = f"{d[:4]}-{d[4:]}-15"
            if when > sales.get(r["Parcel"], ("",))[0]:
                sales[r["Parcel"]] = (when, price)
    print("  Pima sale reasons:", why.most_common(6))
    pts = {}
    for r in table_rows(PIMA_AZ_POINTS, ["PARCEL", "LON", "LAT", "JURIS_OL"]):
        if r.get("PARCEL") in value and r.get("LON") and r.get("LAT"):
            pts[r["PARCEL"]] = r
    rows = []
    for pin, h in homes.items():
        v, p = value.get(pin), pts.get(pin)
        if pin in many or not v or not p:
            continue
        num, street = v["StreetNo"], " ".join(w for w in (v["StreetDir"], v["StreetName"]) if w and w != "NULL")
        total, size = dollars(v["CurrentFcv"]), dollars(h["SQFT"])
        if not num.isdigit() or not int(num) or not street or total <= 0 or size < 300:
            continue
        place = str(p.get("JURIS_OL") or "").strip().title()
        place = "Pima County" if not place or place.startswith("Unincorporated") else place
        kind = "condo" if h["SFRCONDO"] == "C" else "single family"
        meas = float(re.sub(r"[^0-9.]", "", v["LandMeas"]) or 0)
        acres = 0 if kind == "condo" else meas if v["LANDUNIT"] == "A" else meas / 43560 if v["LANDUNIT"] == "F" else 0
        land = dollars(v["LandFcv"])
        rows.append(co_row("Pima", pin, num, " ".join(street.upper().split()), "", place,
                           "", kind, total, size, dollars(h["YEAR"]),
                           sales.get(pin), (round(float(p["LON"]), 6), round(float(p["LAT"]), 6)), 2027,
                           land if 0 < land < total else 0, round(acres, 4)))
    # The layer's ZIP column is the owner's mailing ZIP (Calabasas, Chicago...), which scattered homes into ~2,600
    # one-home files; the home's own ZIP comes from the Census ZIP area holding its point.
    for r, z in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
        r["ZIP"] = z
    print(f"  Pima AZ: {len(homes)} homes in Mas27, {len(value)} with values, {len(rows)} kept, "
          f"{sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Pima AZ"] = fetch_pima_az


# Washington, DC: the Office of Tax and Revenue's records on DC GIS (maps2.dcgis.dc.gov Property_and_Land). Owner
# Polygons (common ownership layer, 40): proposed value for tax year 2027 (NEWTOTAL, valued January 1, 2026) with its
# land part, lot area, premise address, and the parcel outline for the map point. Residential CAMA (25): gross
# building area, year built and remodeled, grade, condition, and the last sale with the Assessor's qualified flag.
# Joined on SSL (square, suffix, lot). Owner and mailing columns are never requested. Condominiums are left out.
DC_PARCELS = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Property_and_Land/MapServer/40"
DC_CAMA = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Property_and_Land/MapServer/25"
DC_GRADES = {"LOW QUALITY": 5, "FAIR QUALITY": 7, "AVERAGE": 9, "ABOVE AVERAGE": 10, "GOOD QUALITY": 12,
             "VERY GOOD": 13, "EXCELLENT": 15, "SUPERIOR": 16}


def fetch_dc(out: Path) -> int:
    from collections import Counter
    cama, many, grades = {}, set(), Counter()
    for r in table_rows(DC_CAMA, ["SSL", "GBA", "AYB", "EYB", "YR_RMDL", "GRADE_D", "CNDTN_D", "NUM_UNITS", "BLDG_NUM",
                                  "SALEDATE", "PRICE", "QUALIFIED"], page=1000):
        k = " ".join(str(r.get("SSL") or "").split())
        if k in cama:
            many.add(k)
        cama[k] = r
        grades[str(r.get("GRADE_D") or "")] += 1
    print("  DC grades:", grades.most_common(12))
    rows = []
    for r in table_rows(DC_PARCELS, ["SSL", "PREMISEADD", "NEWTOTAL", "NEWLAND", "LANDAREA"], page=1000, geom=True):
        k = " ".join(str(r.get("SSL") or "").split())
        c = cama.get(k)
        if not c or k in many or dollars(c.get("NUM_UNITS")) > 1:
            continue
        m = re.match(r"(\d+)[A-Z]?(?:-\d+)?\s+(.+?)\s+WASHINGTON\s+DC\s+(\d{5})", " ".join(str(r.get("PREMISEADD") or "").upper().split()))
        value, size, pt = dollars(r.get("NEWTOTAL")), dollars(c.get("GBA")), r.get("_pt")
        if not m or not pt or value <= 0 or size < 300:
            continue
        sale = None
        if str(c.get("QUALIFIED") or "").upper() == "Q" and dollars(c.get("PRICE")) >= 10000 and c.get("SALEDATE"):
            sale = (epoch_date(c["SALEDATE"]), dollars(c["PRICE"]))
        land = dollars(r.get("NEWLAND"))
        row = co_row("Washington City", k, m.group(1), m.group(2), "", "Washington", m.group(3), "single family", value,
                     size, dollars(c.get("AYB")), sale if sale and sale[0] else None, pt, 2027,
                     land if 0 < land < value else 0, round(dollars(r.get("LANDAREA")) / 43560, 4))
        row["COND_SCALE"] = cond_num(c.get("CNDTN_D"))
        row["GRADE_SCALE"] = DC_GRADES.get(str(c.get("GRADE_D") or "").strip().upper(), 0)
        row["EFF_YEAR"] = eff_year(c.get("AYB"), c.get("YR_RMDL"))
        rows.append(row)
    print(f"  Washington DC: {len(cama)} CAMA records, {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Washington City DC"] = fetch_dc


# Nebraska, counties beyond Lancaster: the state's statewide parcel layer (giscat.ne.gov StatewideParcelsExternal,
# compiled from each County Assessor's records): assessed value (Nebraska assesses homes at actual value) with its land
# part, improvement square feet, year built, acres, situs address, last sale. Only the counties that send living area.
# Property type '01' (single family). Owner columns are not in the layer.
NE_STATE = "https://giscat.ne.gov/enterprise/rest/services/StatewideParcelsExternal/MapServer/0"
NE_COUNTIES = {"Douglas": "055", "Sarpy": "153", "Dodge": "053", "Lincoln": "111", "Madison": "119", "Adams": "001",
               "Saunders": "155", "Otoe": "131", "Seward": "159", "York": "185", "Holt": "089", "Burt": "021",
               "Nemaha": "127", "Thayer": "169", "Harlan": "083", "Johnson": "097", "Chase": "029", "Frontier": "063",
               "Garfield": "071"}


def fetch_ne_state(county: str):
    def fetch(out: Path) -> int:
        from collections import Counter
        rows, seen, use = [], set(), Counter()
        for r in table_rows(NE_STATE, ["Parcel_ID", "Ph_Rd_Num", "Ph_Pre_Dir", "Ph_Rd_Name", "Ph_Rd_Type", "Ph_Suf_Dir",
                                       "Ph_City", "Ph_Zip5", "Total_Assessed_Value", "Land_Value", "ImpSF", "BuildingYear",
                                       "GIS_Acres", "Sales_Date", "Sales_Value", "Sale_Useability", "CondImp", "QualImp"],
                            where=f"County_ID = '{NE_COUNTIES[county]}' AND Property_Parcel_Type = '01' AND ImpSF > 100 "
                                  "AND Total_Assessed_Value > 0", page=2000, geom=True):
            pin, num = str(r.get("Parcel_ID") or "").strip(), str(r.get("Ph_Rd_Num") or "").strip()
            street = " ".join(" ".join(str(r.get(k) or "") for k in ("Ph_Pre_Dir", "Ph_Rd_Name", "Ph_Rd_Type", "Ph_Suf_Dir")).upper().split())
            value, size = dollars(r.get("Total_Assessed_Value")), dollars(r.get("ImpSF"))
            if not pin or pin in seen or not num.isdigit() or not street or not r.get("_pt") or size < 300:
                continue
            seen.add(pin)
            use[str(r.get("Sale_Useability") or "")] += 1
            d = epoch_date(r.get("Sales_Date"))
            sale = (d, dollars(r.get("Sales_Value"))) if d and d <= date.today().isoformat() else None
            land = dollars(r.get("Land_Value"))
            row = co_row(county, pin, num, street, "", " ".join(str(r.get("Ph_City") or "").split()).title(),
                         str(r.get("Ph_Zip5") or ""), "single family", value, size, dollars(r.get("BuildingYear")), sale,
                         r["_pt"], 2025, land if 0 < land < value else 0, round(float(r.get("GIS_Acres") or 0), 4))
            row["COND_SCALE"] = cond_num(r.get("CondImp"))
            rows.append(row)
        print(f"  {county} NE: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale; sale use codes",
              use.most_common(6))
        return write_rows(out, split_big_cities(tidy_cities(rows, county)))
    return fetch


STANDALONE.update({f"{c} NE": fetch_ne_state(c) for c in NE_COUNTIES})


# Nashville and Davidson County, Tennessee: Metro's parcel layer (Parcels_view: appraised value with land and
# improvement parts, acres, property address, last sale price and date, latitude and longitude) joined on parcel id to
# the building layer (Parcels_with_Building_Characteristics_view: finished area, year built). Single-family, zero lot
# line and condo parcels with one building card. Owner and mailing columns are never requested.
DAVIDSON_TN = "https://services2.arcgis.com/HdTo6HJqh92wn4D8/arcgis/rest/services/Parcels_view/FeatureServer/0"
DAVIDSON_TN_BLDG = "https://services2.arcgis.com/HdTo6HJqh92wn4D8/arcgis/rest/services/Parcels_with_Building_Characteristics_view/FeatureServer/0"
DAVIDSON_KINDS = {"SINGLE FAMILY": "single family", "ZERO LOT LINE": "single family", "RESIDENTIAL CONDO": "condo",
                  "HIGH RISE CONDO": "condo"}


def fetch_davidson_tn(out: Path) -> int:
    from collections import Counter
    cards, many = {}, set()
    for r in table_rows(DAVIDSON_TN_BLDG, ["ParcelID", "AssessorCardNumber", "FinishedArea", "YearBuilt"], oid="objectid"):
        k = str(r.get("ParcelID") or "")
        if k in cards:
            many.add(k)
        cards[k] = r
    rows, seen, kinds = [], set(), Counter()
    for r in table_rows(DAVIDSON_TN, ["ParID", "PropHouse", "PropStreet", "PropSuite", "PropCity", "PropZip", "Acres",
                                      "LUDesc", "LandAppr", "TotlAppr", "SalePrice", "OwnDate", "Lat", "Lon"]):
        kinds[str(r.get("LUDesc") or "")] += 1
        kind, k = DAVIDSON_KINDS.get(str(r.get("LUDesc") or "").strip().upper()), str(r.get("ParID") or "")
        c, num = cards.get(k), str(r.get("PropHouse") or "").strip()
        if not kind or not c or k in many or k in seen or not num.isdigit() or not r.get("Lat"):
            continue
        value, size = dollars(r.get("TotlAppr")), dollars(c.get("FinishedArea"))
        if value <= 0 or size < 300:
            continue
        seen.add(k)
        d = epoch_date(r.get("OwnDate"))
        sale = (d, dollars(r.get("SalePrice"))) if d and dollars(r.get("SalePrice")) >= 10000 else None
        land = dollars(r.get("LandAppr"))
        rows.append(co_row("Davidson", k, num, " ".join(str(r.get("PropStreet") or "").upper().split()),
                           str(r.get("PropSuite") or "").strip(), " ".join(str(r.get("PropCity") or "").split()).title(),
                           str(r.get("PropZip") or ""), kind, value, size, dollars(c.get("YearBuilt")), sale,
                           (round(float(r["Lon"]), 6), round(float(r["Lat"]), 6)), 2026, land if 0 < land < value else 0,
                           float(r.get("Acres") or 0) if kind == "single family" else 0))
    print("  Davidson uses:", kinds.most_common(8))
    print(f"  Davidson TN: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Davidson")))


STANDALONE["Davidson TN"] = fetch_davidson_tn


# Tennessee counties on the state Comptroller's assessment system publish its CAMA-to-GIS export (CAMAGISDATA, the
# same columns in every county) as an open ArcGIS layer: appraisal (total) and land value, living area (SFLA), year
# built and effective year, grade, condition, last sale with its vacant/improved flag and the Comptroller's sale
# code (A = acceptable, used in ratio studies). ADDRESS is street then number, so the number and street columns are
# used. No city column: the Census place holding each parcel, else "<County> County". Residential (PROPTYPE 00)
# parcels with one building of a single-family or condo kind. Owner and mailing columns are never requested.
TN_EXPORTS = {
    "Sumner": ("https://services5.arcgis.com/I2fcoygeHRmx0WzS/arcgis/rest/services/Cadastral_Layer/FeatureServer/47", "OBJECTID", True),
    "Wilson": ("https://services1.arcgis.com/SXlSqsMsFxtSuzjx/arcgis/rest/services/Mt_Juliet_PLM_Tyler/FeatureServer/5", "FID", False),
    "Tipton": ("https://services3.arcgis.com/dpcWjCfPyDdLMs5n/arcgis/rest/services/CAMAGISDATA/FeatureServer/0", "OID", True),
    "Washington": ("https://services3.arcgis.com/nLnrKGwI08veJ5uu/arcgis/rest/services/Washington_County_Parcels_view/FeatureServer/0", "FID", False),
    "Monroe": ("https://services9.arcgis.com/ce7KWJtkyRqyMe6X/arcgis/rest/services/Parcels_CAMA_A/FeatureServer/0", "FID", False),
    "Maury": ("https://services6.arcgis.com/ubRvNDgGwwJuZMcL/ArcGIS/rest/services/Parcels/FeatureServer/1", "FID", False),
    # Anderson (Cadastral/FeatureServer/37 on services8.arcgis.com/vL7QLF4BNi1wukPE) has the same columns but only TAXYR
    # 2020 values: left out.
    "Jefferson": ("https://services7.arcgis.com/in9ruKxwZKI20efQ/arcgis/rest/services/Parcel_Upload/FeatureServer/0", "FID", False),
}


def tn_sale(date_text, price, vi, code):
    m = re.fullmatch(r"\s*(\d{2})/(\d{2})/(\d{4})\s*", str(date_text or ""))
    p = dollars(price)
    if not m or p < 10000 or str(vi or "").strip() != "I" or str(code or "").strip() != "A":
        return None
    return (f"{m.group(3)}-{m.group(1)}-{m.group(2)}", p)


def fetch_tn_export(county: str):
    url, oid, has_points = TN_EXPORTS[county]

    def run(out: Path) -> int:
        from collections import Counter
        fields = ["PARID", "TAXYR", "ST_NUM", "STREET", "PROPTYPE", "IMP", "YRBLT", "EFFYRBLT", "SFLA", "GRADE",
                  "BLDGCOND", "LANDVAL", "APPRAISAL", "SALEDATE", "PRICE", "VI", "AR", "BLDGS", "CAMACALCAC", "ZIP"]
        if has_points:
            fields += ["LONGITUDE", "LATITUDE"]
        rows, seen, kinds, years = [], set(), Counter(), Counter()
        for r in table_rows(url, fields, where="PROPTYPE = '00' AND SFLA > 0", oid=oid, geom=not has_points):
            imp = str(r.get("IMP") or "").upper()
            kinds[imp] += 1
            kind = "condo" if "CONDO" in imp else "townhouse" if "TOWN" in imp else "single family" if "SINGLE FAM" in imp else ""
            pin, num = " ".join(str(r.get("PARID") or "").split()), str(r.get("ST_NUM") or "").strip()
            pt = (r.get("LONGITUDE"), r.get("LATITUDE")) if has_points else r.get("_pt")
            value, size = dollars(r.get("APPRAISAL")), dollars(r.get("SFLA"))
            if not kind or not pin or pin in seen or not num.isdigit() or not pt or not pt[0] or dollars(r.get("BLDGS")) > 1 \
                    or value <= 0 or size < 300:
                continue
            seen.add(pin)
            vy = min(dollars(r.get("TAXYR")) or 2026, 2026)
            years[vy] += 1
            land = dollars(r.get("LANDVAL"))
            row = co_row(county, pin, num, " ".join(str(r.get("STREET") or "").upper().split()), "", "", "", kind,
                         value, size, dollars(r.get("YRBLT")),
                         tn_sale(r.get("SALEDATE"), r.get("PRICE"), r.get("VI"), r.get("AR")),
                         (round(float(pt[0]), 6), round(float(pt[1]), 6)), vy, land if 0 < land < value else 0,
                         float(r.get("CAMACALCAC") or 0) if kind == "single family" else 0)
            row["COND_SCALE"] = cond_num(r.get("BLDGCOND"))
            row["EFF_YEAR"] = eff_year(r.get("YRBLT"), r.get("EFFYRBLT"))
            rows.append(row)
        pts = [(r["LON"], r["LAT"]) for r in rows]
        for r, z, c in zip(rows, zips_at(pts), places_at(pts, "47")):
            r["ZIP"], r["CTU_NAME"] = z, c or f"{county} County"
        print(f"  {county} TN kinds:", kinds.most_common(10), "value years:", dict(years))
        print(f"  {county} TN: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
        return write_rows(out, split_big_cities(rows))
    return run


STANDALONE.update({f"{c} TN": fetch_tn_export(c) for c in TN_EXPORTS})


# Sevier County TN (Sevierville, Pigeon Forge, Gatlinburg): an older form of the same export (CLASS "00 RESIDENTIAL"
# instead of PROPTYPE, ADDRESS as street then number, no sale acceptability code: an improved sale counts only at half
# to twice the value). "Special_Res" buildings (mostly rental cabins) are left out. Owner and mailing columns are never
# requested.
SEVIER_TN = "https://services1.arcgis.com/Qu4yM4JJvNoC2GKw/ArcGIS/rest/services/Parcel_Sevier_County/FeatureServer/0"


def fetch_sevier_tn(out: Path) -> int:
    from collections import Counter
    from datetime import datetime, timezone
    fields = ["PARID", "ADDRESS", "IMP", "YRBLT", "SFLA", "BLDGCOND", "LANDMKTVAL", "APPRAISAL", "SALEDATE", "PRICE",
              "VI", "BLDGS", "CALCAC"]
    rows, seen, kinds = [], set(), Counter()
    for r in table_rows(SEVIER_TN, fields, where="CLASS = '00 RESIDENTIAL' AND SFLA > 0", page=1000, geom=True):
        imp = str(r.get("IMP") or "").upper()
        kinds[imp] += 1
        kind = "condo" if "CONDO RES" in imp else "townhouse" if "TOWN" in imp else "single family" if "SINGLE FAM" in imp else ""
        pin = " ".join(str(r.get("PARID") or "").split())
        m = re.match(r"\s*(.+?)\s+(\d+)\s*$", str(r.get("ADDRESS") or "").upper()) or \
            re.match(r"\s*(\d+)\s+(.+?)\s*$", str(r.get("ADDRESS") or "").upper())
        if m and m.group(1).isdigit():
            num, street = m.group(1), m.group(2)
        elif m:
            num, street = m.group(2), m.group(1)
        else:
            num, street = "", ""
        value, size = dollars(r.get("APPRAISAL")), dollars(r.get("SFLA"))
        if not kind or not pin or pin in seen or not num or not street or not r.get("_pt") or dollars(r.get("BLDGS")) > 1 \
                or value <= 0 or size < 300:
            continue
        seen.add(pin)
        when, raw = None, r.get("SALEDATE")
        if isinstance(raw, (int, float)) and raw > 0:
            when = datetime.fromtimestamp(int(raw) / 1000, timezone.utc).strftime("%Y-%m-%d")
        elif raw:
            when = any_date(raw)
        price = dollars(r.get("PRICE"))
        sale = (when, price) if when and price >= 10000 and str(r.get("VI") or "").strip() == "I" else None
        land = dollars(r.get("LANDMKTVAL"))
        row = co_row("Sevier", pin, num, " ".join(street.split()), "", "", "", kind, value, size, dollars(r.get("YRBLT")),
                     sale, r["_pt"], 2026, land if 0 < land < value else 0,
                     float(r.get("CALCAC") or 0) if kind == "single family" else 0)
        row["COND_SCALE"] = cond_num(r.get("BLDGCOND"))
        rows.append(row)
    pts = [(r["LON"], r["LAT"]) for r in rows]
    for r, z, c in zip(rows, zips_at(pts), places_at(pts, "47")):
        r["ZIP"], r["CTU_NAME"] = z, c or "Sevier County"
    print("  Sevier TN kinds:", kinds.most_common(10))
    print(f"  Sevier TN: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Sevier TN"] = fetch_sevier_tn


# Bradley County TN (Cleveland): the county's public Parcel_Query layer (a different CAMA vendor's columns): total
# value, building type, square feet, year built, last sale with its sale code and vacant flag, site address, city and
# ZIP. Owner, mailing, grantor and grantee columns are never requested. A sale counts only when improved, between half
# and twice the value.
BRADLEY_TN = "https://services1.arcgis.com/Ev0M319ggvf3XvKr/arcgis/rest/services/Parcel_Query/FeatureServer/0"


def fetch_bradley_tn(out: Path) -> int:
    from collections import Counter
    fields = ["ParcelID", "Tax_Year", "AddrNum", "StName", "LocCityCounty", "LocationZip", "PropType", "BldType",
              "YearBuilt", "BldSqFt", "SalePrice", "SaleDate", "SaleCode", "SoldAsVacant", "LandValue", "TotalValue",
              "LandArea", "AreaUOM"]
    rows, seen, kinds, codes, years = [], set(), Counter(), Counter(), Counter()
    for r in table_rows(BRADLEY_TN, fields, where="BldSqFt > 0", oid="OBJECTID_1", geom=True):
        bt = str(r.get("BldType") or "").upper()
        kinds[(str(r.get("PropType") or ""), bt[:30])] += 1
        res = str(r.get("PropType") or "").strip().startswith("00")
        kind = ("condo" if "CONDO" in bt else "townhouse" if "ROW HOUSE" in bt or "TOWN" in bt
                else "single family" if bt in ("RESID_STD", "SINGLE FAMILY") else "") if res else ""
        pin = " ".join(str(r.get("ParcelID") or "").split())
        num = str(r.get("AddrNum") or "").strip()
        street = " ".join(str(r.get("StName") or "").upper().split())
        value, size = dollars(r.get("TotalValue")), dollars(r.get("BldSqFt"))
        if not kind or not pin or pin in seen or not num.isdigit() or not street or not r.get("_pt") or value <= 0 \
                or size < 300:
            continue
        seen.add(pin)
        years[str(r.get("Tax_Year") or "")] += 1
        codes[str(r.get("SaleCode") or "").strip()] += 1
        when, price = any_date(r.get("SaleDate")), dollars(r.get("SalePrice"))
        vacant = str(r.get("SoldAsVacant") or "").strip().upper() in ("Y", "YES", "V", "TRUE", "1")
        sale = (when, price) if when and price >= 10000 and not vacant else None
        city = str(r.get("LocCityCounty") or "").strip().title()
        land = dollars(r.get("LandValue"))
        acres = float(r.get("LandArea") or 0) if "AC" in str(r.get("AreaUOM") or "").upper() else 0
        rows.append(co_row("Bradley", pin, num, street, "", "" if "County" in city else city,
                           str(r.get("LocationZip") or "").strip(), kind, value, size, dollars(r.get("YearBuilt")),
                           sale, r["_pt"], 2026, land if 0 < land < value else 0, acres if kind == "single family" else 0))
    pts = [(r["LON"], r["LAT"]) for r in rows]
    for r, z, c in zip(rows, zips_at(pts), places_at(pts, "47")):
        r["ZIP"] = r["ZIP"] or z
        r["CTU_NAME"] = r["CTU_NAME"] or c or "Bradley County"
    y = years.most_common(1)[0][0] if years else ""
    for r in rows:
        r["VALUE_YEAR"] = min(int(y), 2026) if str(y).isdigit() else 2026
    print("  Bradley TN kinds:", kinds.most_common(12), "sale codes:", codes.most_common(8), "years:", years.most_common(3))
    print(f"  Bradley TN: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Bradley")))


# Not registered: the layer holds Tax_Year 2018 values only (checked Jan 1 2027).
# STANDALONE["Bradley TN"] = fetch_bradley_tn


# ---- Hamilton County TN (Chattanooga): the Assessor of Property's free downloads (hamiltontn.gov/DownloadRecords.aspx,
# refreshed monthly): AssessorExportCSV.zip (headerless; columns in the order of AssessorExtractLayout.pdf: site
# address, map/group/parcel, land use, land, building and appraised value from the 2025 reappraisal, four sales) and
# AssessorBuildingExport.zip (fixed width: map, group, parcel, building type, land use, year built, size, stories).
# Map points from the county's OpenGov parcel layer and the City of Chattanooga's (each holds about half), by GIS link. Owner, mailing and legal columns are skipped.
HAMILTON_TN = "https://www.hamiltontn.gov/_downloadsAssessor/"
HAMILTON_TN_PARCELS = "https://gis.hamiltontn.gov/server/rest/services/OpenGov_HamiltonTN/MapServer/9"
CHATTANOOGA_TN_PARCELS = "https://pwgis.chattanooga.gov/arcgis/rest/services/Misc/Parcels/FeatureServer/0"  # the city's own


def fetch_hamilton_tn(out: Path) -> int:
    import csv
    import io
    import zipfile
    from collections import Counter

    def zipped(name):
        data = urllib.request.urlopen(urllib.request.Request(HAMILTON_TN + name, headers=UA), timeout=1800).read()
        z = zipfile.ZipFile(io.BytesIO(data))
        return io.TextIOWrapper(z.open(z.namelist()[0]), encoding="latin-1", newline="")

    key3 = lambda m, g, p: "|".join(x.strip().upper() for x in (m, g, p))
    compact = lambda t: re.sub(r"\s", "", str(t or "")).upper()
    bld, nb, btypes = {}, Counter(), Counter()
    for line in zipped("AssessorBuildingExport.zip"):
        if len(line) < 210:
            continue
        k = key3(line[0:12], line[12:24], line[24:36])
        btype, use = line[46:96].strip(), line[106:156].strip()
        btypes[(btype[:24], use[:24])] += 1
        if re.search(r"GARAGE|SHED|BARN|CARPORT|POOL|UTILITY|STORAGE|CANOPY|GREENHOUSE|PAVING", btype.upper()):
            continue  # outbuildings: not the home
        if re.search(r"MOBILE|MANUF|DUPLEX|TRIPLEX|APART|COMMER", btype.upper()):
            nb[k] += 2
            continue
        nb[k] += 1
        raw = line[180:200].strip()  # "Decimal 5": five implied decimal places when no point is written
        size = round(float(raw) / 1e5) if raw and "." not in raw else round(float(raw or 0))
        bld[k] = (size, dollars(line[156:160]), btype)
    print(f"  Hamilton TN buildings: {len(bld)} dwelling parcels; types {btypes.most_common(30)}")
    pts = {}
    for r in [*table_rows(HAMILTON_TN_PARCELS, ["GISLINK", "PBA_NUM"], page=2000, geom=True),
              *table_rows(CHATTANOOGA_TN_PARCELS, ["GISLINK", "PBA_NUM"], page=2000, geom=True)]:
        if r.get("_pt"):
            for k in (compact(r.get("GISLINK")), re.sub(r"[A-Z]\d{3}$", "", compact(r.get("PBA_NUM")))):
                if k:
                    pts[k] = r["_pt"]
    print(f"  Hamilton TN map points: {len(pts)}")
    rows, uses, conf, skipped = [], Counter(), Counter(), Counter()
    for c in csv.reader(zipped("AssessorExportCSV.zip")):
        if len(c) < 67 or not re.fullmatch(r"\d\d-\d\d-\d{4}", c[43].strip()):
            skipped["layout"] += 1
            continue
        k = key3(c[10], c[11], c[12])
        uses[c[23].strip()[:30]] += 1
        b = bld.get(k)
        if not b or nb[k] != 1 or not c[23].strip().upper().startswith(("ONE FAMILY", "CONDO", "TOWN")):
            skipped["not one dwelling"] += 1
            continue
        size, year, btype = b
        value, land = dollars(c[29].strip()), dollars(c[26].strip())
        num = c[4].strip()
        pt = pts.get(compact(c[0]))
        if size < 300 or value <= 0 or not num.isdigit() or not int(num) or not pt:
            skipped["no size/value/number/point"] += 1
            continue
        sale = None
        for i in range(4):
            d, price = c[43 + 6 * i].strip(), dollars(c[44 + 6 * i].strip().split(".")[0])
            m = re.fullmatch(r"(\d\d)-(\d\d)-(\d{4})", d)
            if m and price >= 10000:
                day = f"{m.group(3)}-{m.group(1)}-{m.group(2)}"
                if day >= "2023" and (not sale or day > sale[0]):
                    sale = (day, price)
                    conf[(c[47 + 6 * i].strip(), c[48 + 6 * i].strip())] += 1
        condo = c[23].strip().upper().startswith("CONDO")
        street = " ".join(" ".join(c[j] for j in (5, 6, 7)).upper().split())
        rows.append(co_row("Hamilton", compact(c[0]), str(int(num)), street, c[8].strip(), "", "",
                           "condo" if condo else "townhouse" if c[23].strip().upper().startswith("TOWN") else "single family",
                           value, size, year, sale, (round(float(pt[0]), 6), round(float(pt[1]), 6)), 2025,
                           0 if condo else (land if 0 < land < value else 0),
                           0 if condo else float(c[21].strip() or 0)))
    pl = [(r["LON"], r["LAT"]) for r in rows]
    for r, z, city in zip(rows, zips_at(pl), places_at(pl, "47")):
        r["ZIP"], r["CTU_NAME"] = z, city or "Hamilton County"
    print(f"  Hamilton TN uses: {uses.most_common(15)}; skipped {dict(skipped)}; sale type/conf {conf.most_common(10)}")
    print(f"  Hamilton TN: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Hamilton TN"] = fetch_hamilton_tn


# ---- City of St. Louis MO (an independent city, outside St. Louis County): the Assessor's parcel file on the city's
# open data site (static.stlouis-mo.gov/open-data/assessor/Parcels-CSV-1997-Current.zip; one CSV per year, newest
# used): assessed land, improvement and total (residential is assessed at 19% of market value, set in the 2025
# reassessment), first building's year built and area, units, site address and ZIP, keyed by HANDLE. Map points from
# the city's STL-Parcels layer (same HANDLE). No sales. Owner, mailing and legal columns are never read.
STL_CITY_MO = "https://static.stlouis-mo.gov/open-data/assessor/Parcels-CSV-1997-Current.zip"
STL_CITY_MO_PARCELS = "https://services6.arcgis.com/HZXbCkpCSqbGd0vK/arcgis/rest/services/Parcels/FeatureServer/0"


def fetch_st_louis_city_mo(out: Path) -> int:
    import csv
    import io
    import tempfile
    import zipfile
    from collections import Counter
    pts = {}
    for r in table_rows(STL_CITY_MO_PARCELS, ["HANDLE"], oid="FID", page=2000, geom=True):
        if r.get("_pt") and r.get("HANDLE"):
            pts[str(r["HANDLE"]).strip().split(".")[0]] = r["_pt"]
    print(f"  St. Louis City MO map points: {len(pts)}")
    clean = lambda v: "" if str(v or "").strip().upper() == "NULL" else str(v or "").strip()
    want = ["HANDLE", "NUMUNITS", "ASMTLAND", "ASMTTOTAL", "LANDUSE1", "ASRCLASS1", "NUMBLDGS", "BDG1YEAR", "BDG1AREA",
            "ADDRNUM", "STREETPRE", "STREETNAME", "STREETSUF", "STRSUFDIR", "UNITNUM", "ZIP", "VACANTLAND"]
    rows, uses, skipped = [], Counter(), Counter()
    with tempfile.TemporaryFile() as tmp:
        with urllib.request.urlopen(urllib.request.Request(STL_CITY_MO, headers=UA), timeout=1800) as r:
            while chunk := r.read(1 << 20):
                tmp.write(chunk)
        tmp.seek(0)
        z = zipfile.ZipFile(tmp)
        newest = max((n for n in z.namelist() if re.search(r"(\d{4})\.csv$", n)), key=lambda n: re.search(r"(\d{4})\.csv$", n).group(1))
        year = int(re.search(r"(\d{4})\.csv$", newest).group(1))
        print(f"  St. Louis City MO: reading {newest}")
        for r in csv.DictReader(io.TextIOWrapper(z.open(newest), encoding="utf-8-sig", newline="")):
            r = {k: clean(r.get(k)) for k in want}
            uses[(r["LANDUSE1"], r["ASRCLASS1"])] += 1
            handle = r["HANDLE"].split(".")[0]
            size, built, total = dollars(r["BDG1AREA"].split(".")[0]), dollars(r["BDG1YEAR"][:4]), dollars(r["ASMTTOTAL"].split(".")[0])
            if r["NUMUNITS"] != "1" or r["NUMBLDGS"] != "1" or not r["LANDUSE1"].startswith("11") or r["VACANTLAND"] == "Y":
                skipped["not a one-unit home"] += 1
                continue
            num, pt = r["ADDRNUM"].split(".")[0], pts.get(handle)
            if size < 300 or total <= 0 or not num.isdigit() or not int(num) or not pt:
                skipped["no size/value/number/point"] += 1
                continue
            value, land = round(total / 0.19), round(dollars(r["ASMTLAND"].split(".")[0]) / 0.19)
            street = " ".join(" ".join(r[k] for k in ("STREETPRE", "STREETNAME", "STREETSUF", "STRSUFDIR")).upper().split())
            rows.append(co_row("St. Louis City", handle, str(int(num)), street, r["UNITNUM"], "St. Louis", r["ZIP"][:5],
                               "single family", value, size, built if built > 1800 else 0, None,
                               (round(float(pt[0]), 6), round(float(pt[1]), 6)), year, land if 0 < land < value else 0, 0))
    print(f"  St. Louis City MO uses: {uses.most_common(15)}; skipped {dict(skipped)}")
    print(f"  St. Louis City MO: {len(rows)} homes")
    return write_rows(out, split_big_cities(rows))


STANDALONE["St. Louis City MO"] = fetch_st_louis_city_mo


# ---- Montana: the Department of Revenue's Orion appraisal database for each county, posted free by the Montana State
# Library (ftpgeoinfo.msl.mt.gov/Data/Spatial/MSDI/Cadastral/ORION_SQLDatabases/COUNTY<n>.ZIP, one SQL Server .mdf per
# county, refreshed monthly). It is opened in a throwaway SQL Server container (Docker on the Actions runner) and only
# the columns below are read: the site address (Property), the house (Res: type, living area SFLA, year built) and the
# final value with its land part (FinalVal) for the newest tax year, plus acres (Assessment). Owner tables (Owner,
# PartyName, PartyAddr, OwnerSearch) and deeds are never queried. Montana does not disclose sale prices, so there are
# no sales. Map points from the state's cadastral parcel layer (PARCELID = the database's GeoCode without dashes). Counties are
# numbered in the state's licence-plate order.
MT_ORION = "https://ftpgeoinfo.msl.mt.gov/Data/Spatial/MSDI/Cadastral/ORION_SQLDatabases/COUNTY{n}.ZIP"
MT_PARCELS = "https://gisservice.mt.gov/arcgis/rest/services/msdi_cadastral_map_v1/MapServer/1"
MT_COUNTIES = ["Silver Bow", "Cascade", "Yellowstone", "Missoula", "Lewis and Clark", "Gallatin", "Flathead", "Fergus",
               "Powder River", "Carbon", "Phillips", "Hill", "Ravalli", "Custer", "Lake", "Dawson", "Roosevelt",
               "Beaverhead", "Chouteau", "Valley", "Toole", "Big Horn", "Musselshell", "Blaine", "Madison", "Pondera",
               "Richland", "Powell", "Rosebud", "Deer Lodge", "Teton", "Stillwater", "Treasure", "Sheridan", "Sanders",
               "Judith Basin", "Daniels", "Glacier", "Fallon", "Sweet Grass", "McCone", "Carter", "Broadwater",
               "Wheatland", "Prairie", "Granite", "Meagher", "Liberty", "Park", "Garfield", "Jefferson", "Wibaux",
               "Golden Valley", "Mineral", "Petroleum", "Lincoln"]
MT_SQL = """SET NOCOUNT ON;
WITH y AS (SELECT MAX(TaxYear) ty FROM FinalVal),
one AS (SELECT PropertyID, MIN(ResID) rid, COUNT(*) n FROM Res WHERE TaxYear=(SELECT ty FROM y) GROUP BY PropertyID),
ac AS (SELECT PropertyID, SUM(Acres) acres FROM Assessment WHERE TaxYear=(SELECT ty FROM y) GROUP BY PropertyID)
SELECT p.County, p.GeoCode, p.Addr_Number, p.Addr_PreDirectional, p.Addr_Street, p.Addr_RoadSuffix,
  p.Addr_PostDirectional, p.Addr_UnitNumber, p.Addr_City, p.Addr_Zip, p.PropCategory+'/'+p.PropSubCategory, r.ResType,
  CAST(r.SFLA AS int), CAST(r.YearBuilt AS int), CAST(f.FinalTotal AS bigint), CAST(f.FinalLand AS bigint),
  CAST(ac.acres AS decimal(12,3)), f.TaxYear
FROM one JOIN Res r ON r.ResID=one.rid AND r.TaxYear=(SELECT ty FROM y)
JOIN Property p ON p.PropertyID=r.PropertyID AND p.TaxYear=r.TaxYear
JOIN (SELECT PropertyID, TaxYear, MAX(FinalTotal) FinalTotal, MAX(FinalLand) FinalLand FROM FinalVal GROUP BY PropertyID, TaxYear) f
  ON f.PropertyID=r.PropertyID AND f.TaxYear=r.TaxYear
LEFT JOIN ac ON ac.PropertyID=r.PropertyID
WHERE one.n=1 AND r.ResType IN ('SFR','Condominium','Townhouse')"""


def mt_sql_rows(n: int) -> list[list[str]]:
    """Rows of MT_SQL from county n's Orion database (needs Docker; one SQL Server container per job, reused)."""
    import os
    import secrets
    import subprocess
    import tempfile
    import zipfile
    work = Path(tempfile.mkdtemp(prefix="mt", dir="/tmp"))
    with open(work / "c.zip", "wb") as fh, urllib.request.urlopen(urllib.request.Request(MT_ORION.format(n=n), headers=UA),
                                                                   timeout=1800) as r:
        while chunk := r.read(1 << 20):
            fh.write(chunk)
    zipfile.ZipFile(work / "c.zip").extractall(work)
    (work / "c.zip").unlink()
    mdf = next(work.glob("*.mdf"))
    os.chmod(work, 0o777)
    os.chmod(mdf, 0o666)
    pw = os.environ.setdefault("MT_SQL_PW", "P" + secrets.token_hex(10) + "a!")
    name = f"mt{n}"
    if subprocess.run(["docker", "inspect", "mtsql"], capture_output=True).returncode:
        subprocess.run(["docker", "run", "-d", "--name", "mtsql", "-e", "ACCEPT_EULA=Y", "-e", f"MSSQL_SA_PASSWORD={pw}",
                        "-v", "/tmp:/tmp", "mcr.microsoft.com/mssql/server:2022-latest"], check=True, capture_output=True)

    def q(sql, **kw):
        return subprocess.run(["docker", "exec", "mtsql", "/opt/mssql-tools18/bin/sqlcmd", "-C", "-S", "localhost", "-U", "sa",
                               "-P", pw, "-b", "-y", "0", "-s", "\t", "-Q", sql], capture_output=True, text=True, **kw)
    for _ in range(100):
        if q("SELECT 1").returncode == 0:
            break
        time.sleep(3)
    att = q(f"CREATE DATABASE {name} ON (FILENAME='{mdf}') FOR ATTACH_REBUILD_LOG")
    if att.returncode:
        raise RuntimeError(f"Montana county {n}: attach failed {att.stdout[-300:]} {att.stderr[-300:]}")
    out = q(f"USE {name}; " + MT_SQL.replace("\n", " "))
    q(f"ALTER DATABASE {name} SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE {name}")
    for f in work.iterdir():
        f.unlink(missing_ok=True)
    if out.returncode:
        raise RuntimeError(f"Montana county {n}: query failed {out.stdout[-300:]} {out.stderr[-300:]}")
    rows = [line.split("\t") for line in out.stdout.splitlines()]
    return [r for r in rows if len(r) == 18 and r[0].strip().isdigit()]


def fetch_montana(county: str):
    n = MT_COUNTIES.index(county) + 1

    def run(out: Path) -> int:
        from collections import Counter
        pts = {}
        for r in table_rows(MT_PARCELS, ["PARCELID"], where=f"COUNTYCD = {n} AND PARCELID IS NOT NULL", page=1000, geom=True):
            if r.get("_pt") and r.get("PARCELID"):
                pts[str(r["PARCELID"]).strip()] = r["_pt"]  # the geocode without its dashes
        print(f"  {county} MT map points: {len(pts)}")
        clean = lambda v: "" if str(v or "").strip().upper() == "NULL" else " ".join(str(v).split())
        rows, kinds, skipped, seen = [], Counter(), Counter(), set()
        for c in mt_sql_rows(n):
            c = [clean(v) for v in c]
            if c[1] in seen:
                skipped["repeat"] += 1
                continue
            seen.add(c[1])
            if int(c[0]) != n:
                raise RuntimeError(f"Montana county {n} file holds county {c[0]}")
            kinds[(c[10], c[11])] += 1
            if c[10].split("/")[-1] not in ("RP", "AG_TMBR", "NONQ"):
                skipped["not residential"] += 1
                continue
            num, pt = c[2], pts.get(c[1].replace("-", ""))
            size, year, value, land = dollars(c[12]), dollars(c[13]), dollars(c[14]), dollars(c[15])
            if size < 300 or value <= 0 or not num.isdigit() or not int(num) or not pt:
                skipped["no size/value/number/point"] += 1
                continue
            street = " ".join(" ".join(c[3:7]).upper().split())
            kind = {"SFR": "single family", "Condominium": "condo", "Townhouse": "townhouse"}[c[11]]
            condo = kind == "condo"
            acres = float(c[16] or 0)
            rows.append(co_row(county, c[1], str(int(num)), street, c[7], c[8].title(), c[9][:5], kind, value, size,
                               year if 1800 < year <= date.today().year else 0, None,
                               (round(float(pt[0]), 6), round(float(pt[1]), 6)), int(c[17]),
                               0 if condo else (land if 0 < land < value else 0), 0 if condo else acres))
        missing = [i for i, r in enumerate(rows) if not r["CTU_NAME"] or not r["ZIP"]]
        if missing:
            pl = [(rows[i]["LON"], rows[i]["LAT"]) for i in missing]
            for i, z, city in zip(missing, zips_at(pl), places_at(pl, "30")):
                rows[i]["ZIP"] = rows[i]["ZIP"] or z
                rows[i]["CTU_NAME"] = rows[i]["CTU_NAME"] or city or f"{county} County"
        print(f"  {county} MT kinds: {kinds.most_common(12)}; skipped {dict(skipped)}")
        print(f"  {county} MT: {len(rows)} homes")
        return write_rows(out, split_big_cities(tidy_cities(rows, county)))
    return run


for _mt in MT_COUNTIES:
    STANDALONE[f"{_mt} MT"] = fetch_montana(_mt)


# Rutherford County, Tennessee (Murfreesboro, Smyrna, La Vergne): the county's open parcel layer joined to its
# appraisal records (Parcel_Data layer 1): total and land value (tax year 2027 roll, values as of 2026), finished area,
# year built, building type, last sale with the county's code (V = valid). Owner, grantor/grantee and mailing columns
# are never requested.
RUTHERFORD_TN = "https://services5.arcgis.com/A5C0MR9xfkxVRwat/arcgis/rest/services/Parcel_Data/FeatureServer/1"
RUTHERFORD_KINDS = {"SINGLE FAMILY": "single family", "TOWNHOME": "townhouse", "TOWNHSE - 0 LOTLINE": "townhouse",
                    "CONDOMINIUM": "condo", "CONDO": "condo"}


def fetch_rutherford_tn(out: Path) -> int:
    from collections import Counter
    rows, seen, kinds = [], set(), Counter()
    for r in table_rows(RUTHERFORD_TN, ["ParcelID", "FormattedLocation", "LocationCity", "LocationZip", "TotalValue",
                                        "TotalLandValue", "YearBuilt", "TotalFinishedArea", "BuildingTypeDescription",
                                        "SalePrice", "SaleDate", "NALCode", "CALCACRES", "AccountType"],
                        where="TotalFinishedArea > 0 AND TotalValue > 0", geom=True):
        t = " ".join(str(r.get("BuildingTypeDescription") or "").upper().split())
        kinds[t] += 1
        kind = RUTHERFORD_KINDS.get(t) or ("condo" if t.startswith("CONDO") else "")
        pin = str(r.get("ParcelID") or "").strip()
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("FormattedLocation") or "").upper().split()))
        value, size = dollars(r.get("TotalValue")), dollars(r.get("TotalFinishedArea"))
        if not kind or not pin or pin in seen or not m or not r.get("_pt") or size < 300:
            continue
        seen.add(pin)
        d = epoch_date(r.get("SaleDate"))
        sale = (d, dollars(r.get("SalePrice"))) if d and dollars(r.get("SalePrice")) >= 10000 and \
            str(r.get("NALCode") or "").strip() == "V" else None
        land = dollars(r.get("TotalLandValue"))
        rows.append(co_row("Rutherford", pin, m.group(1), m.group(2), "",
                           " ".join(str(r.get("LocationCity") or "").split()).title(), str(r.get("LocationZip") or ""),
                           kind, value, size, dollars(r.get("YearBuilt")), sale, r["_pt"], 2026,
                           land if 0 < land < value else 0, float(r.get("CALCACRES") or 0) if kind == "single family" else 0))
    print("  Rutherford kinds:", kinds.most_common(12))
    print(f"  Rutherford TN: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Rutherford")))


STANDALONE["Rutherford TN"] = fetch_rutherford_tn


# Cleveland County, Oklahoma (Norman, Moore, south Oklahoma City): the Assessor's June 2026 tax parcel layer joined to
# its appraisal records: total and land market value (2026), finished area, year built, building type, acres, last
# sale with deed type (warranty deeds with a price only; "non sale" deeds and vacant-lot sales left out), parcel
# point (point_x / point_y). Residential accounts; mobile homes and duplexes left out. Owner, grantor/grantee and
# mailing columns are never requested.
CLEVELAND_OK = "https://services1.arcgis.com/kxHJSF07PF5lbQ3z/arcgis/rest/services/ClevelandTaxParcelsJune2026/FeatureServer/0"
CLEVELAND_KINDS = {"CONVENTIONAL 1 STORY": "single family", "2 STORY": "single family", "1½ STORY FIN": "single family",
                   "1½ STORY UNFIN": "single family", "2½ STORY": "single family", "3 STORY": "single family",
                   "A FRAME": "single family", "EARTH SHELTERED": "single family", "MODULAR": "single family",
                   "CONDO <= 3 STORIES": "condo", "CONDO > 3 STORIES": "condo", "TOWNHOUSE ONE STORY": "townhouse",
                   "TOWNHOUSE TWO STORY": "townhouse", "TOWNHOUSE 1 1/2 STORY": "townhouse"}


def fetch_cleveland_ok(out: Path) -> int:
    from collections import Counter
    rows, seen, kinds, deeds = [], set(), Counter(), Counter()
    for r in table_rows(CLEVELAND_OK, ["ParcelID", "YearID", "AccountType", "BuildingTypeDescription", "FormattedLocation",
                                       "LocationCity", "LocationZip", "TotalValue", "TotalLandValue", "TotalFinishedArea",
                                       "YearBuilt", "SalePrice", "SaleDate", "InstrumentType", "SoldAsVacant",
                                       "TotalArea", "TotalAreaUOM", "point_x", "point_y"],
                        where="TotalFinishedArea > 0 AND TotalValue > 0 AND AccountType LIKE '%Residential%'"):
        t = " ".join(str(r.get("BuildingTypeDescription") or "").upper().split())
        kinds[t] += 1
        kind = CLEVELAND_KINDS.get(t, "")
        pin = " ".join(str(r.get("ParcelID") or "").split())
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("FormattedLocation") or "").upper().split()))
        value, size = dollars(r.get("TotalValue")), dollars(r.get("TotalFinishedArea"))
        if not kind or not pin or pin in seen or not m or not r.get("point_x") or size < 300:
            continue
        seen.add(pin)
        deed = str(r.get("InstrumentType") or "").split(" - ")[0].strip()
        deeds[deed] += 1
        d, p = epoch_date(r.get("SaleDate")), dollars(r.get("SalePrice"))
        sale = (d, p) if d and p >= 10000 and deed.startswith("WD") and deed != "WDN" and not r.get("SoldAsVacant") else None
        land = dollars(r.get("TotalLandValue"))
        acres = float(r.get("TotalArea") or 0) if str(r.get("TotalAreaUOM") or "").startswith("AC") else 0
        rows.append(co_row("Cleveland", pin, m.group(1), m.group(2), "",
                           " ".join(str(r.get("LocationCity") or "").split()).title(), str(r.get("LocationZip") or ""),
                           kind, value, size, dollars(r.get("YearBuilt")), sale,
                           (round(float(r["point_x"]), 6), round(float(r["point_y"]), 6)),
                           min(dollars(r.get("YearID")) or 2026, 2026), land if 0 < land < value else 0,
                           acres if kind == "single family" else 0))
    print("  Cleveland kinds:", kinds.most_common(14), "deeds:", deeds.most_common(8))
    print(f"  Cleveland OK: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Cleveland")))


STANDALONE["Cleveland OK"] = fetch_cleveland_ok


STREET_TYPES = {"DR", "RD", "ST", "LN", "CT", "AVE", "AV", "WAY", "CIR", "PL", "TRL", "TRCE", "HWY", "BLVD", "PKWY", "LOOP",
                "RUN", "PATH", "TER", "XING", "PT", "CV", "SQ", "PIKE", "ROW", "WALK", "BND", "CRK", "GLN", "HL", "HOLW",
                "LNDG", "PASS", "RDG", "TPKE", "VW", "VIS", "CRES", "EXT", "GRN", "MDW", "MDWS", "OVAL", "PLZ", "ALY",
                "CRST", "CTR", "FRST", "KNL", "LK", "PARK", "SPUR", "STA", "TRAK", "VLY", "WAYE", "ESTS", "HTS", "CSWY"}


def split_street_city(text: str):
    """'718 NORTON DR GASTONIA, NC 28052' -> ('718', 'NORTON DR', 'GASTONIA', '28052'): the city is the words after the
    last street type (and a highway number), else the last word. None when there is no house number."""
    m = re.match(r"(\d+)\s+(.+?),\s*[A-Z]{2}\s*(\d{5})?", text)
    if not m:
        return None
    words = m.group(2).split()
    cut = max((i for i, w in enumerate(words[:-1]) if w in STREET_TYPES), default=-1)
    if cut >= 0 and cut + 1 < len(words) - 1 and words[cut] == "HWY" and words[cut + 1].isdigit():
        cut += 1
    if cut < 0:
        cut = len(words) - 2
    street, city = " ".join(words[:cut + 1]), " ".join(words[cut + 1:])
    return (m.group(1), street, city, m.group(3) or "") if street and city else None


def offset_rows(url: str, fields: list[str], where: str, order: str, page: int = 5000, geom: bool = False):
    """Every row of an ArcGIS layer paged by offset in a stable order (for layers whose object ids repeat)."""
    shape = {"returnGeometry": "true", "outSR": 4326, "geometryPrecision": 5, "maxAllowableOffset": 0.001} if geom \
        else {"returnGeometry": "false"}
    start = 0
    while True:
        data = get_json(url + "/query", {"where": where, "outFields": ",".join(fields), "orderByFields": order,
                                         "resultOffset": start, "resultRecordCount": page, "f": "json", **shape},
                        tries=6, timeout=300)
        feats = data.get("features", [])
        for f in feats:
            if geom:
                f["attributes"]["_pt"] = center(f.get("geometry"))
            yield f["attributes"]
        if not feats:
            return
        start += len(feats)


# City of Milwaukee, Wisconsin: the city's parcel map with the Master Property file (MPROP) joined
# (milwaukeemaps.milwaukee.gov parcels_mprop layer 2, the same data as data.milwaukee.gov's MPROP, CC BY): current
# assessment (C_A_TOTAL, C_A_LAND; YR_ASSMT 2026), building area, year built, lot area, ZIP. Residential class,
# one-unit single-family parcels (land use 8810). Sales: the Assessor's arm's-length sales files for 2025 and 2026
# (data.milwaukee.gov "property-sales-data", CC BY; no owner columns). Owner columns are never requested.
MILWAUKEE_WI = "https://milwaukeemaps.milwaukee.gov/arcgis/rest/services/property/parcels_mprop/MapServer/2"
MILWAUKEE_SALES = "https://data.milwaukee.gov/api/3/action/package_show?id=property-sales-data"


def fetch_milwaukee_wi(out: Path) -> int:
    from collections import Counter
    sales = {}
    try:
        res = get_json(MILWAUKEE_SALES)["result"]["resources"]
        for x in res:
            label = f"{x.get('name')} {x.get('url')}"
            if re.search(r"202[56]", label) and str(x.get("url", "")).lower().endswith(".csv"):
                for r in url_csv(x["url"], ["taxkey", "Sale_date", "Sale_price", "Taxkey", "Sale_Date", "Sale_Price"]):
                    k = re.sub(r"\D", "", str(r.get("taxkey") or r.get("Taxkey") or "")).zfill(10)
                    d = any_date(r.get("Sale_date") or r.get("Sale_Date"))
                    p = dollars(r.get("Sale_price") or r.get("Sale_Price"))
                    if d and p >= 10000 and d > sales.get(k, ("",))[0]:
                        sales[k] = (d, p)
        print("  Milwaukee sales:", len(sales))
    except Exception as e:  # noqa: BLE001
        print("  Milwaukee sales unavailable:", e)
    rows, seen, uses, years = [], set(), Counter(), Counter()
    for r in table_rows(MILWAUKEE_WI, ["TAXKEY", "HOUSE_NR_LO", "HOUSE_NR_SFX", "SDIR", "STREET", "STTYPE", "LAND_USE",
                                       "NR_UNITS", "YR_BUILT", "BLDG_AREA", "LOT_AREA", "C_A_LAND", "C_A_TOTAL",
                                       "GEO_ZIP_CODE", "YR_ASSMT"],
                        where="C_A_CLASS = '1' AND NR_UNITS = 1 AND BLDG_AREA > 0", geom=True):
        uses[str(r.get("LAND_USE"))] += 1
        pin = str(r.get("TAXKEY") or "").strip()
        num = str(r.get("HOUSE_NR_LO") or "").strip()
        value, size = dollars(r.get("C_A_TOTAL")), dollars(r.get("BLDG_AREA"))
        if str(r.get("LAND_USE")) != "8810" or not pin or pin in seen or not num.isdigit() or not r.get("_pt") \
                or value <= 0 or size < 300:
            continue
        seen.add(pin)
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("SDIR", "STREET", "STTYPE")).upper().split())
        vy = dollars(r.get("YR_ASSMT")) or 2026
        years[vy] += 1
        land = dollars(r.get("C_A_LAND"))
        rows.append(co_row("Milwaukee", pin, num, street, "", "Milwaukee", str(r.get("GEO_ZIP_CODE") or ""),
                           "single family", value, size, dollars(r.get("YR_BUILT")), sales.get(pin.zfill(10)),
                           r["_pt"], vy, land if 0 < land < value else 0, round(dollars(r.get("LOT_AREA")) / 43560, 3)))
    print("  Milwaukee land uses:", uses.most_common(8), "years:", dict(years))
    print(f"  Milwaukee WI: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Milwaukee WI"] = fetch_milwaukee_wi


# York County, South Carolina (Rock Hill, Fort Mill, Clover, York, Tega Cay): the county's open parcel layer:
# appraised market value (AprTotVal, the 2025 reassessment, values as of December 31, 2024; not the capped or 4%/6%
# assessed value), land value, finished area, year built, building type, deeded acres, last sale (no qualification
# code: half to twice the value only). No site city or ZIP: Census place and ZIP area from the parcel's position.
# Owner, previous owner and mailing columns are never requested.
YORK_SC = "https://services1.arcgis.com/2AGLxyiJoNiVHKwq/arcgis/rest/services/Parcels/FeatureServer/0"
YORK_SC_KINDS = {"RESIDENTIAL": "single family", "TOWNHOUSE": "townhouse", "RES CONDO": "condo"}


def fetch_york_sc(out: Path) -> int:
    from collections import Counter
    rows, seen, kinds = [], set(), Counter()
    for r in table_rows(YORK_SC, ["ParcelID", "PropertyAddress", "AprTotVal", "AprLandVal", "FinishedSQFT", "YearBuilt",
                                  "deededacres", "SalePrice", "DateSold", "BldgTypeDesc", "BuildingCount"],
                        where="FinishedSQFT > 0 AND AprTotVal > 0", geom=True):
        t = " ".join(str(r.get("BldgTypeDesc") or "").upper().split())
        kinds[t] += 1
        kind, pin = YORK_SC_KINDS.get(t), str(r.get("ParcelID") or "").strip()
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("PropertyAddress") or "").upper().split()))
        value, size = dollars(r.get("AprTotVal")), dollars(r.get("FinishedSQFT"))
        if not kind or not pin or pin in seen or not m or not r.get("_pt") or dollars(r.get("BuildingCount")) > 1 \
                or size < 300:
            continue
        seen.add(pin)
        d, p = epoch_date(r.get("DateSold")), dollars(r.get("SalePrice"))
        land = dollars(r.get("AprLandVal"))
        try:
            acres = float(r.get("deededacres") or 0)
        except ValueError:
            acres = 0
        rows.append(co_row("York", pin, m.group(1), m.group(2), "", "", "", kind, value, size, dollars(r.get("YearBuilt")),
                           (d, p) if d and d >= "2024-01-01" and p >= 10000 else None, r["_pt"], 2026,
                           land if 0 < land < value else 0, acres if kind == "single family" else 0))
    pts = [(r["LON"], r["LAT"]) for r in rows]
    for r, z, c in zip(rows, zips_at(pts), places_at(pts, "45")):
        r["ZIP"], r["CTU_NAME"] = z, c or "York County"
    print("  York SC kinds:", kinds.most_common(10))
    print(f"  York SC: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["York SC"] = fetch_york_sc


# Forsyth County, Georgia (Cumming, south Forsyth): the county's public tax parcel layer: current assessed value at
# 100% of fair market value (CNTASSDVAL; TAXYEAR reads 2027, the working digest), land value, building area
# (BLDGAREA, all floors; RESFLRAREA is the first floor), year built, acres, class and use. No sales. No site city or
# ZIP: Census place and ZIP area from the parcel's position. The layer notes bar selling the map or its information
# without permission (logged in sources/checker-sources.md; used under Will's Dec 18 rule). Owner and mailing columns
# are never requested.
FORSYTH_GA = "https://geo.forsythco.com/gis/rest/services/Public/Tax_Parcel/MapServer/0"


def fetch_forsyth_ga(out: Path) -> int:
    from collections import Counter
    rows, seen, uses = [], set(), Counter()
    for r in table_rows(FORSYTH_GA, ["PARCELID", "SITEADDRESS", "CNTASSDVAL", "LNDVALUE", "BLDGAREA", "RESFLRAREA",
                                     "RESYRBLT", "STATEDAREA", "USEDSCRP", "TAXYEAR"],
                        where="RESFLRAREA > 0 AND CNTASSDVAL > 0", geom=True):
        use = " ".join(str(r.get("USEDSCRP") or "").upper().split())
        uses[use] += 1
        kind = "condo" if "CONDO" in use else "townhouse" if "TOWN" in use else "single family" if "SINGLE FAMILY" in use else ""
        pin = " ".join(str(r.get("PARCELID") or "").split())
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("SITEADDRESS") or "").upper().split()))
        value, size = dollars(r.get("CNTASSDVAL")), dollars(r.get("BLDGAREA")) or dollars(r.get("RESFLRAREA"))
        if not kind or not pin or pin in seen or not m or not r.get("_pt") or size < 300:
            continue
        seen.add(pin)
        land = dollars(r.get("LNDVALUE"))
        rows.append(co_row("Forsyth", pin, m.group(1), m.group(2), "", "", "", kind, value, size,
                           dollars(r.get("RESYRBLT")), None, r["_pt"], 2026, land if 0 < land < value else 0,
                           float(r.get("STATEDAREA") or 0) if kind == "single family" else 0))
    pts = [(r["LON"], r["LAT"]) for r in rows]
    for r, z, c in zip(rows, zips_at(pts), places_at(pts, "13")):
        r["ZIP"], r["CTU_NAME"] = z, c or "Forsyth County"
    print("  Forsyth GA uses:", uses.most_common(10))
    print(f"  Forsyth GA: {len(rows)} homes")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Forsyth GA"] = fetch_forsyth_ga


# Bartow County GA (Cartersville, Adairsville): the county GIS tax parcel layer (BartowLand/FeatureServer/2): total fair
# market value, land value, finished area, year built, house number, street and property ZIP. Improvement strata "R1"
# alone = one residence. No sales. Owner and mailing columns are never requested. No value year in the layer: Georgia
# values are as of Jan 1 and 2026 notices come out in spring, so these are the 2025 values.
BARTOW_GA = "https://www.bartowgis.org/arcgis/rest/services/AGOServices/BartowLand/FeatureServer/2"


def fetch_bartow_ga(out: Path) -> int:
    rows, seen = [], set()
    for r in table_rows(BARTOW_GA, ["PARCELID", "HOUSE_NO", "UNIT", "STREET_NAM", "Property_Zip", "TOTALACRES",
                                    "LandValue", "ImprvStrata", "Total_Taxable_FMV", "YearBuilt", "FinishedArea"],
                        where="FinishedArea > 0 AND Total_Taxable_FMV > 0", page=2000, geom=True):
        if " ".join(str(r.get("ImprvStrata") or "").split()) != "R1":
            continue
        pin = " ".join(str(r.get("PARCELID") or "").split())
        num = str(r.get("HOUSE_NO") or "").strip()
        street = " ".join(str(r.get("STREET_NAM") or "").upper().split())
        value, size = dollars(r.get("Total_Taxable_FMV")), dollars(r.get("FinishedArea"))
        if not pin or pin in seen or not num.isdigit() or num == "0" or not street or not r.get("_pt") or size < 300:
            continue
        seen.add(pin)
        land = dollars(r.get("LandValue"))
        rows.append(co_row("Bartow", pin, num, street, str(r.get("UNIT") or "").strip(), "", str(r.get("Property_Zip") or "").strip(),
                           "single family", value, size, dollars(r.get("YearBuilt")), None, r["_pt"], 2025,
                           land if 0 < land < value else 0, float(r.get("TOTALACRES") or 0)))
    pts = [(r["LON"], r["LAT"]) for r in rows]
    for r, z, c in zip(rows, zips_at(pts), places_at(pts, "13")):
        r["ZIP"], r["CTU_NAME"] = r["ZIP"] or z, c or "Bartow County"
    print(f"  Bartow GA: {len(rows)} homes")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Bartow GA"] = fetch_bartow_ga


# Union County (Monroe, Indian Trail, Waxhaw) and Gaston County (Gastonia, Belmont), North Carolina: the counties'
# assessment map services (same vendor, same columns), joined on parcel_number: structures (Residential_Costing_Layer 1: living area, year built, effective year,
# quality, condition, style), appraisal values (Assessed_Value 2, category AV: market total and land) and address with
# parcel outline (Residential_Costing_Layer 0). Rows repeat in these services, so they are de-duplicated; parcels with
# more than one living structure and manufactured homes are left out. No sales. No owner columns in these layers.
UNION_NC = "https://atlas.unioncountync.gov/server/rest/services/Property_Tax_Live/"
GASTON_NC = "https://gis.gastoncountync.gov/publicgis/rest/services/DevNet/"
# (structures layer, values layer, address layer, roll year). Gaston's 2027 roll holds two appraisal rows per parcel
# (one may be an unfinished reappraisal), so Gaston uses its 2026 roll, which has one.
COSTING_NC = {
    "Union": (UNION_NC + "Residential_Costing_Layer/MapServer/1", UNION_NC + "Assessed_Value/MapServer/2",
              UNION_NC + "Residential_Costing_Layer/MapServer/0", 2027),
    "Gaston": (GASTON_NC + "v_gis_map_explorer_res_cost/MapServer/9", GASTON_NC + "v_gis_assessment_values/MapServer/2",
               GASTON_NC + "v_gis_parcel_search/MapServer/0", 2026),
}


def fetch_costing_nc(county: str):
    s_url, v_url, a_url, year = COSTING_NC[county]

    def run(out: Path) -> int:
        from collections import Counter, defaultdict
        structs = defaultdict(dict)
        for r in offset_rows(s_url, ["parcel_number", "structure_id", "structure_style", "gross_living_area", "year_built",
                                     "effective_year_built", "quality_description", "condition_description"],
                             f"Tax_year = {year} AND gross_living_area > 0", "parcel_number,structure_id"):
            structs[str(r.get("parcel_number") or "").strip()][r.get("structure_id")] = r
        values, twice = {}, set()
        for r in offset_rows(v_url, ["parcel_number", "market_total", "market_land"],
                             f"parcel_year = {year} AND assess_category = 'AV'", "parcel_number"):
            k = str(r.get("parcel_number") or "").strip()
            if k in values and dollars(values[k].get("market_total")) != dollars(r.get("market_total")):
                twice.add(k)
            values[k] = r
        rows, seen, styles = [], set(), Counter()
        for r in offset_rows(a_url, ["parcel_number", "Address"], f"parcel_year = {year}", "parcel_number", geom=True):
            pin = str(r.get("parcel_number") or "").strip()
            st, v = structs.get(pin, {}), values.get(pin)
            if pin in seen or pin in twice or len(st) != 1 or not v or not r.get("_pt"):
                continue
            b = next(iter(st.values()))
            style = " ".join(str(b.get("structure_style") or "").upper().split())
            styles[style] += 1
            if any(w in style for w in ("MANUFACTURED", "MOBILE", "DUPLEX", "MULTI")):
                continue
            kind = "condo" if "CONDO" in style else "townhouse" if "TOWN" in style else "single family"
            m = split_street_city(" ".join(str(r.get("Address") or "").upper().split()))
            value, size = dollars(v.get("market_total")), dollars(b.get("gross_living_area"))
            if not m or value <= 0 or size < 300:
                continue
            seen.add(pin)
            land = dollars(v.get("market_land"))
            row = co_row(county, pin, m[0], m[1], "", m[2].title(), m[3], kind, value, size,
                         dollars(b.get("year_built")), None, r["_pt"], min(year, 2026), land if 0 < land < value else 0)
            row["COND_SCALE"] = cond_num(b.get("condition_description"))
            row["EFF_YEAR"] = eff_year(b.get("year_built"), b.get("effective_year_built"))
            rows.append(row)
        print(f"  {county} NC styles:", styles.most_common(12), "parcels with two appraisal rows:", len(twice))
        print(f"  {county} NC: {len(rows)} homes")
        return write_rows(out, split_big_cities(tidy_cities(rows, county)))
    return run


STANDALONE.update({f"{c} NC": fetch_costing_nc(c) for c in COSTING_NC})


# Berks County, Pennsylvania (Reading, Wyomissing, Sinking Spring): the Assessment Department's residential CAMA
# table (Berks_Assessment_CAMA_Residential_File 15: total and land value on the county's old base-year assessment,
# living area, year built, acres, condition, card) joined on parcel id to the public parcel layer (site address with
# city/state/ZIP, municipality, outline). One-unit residential parcels with a single card. Sales are left out (they do
# not match base-year values). County data notes bar redistributing the data in its original format; nothing is
# republished as is (logged in sources/checker-sources.md). Owner and mailing columns are never requested.
BERKS_CAMA = "https://services3.arcgis.com/dGYe1jDYrTw1wwpc/arcgis/rest/services/Berks_Assessment_CAMA_Residential_File/FeatureServer/15"
BERKS_PARCELS = "https://services3.arcgis.com/dGYe1jDYrTw1wwpc/arcgis/rest/services/Berks_County_Parcels/FeatureServer/0"  # the _Public view stopped answering queries Dec 18


def fetch_berks_pa(out: Path) -> int:
    from collections import Counter
    cards, many = {}, set()
    for r in table_rows(BERKS_CAMA, ["PARID", "CARD", "TOTCARDS", "TOTAL_VALUE", "LAND_VALUE", "SFLA", "YRBLT", "ACRES",
                                     "PHYCOND", "LUC", "LIVUNITS", "TAXYR"], where="SFLA > 0", oid="auto"):  # this layer's id field is "auto"
        k = str(r.get("PARID") or "").strip()
        if dollars(r.get("TOTCARDS")) > 1 or (k in cards and cards[k].get("CARD") != r.get("CARD")):
            many.add(k)
        cards[k] = r
    rows, seen, lucs = [], set(), Counter()
    for r in table_rows(BERKS_PARCELS, ["PROPID", "FULLSITEADDRESS", "MUNICIPALNAME"], geom=True):
        k = str(r.get("PROPID") or "").strip()
        c = cards.get(k)
        if not c or k in many or k in seen or not r.get("_pt"):
            continue
        luc = str(c.get("LUC") or "")
        lucs[luc[:3]] += 1
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("FULLSITEADDRESS") or "").upper().split()))
        value, size = dollars(c.get("TOTAL_VALUE")), dollars(c.get("SFLA"))
        if not luc.startswith("1") or dollars(c.get("LIVUNITS")) != 1 or not m or value <= 0 or size < 300:
            continue
        seen.add(k)
        city = " ".join(str(r.get("MUNICIPALNAME") or "").split()).title()
        land = dollars(c.get("LAND_VALUE"))
        row = co_row("Berks", k, m.group(1), m.group(2), "", city, "", "single family", value, size,
                     dollars(c.get("YRBLT")), None, r["_pt"], 1994,
                     land if 0 < land < value else 0, float(c.get("ACRES") or 0))
        row["COND_SCALE"] = cond_num(c.get("PHYCOND"))
        rows.append(row)
    for r, z in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
        r["ZIP"] = z
    print("  Berks LUC groups:", lucs.most_common(12))
    print(f"  Berks PA: {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Berks")))


STANDALONE["Berks PA"] = fetch_berks_pa


# York County, Pennsylvania: the York County Planning Commission's open parcel layer (arcweb1.ycpc.org OPEN_DATA/
# Parcels/MapServer/0) carries the assessment roll: appraised total and land value (APRTOTAL, APRLAND, on the 2006
# countywide reassessment base, market value as of July 1, 2004), residential living area, year built, style,
# grade and CDU condition, acres, site address. No city or ZIP: Census place and ZIP area of each parcel. Sales are
# left out, as for the other base-year counties. Owner, mailing and previous-owner columns are never requested.
YORK_PA = "https://arcweb1.ycpc.org/server/rest/services/OPEN_DATA/Parcels/MapServer/0"


def fetch_york_pa(out: Path) -> int:
    from collections import Counter
    rows, seen, kinds = [], set(), Counter()
    for r in table_rows(YORK_PA, ["PIDN", "SITE_ST_NO", "SITE_ST_DIR", "SITE_ST_NAME", "SITE_ST_SUF", "CLASS", "LUC",
                                  "ACRES", "STYLE", "RES_LIVING_AREA", "YRBLT", "APRLAND", "APRTOTAL", "GRADE", "CDU",
                                  "COMM_STRUC"], where="RES_LIVING_AREA > 0 AND APRTOTAL > 0", geom=True):
        cls, luc, style = str(r.get("CLASS") or "").strip().upper(), str(r.get("LUC") or "").strip(), \
            str(r.get("STYLE") or "").strip().upper()
        kinds[(cls, luc[:3], style[:14])] += 1
        pin, num = str(r.get("PIDN") or "").strip(), str(r.get("SITE_ST_NO") or "").strip()
        if not cls.startswith("R") or re.search(r"MOBILE|MANUF|DUPLEX|MULTI|APART|TRIPLEX", style) or \
                str(r.get("COMM_STRUC") or "").strip() or not pin or pin in seen or not num.isdigit() or not int(num) \
                or not r.get("_pt"):
            continue
        value, size, land = dollars(r.get("APRTOTAL")), dollars(r.get("RES_LIVING_AREA")), dollars(r.get("APRLAND"))
        if value <= 0 or size < 300:
            continue
        seen.add(pin)
        kind = "condo" if "CONDO" in style else "townhouse" if "TOWN" in style or "ROW" in style else "single family"
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("SITE_ST_DIR", "SITE_ST_NAME", "SITE_ST_SUF")).upper().split())
        row = co_row("York", pin, str(int(num)), street, "", "", "", kind, value, size, dollars(r.get("YRBLT")), None,
                     r["_pt"], 2006, land if 0 < land < value else 0,
                     float(r.get("ACRES") or 0) if kind == "single family" else 0)
        row["COND_SCALE"], row["GRADE_SCALE"] = cond_num(r.get("CDU")), grade_num(r.get("GRADE"))
        rows.append(row)
    pts = [(r["LON"], r["LAT"]) for r in rows]
    for r, z, c in zip(rows, zips_at(pts), places_at(pts, "42")):
        r["ZIP"], r["CTU_NAME"] = z, c or "York County"
    print("  York PA kinds:", kinds.most_common(25))
    print(f"  York PA: {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "York")))


STANDALONE["York PA"] = fetch_york_pa


# Cumberland County PA (Carlisle, Mechanicsburg, Camp Hill, Hampden and Silver Spring townships): the county's tax
# parcel layer (services1.arcgis.com/1Cfo0re3un0w6a30 Tax_Parcels/FeatureServer/0): total assessed value, land value,
# living area (SQFT), year built, site address and ZIP, and the year's total tax bill. Land use 101 = one family, 107 = fee
# simple condominium. Values are still on the 2010 base year (no countywide reassessment since), so recent sales run about
# 1.6x the value and are left out, as in York and Berks. Owner, subdivision and legal columns are never requested.
CUMBERLAND_PA = "https://services1.arcgis.com/1Cfo0re3un0w6a30/ArcGIS/rest/services/Tax_Parcels/FeatureServer/0"


def fetch_cumberland_pa(out: Path) -> int:
    rows, seen = [], set()
    for r in table_rows(CUMBERLAND_PA, ["PIN", "SITUS", "SITUS_ZIP", "LUC", "SQFT", "YEAR_BLT", "LAND_VAL", "TOTAL_VAL",
                                        "TOTALTAX", "CalcAcre"],
                        where="SQFT > 0 AND TOTAL_VAL > 0", page=2000, geom=True):
        luc = str(r.get("LUC") or "")
        kind = "single family" if "(101)" in luc else "condo" if "(107)" in luc else ""
        pin = " ".join(str(r.get("PIN") or "").split())
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("SITUS") or "").upper().split()))
        value, size = dollars(r.get("TOTAL_VAL")), dollars(r.get("SQFT"))
        if not kind or not pin or pin in seen or not m or not int(m.group(1)) or not r.get("_pt") or size < 300:
            continue
        seen.add(pin)
        land = dollars(r.get("LAND_VAL"))
        row = co_row("Cumberland", pin, str(int(m.group(1))), m.group(2), "", "", str(r.get("SITUS_ZIP") or "").strip(),
                     kind, value, size, dollars(r.get("YEAR_BLT")), None, r["_pt"], 2010,
                     land if 0 < land < value else 0, float(r.get("CalcAcre") or 0) if kind == "single family" else 0)
        row["TOTAL_TAX"] = dollars(r.get("TOTALTAX"))
        rows.append(row)
    pts = [(r["LON"], r["LAT"]) for r in rows]
    for r, z, c in zip(rows, zips_at(pts), places_at(pts, "42")):
        r["ZIP"], r["CTU_NAME"] = r["ZIP"] or z, c or "Cumberland County"
    print(f"  Cumberland PA: {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Cumberland")))


STANDALONE["Cumberland PA"] = fetch_cumberland_pa


# Upstate New York and the near suburbs: the NYS GIS Program Office's "NYS Tax Parcels Public" layer (2025 roll,
# services6.arcgis.com/EbVsqZ18sv1kVJ3k NYS_Tax_Parcels_Public/FeatureServer/1; Westchester as its own layer with the
# same columns), built from the county real property offices' rolls for the counties that share them. Full market
# value (assessed value over the town's equalization rate), living area, year built, building style, acres, town or
# city, site address and ZIP. No sales. Homes: class 210 (one family), 215 (one family with an apartment), 240/241
# (rural residence) and 250 (estate). Owner and mailing columns are never requested. Erie (Buffalo is built from the
# city's own roll) and Oswego (from the county's own layer) are left out here.
NYS_PARCELS = "https://services6.arcgis.com/EbVsqZ18sv1kVJ3k/arcgis/rest/services/NYS_Tax_Parcels_Public/FeatureServer/1"
NYS_OWN_LAYER = {"Westchester": "https://services6.arcgis.com/EbVsqZ18sv1kVJ3k/arcgis/rest/services/Westchester_County_Parcels/FeatureServer/0"}
NYS_COUNTIES = ["Albany", "Broome", "Cayuga", "Chautauqua", "Cortland", "Genesee", "Greene", "Hamilton", "Lewis",
                "Livingston", "Montgomery", "Oneida", "Onondaga", "Ontario", "Orange", "Otsego", "Putnam", "Rensselaer",
                "Rockland", "Schuyler", "Steuben", "Suffolk", "Sullivan", "Tioga", "Tompkins", "Ulster", "Warren",
                "Wayne", "Westchester", "Wyoming"]


def fetch_nys(county: str):
    def run(out: Path) -> int:
        from collections import Counter
        url = NYS_OWN_LAYER.get(county, NYS_PARCELS)
        where = "PROP_CLASS IN ('210','215','240','241','250') AND SQFT_LIVING > 0 AND FULL_MARKET_VAL > 0"
        if url == NYS_PARCELS:
            where = f"COUNTY_NAME = '{county}' AND " + where
        rows, seen, styles, years = [], set(), Counter(), Counter()
        for r in table_rows(url, ["SWIS_PRINT_KEY_ID", "CITYTOWN_NAME", "LOC_ST_NBR", "LOC_STREET", "LOC_UNIT", "LOC_ZIP",
                                  "PROP_CLASS", "LAND_AV", "TOTAL_AV", "FULL_MARKET_VAL", "YR_BLT", "SQFT_LIVING", "ACRES",
                                  "CALC_ACRES", "BLDG_STYLE_DESC", "ROLL_YR"], where=where, page=1000, geom=True):
            style = str(r.get("BLDG_STYLE_DESC") or "").strip()
            styles[style] += 1
            pin, num = str(r.get("SWIS_PRINT_KEY_ID") or "").strip(), str(r.get("LOC_ST_NBR") or "").strip()
            value, size = dollars(r.get("FULL_MARKET_VAL")), dollars(r.get("SQFT_LIVING"))
            if not pin or pin in seen or not num.isdigit() or not int(num) or not r.get("_pt") or size < 300 or value <= 0:
                continue
            seen.add(pin)
            kind = "condo" if "CONDO" in style.upper() else "townhouse" if "TOWN" in style.upper() or "ROW" in style.upper() \
                else "single family"
            total, land = dollars(r.get("TOTAL_AV")), dollars(r.get("LAND_AV"))
            land_full = round(land * value / total) if total > 0 and 0 < land < total else 0  # land at full value too
            vy = dollars(r.get("ROLL_YR")) or 2025
            years[vy] += 1
            acres = float(r.get("ACRES") or 0) or float(r.get("CALC_ACRES") or 0)
            row = co_row(county, pin, str(int(num)), " ".join(str(r.get("LOC_STREET") or "").upper().split()),
                         str(r.get("LOC_UNIT") or "").strip(), " ".join(str(r.get("CITYTOWN_NAME") or "").split()).title(),
                         str(r.get("LOC_ZIP") or "").strip()[:5], kind, value, size, dollars(r.get("YR_BLT")), None,
                         r["_pt"], vy, land_full, acres if kind == "single family" else 0)
            rows.append(row)
        # A few towns send the state their assessed values as "full market value" (no equalization), so their homes come
        # out at a small fraction of the rest (Ramapo, Clarkstown, White Plains...). Leave out any town whose median value
        # per square foot is under 35% of the median town's.
        by_town = {}
        for r in rows:
            by_town.setdefault(r["CTU_NAME"], []).append(r["EMV_TOTAL"] / r["FIN_SQ_FT"])
        mid = lambda a: sorted(a)[len(a) // 2]
        town_mid = {t: mid(v) for t, v in by_town.items()}
        floor = 0.35 * mid(list(town_mid.values())) if town_mid else 0
        low = {t for t, m in town_mid.items() if m < floor}
        if low:
            print(f"  {county} NY: leaving out towns with unequalized values: "
                  f"{sorted((t, len(by_town[t]), round(town_mid[t])) for t in low)}")
            rows = [r for r in rows if r["CTU_NAME"] not in low]
        need = [i for i, r in enumerate(rows) if not re.fullmatch(r"\d{5}", r["ZIP"] or "")]
        for i, z in zip(need, zips_at([(rows[i]["LON"], rows[i]["LAT"]) for i in need])):
            rows[i]["ZIP"] = z
        print(f"  {county} NY styles:", styles.most_common(12), "roll years:", dict(years))
        print(f"  {county} NY: {len(rows)} homes")
        return write_rows(out, split_big_cities(tidy_cities(rows, county)))
    return run


STANDALONE.update({f"{c} NY": fetch_nys(c) for c in NYS_COUNTIES})


# City of Buffalo, New York (Erie County): the city's 2026 final assessment roll on data.buffalony.gov (Socrata
# 4t8s-9yih, "Public Domain U.S. Government"): total and land value (full market value since the 2025 citywide
# reassessment), living area, year built, condition and grade, last deed date and price, latitude/longitude. One-family
# dwellings (class 210). Owner and mailing columns are never requested.
BUFFALO_NY = "https://data.buffalony.gov/resource/4t8s-9yih.csv"


def fetch_buffalo_ny(out: Path) -> int:
    rows, seen = [], set()
    for r in csv_query_rows(BUFFALO_NY, "sbl,house_number,street,zip_code_5_digit,land_value,total_value,total_living_area,"
                                        "year_built,acres,overall_condition_description,construction_grade,sale_price,"
                                        "deed_date,deed_type_code,latitude,longitude,roll",
                            "property_class_code = '210' AND total_living_area > 0", "sbl"):
        pin, num = str(r.get("sbl") or "").strip(), str(r.get("house_number") or "").strip()
        value, size = dollars(r.get("total_value")), dollars(r.get("total_living_area"))
        try:
            pt = (round(float(r["longitude"]), 6), round(float(r["latitude"]), 6))
        except (KeyError, TypeError, ValueError):
            pt = None
        if not pin or pin in seen or not num.isdigit() or not pt or value <= 0 or size < 300:
            continue
        seen.add(pin)
        d, p = any_date(r.get("deed_date")), dollars(r.get("sale_price"))
        sale = (d, p) if d and "2000" <= d < "9999" and p >= 10000 and str(r.get("deed_type_code") or "") == "W" else None
        land = dollars(r.get("land_value"))
        row = co_row("Erie", pin, num, " ".join(str(r.get("street") or "").upper().split()), "", "Buffalo",
                     str(r.get("zip_code_5_digit") or ""), "single family", value, size, dollars(r.get("year_built")),
                     sale, pt, 2026, land if 0 < land < value else 0, float(r.get("acres") or 0))
        row["COND_SCALE"], row["GRADE_SCALE"] = cond_num(r.get("overall_condition_description")), grade_num(r.get("construction_grade"))
        rows.append(row)
    print(f"  Buffalo NY: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Erie NY"] = fetch_buffalo_ny


# ---- Oswego County NY: the county's active tax parcel layer (parcelsActive_view): full market value, land assessed
# value, residential living area and year built, acres, municipality, site address, centroid lon/lat and the last
# sale. One-family classes (210, 215, 240, 241, 250). No sale qualification code (0.5-2x rule). Land is on the town's
# assessed scale, so it is kept only where assessed and market totals match. Owner and mailing fields never requested.
OSWEGO_NY = "https://services3.arcgis.com/0dC3T96jvK0z64NH/arcgis/rest/services/parcelsActive_view/FeatureServer/0"


def fetch_oswego_ny(out: Path) -> int:
    rows, seen = [], set()
    for r in table_rows(OSWEGO_NY, ["PRINT_KEY", "SWIS", "LOC_NUMBER", "LOC_STREET", "MUNI", "MARKET_VALUE", "TOTAL_AV",
                                    "LAND_AV", "RES_SFLA", "RES_YR_BUILT", "ACRES", "LAST_SALE_PRICE", "LAST_SALE_DATE",
                                    "PRP_CLS_CODE", "CENTROID_X", "CENTROID_Y"],
                        where="RES_SFLA > 0 AND PRP_CLS_CODE IN (210, 215, 240, 241, 250)"):
        pin = f"{r.get('SWIS') or ''} {r.get('PRINT_KEY') or ''}".strip()
        num = str(r.get("LOC_NUMBER") or "").strip()
        if not r.get("PRINT_KEY") or pin in seen or not num.isdigit() or not int(num) or not r.get("CENTROID_X"):
            continue
        seen.add(pin)
        value, total_av, land = dollars(r.get("MARKET_VALUE")), dollars(r.get("TOTAL_AV")), dollars(r.get("LAND_AV"))
        d, p = any_date(r.get("LAST_SALE_DATE")), dollars(r.get("LAST_SALE_PRICE"))
        row = co_row("Oswego", pin, str(int(num)), " ".join(str(r.get("LOC_STREET") or "").upper().split()), "",
                     " ".join(str(r.get("MUNI") or "").split()), "", "single family", value, dollars(r.get("RES_SFLA")),
                     dollars(r.get("RES_YR_BUILT")), (d, p) if d and p >= 10000 else None,
                     (round(float(r["CENTROID_X"]), 6), round(float(r["CENTROID_Y"]), 6)), 2026,
                     land if total_av == value and 0 < land < value else 0, float(r.get("ACRES") or 0))
        if value > 0 and row["FIN_SQ_FT"] >= 300:
            rows.append(row)
    for r, z in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
        r["ZIP"] = z
    print(f"  Oswego NY: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Oswego")))


STANDALONE["Oswego NY"] = fetch_oswego_ny


# Peoria County, Illinois: the county's Cadastral parcel layer (DP/Cadastral/FeatureServer/1) with assessment data:
# total and land assessed value (Illinois assesses at one third of market value, so values are multiplied by 3),
# living area, year built, effective year, condition (CDU), grade, acres, last sale (net selling price). Single-family
# and condo classes. Owner and mailing columns are never requested.
PEORIA_IL = "https://gis.peoriacounty.gov/arcgis/rest/services/DP/Cadastral/FeatureServer/1"


def fetch_peoria_il(out: Path) -> int:
    from collections import Counter
    rows, seen, kinds = [], set(), Counter()
    for r in table_rows(PEORIA_IL, ["PIN", "prop_street", "CITY", "PZIP", "PropClass", "year_built", "eff_year_built",
                                    "total_living_area", "gradeDesc", "cdu", "land_lot_value", "total_assessed_value",
                                    "Acres", "NET_SELLING_PRICE", "SALES_DATE"],
                        where="total_living_area > 300 AND total_assessed_value > 0", page=5000, geom=True):
        cls = str(r.get("PropClass") or "").strip().upper()
        kinds[cls] += 1
        kind = {"SINGLE-FAM": "single family", "CONDO": "condo"}.get(cls)
        pin = str(r.get("PIN") or "").strip()
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("prop_street") or "").upper().split()))
        if not kind or not pin or pin in seen or not m or not r.get("_pt"):
            continue
        seen.add(pin)
        value, land = 3 * dollars(r.get("total_assessed_value")), 3 * dollars(r.get("land_lot_value"))
        d, p = epoch_date(r.get("SALES_DATE")), dollars(r.get("NET_SELLING_PRICE"))
        row = co_row("Peoria", pin, m.group(1), m.group(2), "", " ".join(str(r.get("CITY") or "").split()).title(),
                     str(r.get("PZIP") or ""), kind, value, dollars(r.get("total_living_area")), dollars(r.get("year_built")),
                     (d, p) if d and p >= 10000 else None, r["_pt"], 2026, land if 0 < land < value else 0,
                     float(r.get("Acres") or 0) if kind == "single family" else 0)
        row["COND_SCALE"], row["GRADE_SCALE"] = cond_num(r.get("cdu")), grade_num(r.get("gradeDesc"))
        row["EFF_YEAR"] = eff_year(r.get("year_built"), r.get("eff_year_built"))
        rows.append(row)
    print("  Peoria classes:", kinds.most_common(6))
    print(f"  Peoria IL: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Peoria")))


STANDALONE["Peoria IL"] = fetch_peoria_il


# Linn County, Iowa (Marion, Hiawatha and the county outside Cedar Rapids, which has its own assessor): the County
# Assessor's residential building layer (AssessorCAMABuildingResidential: total and land value, living area, year built,
# grade, condition, occupancy, assessment year) and its comparable-sale layer (normal sales, price and date; no names).
# One dwelling per parcel. Owner columns are never requested.
LINN_IA = "https://services.arcgis.com/i14SLLmXo7Hn9vNc/arcgis/rest/services/AssessorCAMABuildingResidential/FeatureServer/0"
LINN_IA_SALES = "https://services.arcgis.com/i14SLLmXo7Hn9vNc/arcgis/rest/services/AssessorCAMAComparableSale/FeatureServer/0"
LINN_KINDS = {"SINGLE-FAMILY / OWNER OCCUPIED": "single family", "SINGLE-FAMILY / RENTAL UNIT": "single family",
              "CONDOMINIUM": "condo", "ZERO LOT LINE": "townhouse"}


def fetch_linn_ia(out: Path) -> int:
    from collections import Counter
    sales = {}
    try:
        for r in table_rows(LINN_IA_SALES, ["GPN", "SaleDate", "SalePrice", "SaleNUTC"]):
            k, d, p = str(r.get("GPN") or "").strip(), epoch_date(r.get("SaleDate")), dollars(r.get("SalePrice"))
            if str(r.get("SaleNUTC") or "").strip().upper() == "NORMAL" and d and p >= 10000 and d > sales.get(k, ("",))[0]:
                sales[k] = (d, p)
    except Exception as e:  # noqa: BLE001
        print("  Linn sales unavailable:", e)
    rows, seen, years = [], set(), Counter()
    for r in table_rows(LINN_IA, ["GPN", "BuildingIndex", "ParcelDwellingCount", "SiteStreetNumber", "SiteAddress",
                                  "SiteCity", "SiteZip", "Class", "Occupancy", "AssessmentYear", "ValueLand", "ValueTotal",
                                  "YearBuilt", "LivingArea", "Grade", "Condition"],
                        where="LivingArea > 0 AND ValueTotal > 0", geom=True):
        kind, pin = LINN_KINDS.get(str(r.get("Occupancy") or "").strip().upper()), str(r.get("GPN") or "").strip()
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("SiteAddress") or "").upper().split()))
        if not kind or not pin or pin in seen or not m or not r.get("_pt") or dollars(r.get("ParcelDwellingCount")) > 1 \
                or str(r.get("Class") or "").upper() != "RESIDENTIAL" or dollars(r.get("LivingArea")) < 300:
            continue
        seen.add(pin)
        value, land = dollars(r.get("ValueTotal")), dollars(r.get("ValueLand"))
        vy = dollars(r.get("AssessmentYear")) or 2026
        years[vy] += 1
        row = co_row("Linn", pin, m.group(1), m.group(2), "", " ".join(str(r.get("SiteCity") or "").split()).title(),
                     str(r.get("SiteZip") or ""), kind, value, dollars(r.get("LivingArea")), dollars(r.get("YearBuilt")),
                     sales.get(pin), r["_pt"], vy, land if 0 < land < value else 0)
        row["COND_SCALE"] = cond_num(r.get("Condition"))
        rows.append(row)
    print("  Linn value years:", dict(years), "sales:", len(sales))
    print(f"  Linn IA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Linn")))


STANDALONE["Linn IA"] = fetch_linn_ia


# ---- Iowa City IA (Johnson County): the Iowa City Assessor's house layer (CityAssessor/PublicIowaCityMap/MapServer
# /17): full total and land value, above-ground living area, year built, condition, occupancy type, site address,
# lat/lon. Sales from the yearly sales layers (/4 2026, /5 2025, /6 2024): NUTC 0 ("Normal") one-parcel sales only.
# Owner, deed holder, buyer and seller columns are never requested.
IOWA_CITY_IA = "https://gis.johnsoncountyiowa.gov/arcgis/rest/services/CityAssessor/PublicIowaCityMap/MapServer"
IOWA_CITY_KINDS = {"SINGLE-FAMILY / OWNER OCCUPIED": "single family", "SINGLE-FAMILY / RENTAL UNIT": "single family",
                   "ZERO LOT LINE": "condo", "CONDOMINIUM": "condo"}


def fetch_iowa_city_ia(out: Path) -> int:
    sales = {}
    for layer in (6, 5, 4):
        for r in offset_rows(f"{IOWA_CITY_IA}/{layer}", ["PPN", "SALEDATE", "SALEAMT", "NUTC", "MULTIPARCEL"],
                             "NUTC = 0 AND SALEAMT >= 10000", "PPN", page=2000):
            d = any_date(r.get("SALEDATE"))
            if d and not r.get("MULTIPARCEL") and d >= sales.get(str(r.get("PPN")).strip(), ("",))[0]:
                sales[str(r.get("PPN")).strip()] = (d, dollars(r.get("SALEAMT")))
    print(f"  Iowa City normal sales 2024-2026: {len(sales)}")
    rows, seen = [], set()
    for r in offset_rows(f"{IOWA_CITY_IA}/17", ["PPN", "PropertyAddress", "ZipCode", "TotalValue_Full", "LandValue_Full",
                                                "TLA", "YEARBUILT", "CONDITION", "OCCTYPE", "Lat_DD", "Long_DD"],
                         "TLA > 0", "PPN", page=2000):
        kind = IOWA_CITY_KINDS.get(str(r.get("OCCTYPE") or "").strip().upper())
        pin = str(r.get("PPN") or "").strip()
        m = re.match(r"(\d+)\s+(\S.*?)(?:\s+UNIT\s+(\S+))?$", " ".join(str(r.get("PropertyAddress") or "").upper().split()))
        if not kind or not pin or pin in seen or not m or not r.get("Lat_DD") or not r.get("Long_DD"):
            continue
        seen.add(pin)
        value, land = dollars(r.get("TotalValue_Full")), dollars(r.get("LandValue_Full"))
        row = co_row("Johnson", pin, m.group(1), m.group(2), m.group(3) or "", "Iowa City", str(r.get("ZipCode") or ""),
                     kind, value, dollars(r.get("TLA")), dollars(r.get("YEARBUILT")), sales.get(pin),
                     (round(float(r["Long_DD"]), 6), round(float(r["Lat_DD"]), 6)), 2026, land if 0 < land < value else 0)
        row["COND_SCALE"] = cond_num(r.get("CONDITION"))
        if value > 0 and row["FIN_SQ_FT"] >= 300:
            rows.append(row)
    print(f"  Iowa City IA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, rows)


STANDALONE["Johnson IA"] = fetch_iowa_city_ia


# Jackson County, Missouri (Kansas City, Independence, Lee's Summit): the county's parcel layer joined to its Tyler
# appraisal data (Parcel_Information layer 1): market value (2025 reassessment, tax year 2026), living area, year built,
# acres, condition (CDU) and grade, address. Single-family residences and condos (LUC 1110, 1112). Sales from the
# county's sales verification table (price, date; buyer and seller columns never requested). Owner columns are never
# requested.
JACKSON_MO = "https://services3.arcgis.com/4LOAHoFXfea6Y3Et/arcgis/rest/services/Parcel_Information/FeatureServer/1"
JACKSON_MO_SALES = "https://services3.arcgis.com/4LOAHoFXfea6Y3Et/arcgis/rest/services/SalesVerification/FeatureServer/0"
JACKSON_CITIES = ["KANSAS CITY", "INDEPENDENCE", "LEES SUMMIT", "LEE'S SUMMIT", "BLUE SPRINGS", "RAYTOWN", "GRANDVIEW",
                  "GRAIN VALLEY", "OAK GROVE", "SUGAR CREEK", "BUCKNER", "GREENWOOD", "LAKE LOTAWANA", "LONE JACK",
                  "LAKE TAPAWINGO", "RIVER BEND", "SIBLEY", "LEVASY", "BLUE SUMMIT", "LAKE WINNEBAGO", "UNINCORPORATED"]


def fetch_jackson_mo(out: Path) -> int:
    from collections import Counter
    sales = {}
    try:
        for r in table_rows(JACKSON_MO_SALES, ["parcel_id", "sale_date", "sale_price"]):
            d, p = any_date(r.get("sale_date")) or epoch_date(r.get("sale_date")), dollars(r.get("sale_price"))
            k = str(r.get("parcel_id") or "").strip()
            if d and p >= 10000 and d > sales.get(k, ("",))[0]:
                sales[k] = (d, p)
    except Exception as e:  # noqa: BLE001
        print("  Jackson sales unavailable:", e)
    rows, seen, places = [], set(), Counter()
    cities = sorted(JACKSON_CITIES, key=len, reverse=True)
    for r in table_rows(JACKSON_MO, ["PARID", "PARCEL_ADDRESS", "LUC", "ACRES_1", "SFLA", "CDU", "GRADE", "YRBLT",
                                     "EFFYR", "YRREMOD", "MKTVAL", "TAXYR"], where="LUC IN ('1110', '1112')", geom=True):
        pin = str(r.get("PARID") or "").strip()
        text = " ".join(str(r.get("PARCEL_ADDRESS") or "").upper().split())
        m = re.match(r"(\d+)\s+(.+?),\s*MO\s*(\d{5})?", text)
        value, size = dollars(r.get("MKTVAL")), dollars(r.get("SFLA"))
        if not pin or pin in seen or not m or not r.get("_pt") or value <= 0 or size < 300:
            continue
        rest, city = m.group(2), ""
        for c in cities:
            if rest.endswith(" " + c):
                rest, city = rest[: -len(c) - 1].strip(), c
                break
        if not city:
            continue
        seen.add(pin)
        city = "" if city == "UNINCORPORATED" else "Lee's Summit" if city in ("LEES SUMMIT", "LEE'S SUMMIT") else city.title()
        places[city] += 1
        kind = "condo" if r.get("LUC") == "1112" else "single family"
        unit = ""
        u = re.match(r"(.+?)\s+(\d+[A-Z]?|[A-Z])$", rest) if kind == "condo" else None
        if u:
            rest, unit = u.group(1), u.group(2)
        row = co_row("Jackson", pin, m.group(1), rest, unit, city, m.group(3) or "", kind, value, size,
                     dollars(r.get("YRBLT")), sales.get(pin), r["_pt"], 2025, 0,
                     float(r.get("ACRES_1") or 0) if kind == "single family" else 0)
        row["COND_SCALE"], row["GRADE_SCALE"] = cond_num(r.get("CDU")), grade_num(r.get("GRADE"))
        row["EFF_YEAR"] = eff_year(r.get("YRBLT"), r.get("EFFYR"), r.get("YRREMOD"))
        rows.append(row)
    print("  Jackson places:", places.most_common(10))
    print(f"  Jackson MO: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Jackson")))


STANDALONE["Jackson MO"] = fetch_jackson_mo


# Montgomery County, Pennsylvania: the county's December 2025 parcel file on PASDA (the state's spatial data
# clearinghouse, MontgomeryCounty MapServer 14): assessed value on the county's 1996 base year, finished living area,
# year built, land area, municipality, site address, estimated county, municipal and school taxes. Residential class,
# one living unit. Sale prices are left out: set beside 1996 base-year values they would always look higher. Owner and
# mailing columns are never requested.
MONTGOMERY_PA = "https://services.pasda.psu.edu/server/rest/services/pasda/MontgomeryCounty/MapServer/14"


def fetch_montgomery_pa(out: Path) -> int:
    rows, seen = [], set()
    for r in table_rows(MONTGOMERY_PA, ["PARCEL", "LOC_NO", "LOC_DIR", "LOC_STR", "LOC_SUF", "LOC_UNITNO", "LOC_ZIP1_Z",
                                        "Muni_Name", "TOTAL_APPR", "SFLA", "YEAR_BUILT", "YR_REM", "LAND_ACRES",
                                        "LIV_UNITS", "LAND_USE", "EST_CO_TAX", "EST_MUNI_T", "EST_SCH_TA"],
                        where="CLASS = 'R' AND SFLA > 0 AND TOTAL_APPR > 0", geom=True):
        pin, num = str(r.get("PARCEL") or "").strip(), dollars(r.get("LOC_NO"))
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("LOC_DIR", "LOC_STR", "LOC_SUF")).upper().split())
        value, size = dollars(r.get("TOTAL_APPR")), dollars(r.get("SFLA"))
        if not pin or pin in seen or not num or not street or not r.get("_pt") or size < 300 \
                or str(r.get("LIV_UNITS") or "1").strip() not in ("1", ""):
            continue
        seen.add(pin)
        unit = str(r.get("LOC_UNITNO") or "").strip()
        kind = "condo" if unit or str(r.get("LAND_USE") or "").startswith("13") else "single family"
        row = co_row("Montgomery", pin, str(num), street, unit, " ".join(str(r.get("Muni_Name") or "").split()).title(),
                     str(r.get("LOC_ZIP1_Z") or ""), kind, value, size, dollars(r.get("YEAR_BUILT")), None, r["_pt"],
                     1996, 0, float(r.get("LAND_ACRES") or 0) if kind == "single family" else 0)
        row["TOTAL_TAX"] = sum(dollars(r.get(k)) for k in ("EST_CO_TAX", "EST_MUNI_T", "EST_SCH_TA"))
        row["EFF_YEAR"] = eff_year(r.get("YEAR_BUILT"), r.get("YR_REM"))
        rows.append(row)
    print(f"  Montgomery PA: {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Montgomery")))


STANDALONE["Montgomery PA"] = fetch_montgomery_pa


# Clark County, Washington (Vancouver): the county's public tax lot layer (gis.clark.wa.gov ClarkView_Public
# TaxlotsPublic, refreshed weekly): market value for tax year 2027 (valued 2026) with land and building parts, building
# square feet, year built and effective year, condition, acres, situs address, last sale. Owner names are removed by
# the county. Residential and condo parcels with one building.
CLARK_WA = "https://gis.clark.wa.gov/arcgisfed/rest/services/ClarkView_Public/TaxlotsPublic/MapServer/0"


def fetch_clark_wa(out: Path) -> int:
    from collections import Counter
    rows, seen, classes = [], set(), Counter()
    for r in table_rows(CLARK_WA, ["Prop_id", "BLDGSQFT", "UNITS", "MktTotVal", "MktLandVal", "BldgYrBlt", "BldgEffYrBlt",
                                   "BldgCond", "BldgCount", "AssrAc", "SitusHsNum", "SitusStDir", "SitusStName",
                                   "SitusStType", "SitusUnit", "SitusCity", "SitusZip1", "SaleDate", "SaleAmount",
                                   "PropertyUseClass", "Pt2Desc", "AvYear"],
                        where="BLDGSQFT > 0 AND MktTotVal > 0", geom=True):
        cls, use = str(r.get("PropertyUseClass") or ""), str(r.get("Pt2Desc") or "").upper()
        classes[(cls, use[:30])] += 1
        if "RESID" not in cls.upper() and "CONDO" not in cls.upper():
            continue
        if re.search(r"MOBILE|MANUF|DUPLEX|TRIPLEX|FOURPLEX|MULTI|APART|VACANT", use) or dollars(r.get("BldgCount")) > 1:
            continue
        pin, num = str(r.get("Prop_id") or ""), dollars(r.get("SitusHsNum"))
        street = " ".join(" ".join(str(r.get(k) or "") for k in ("SitusStDir", "SitusStName", "SitusStType")).upper().split())
        value, size = dollars(r.get("MktTotVal")), dollars(r.get("BLDGSQFT") or r.get("BldgSqft"))  # the server answers as BldgSqft
        if pin in seen or not num or not street or not r.get("_pt") or size < 300:
            classes[("skip", f"num={bool(num)} street={bool(street)} pt={bool(r.get('_pt'))} size={size >= 300}")] += 1
            continue
        seen.add(pin)
        kind = "condo" if "CONDO" in cls.upper() or "CONDO" in use else "single family"
        d = epoch_date(r.get("SaleDate"))
        sale = (d, dollars(r.get("SaleAmount"))) if d and dollars(r.get("SaleAmount")) >= 10000 else None
        land = dollars(r.get("MktLandVal"))
        city = " ".join(str(r.get("SitusCity") or "").split()).title()
        row = co_row("Clark", pin, str(num), street, str(r.get("SitusUnit") or "").strip(), city or "Clark County",
                     str(r.get("SitusZip1") or ""), kind, value, size, dollars(r.get("BldgYrBlt")), sale, r["_pt"],
                     dollars(r.get("AvYear")) or 2026, land if 0 < land < value else 0,
                     float(r.get("AssrAc") or 0) if kind == "single family" else 0)
        row["COND_SCALE"] = cond_num(str(r.get("BldgCond") or "").split(" - ")[0])
        row["EFF_YEAR"] = eff_year(r.get("BldgYrBlt"), r.get("BldgEffYrBlt"))
        rows.append(row)
    print("  Clark classes:", classes.most_common(15))
    print(f"  Clark WA: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Clark")))


STANDALONE["Clark WA"] = fetch_clark_wa


# Utah: the state's parcel layers with county assessor data (UGRC "LIR" parcels, services1.arcgis.com/99lidPhWCzftIe9K,
# one per county): total and land market value, building square feet, year built and effective year, acres, site
# address and city. One house per parcel only. No sales (Utah does not disclose sale prices) and no ZIP (placed in
# Census ZIP areas). Values are as of January 1, 2026, for 2026 taxes.
UTAH_LIR = "https://services1.arcgis.com/99lidPhWCzftIe9K/arcgis/rest/services/Parcels_{}_LIR/FeatureServer/0"
UTAH_COUNTIES = {"Salt Lake": "SaltLake", "Utah": "Utah", "Davis": "Davis", "Washington": "Washington",
                 "Cache": "Cache", "Tooele": "Tooele", "Iron": "Iron", "Wasatch": "Wasatch", "Box Elder": "BoxElder",
                 "Uintah": "Uintah", "Emery": "Emery", "San Juan": "SanJuan"}
# Added Jan 2 2027: Uintah, Emery, San Juan (under 15% of their residential rows are buildings under 600 sq ft).
# Garfield (layer last updated Oct 2025) and Rich (values far below Bear Lake prices) passed that test but are left out. Left out for the same shed problem as Weber: Morgan, Beaver, Millard, Sanpete, Kane, Wayne, Daggett,
# Sevier, Duchesne, Piute, Carbon (27-51% of rows under 600 sq ft); Juab and Grand have no building square feet.
# Left out: Weber (its BLDG_SQFT is one row per outbuilding, mostly sheds and garages of 80-300 sq ft, not the house)
# and Summit (no building square feet at all), checked Dec 19 2026.


def fetch_utah(county: str):
    def fetch(out: Path) -> int:
        from collections import Counter
        from datetime import datetime, timezone
        rows, seen, types, asof = [], {}, Counter(), Counter()
        url = UTAH_LIR.format(UTAH_COUNTIES[county])
        have = {f["name"] for f in get_json(url, {"f": "json"}).get("fields", [])}  # PROP_TYPE: Salt Lake only
        for r in table_rows(url, [f for f in ["PARCEL_ID", "PARCEL_ADD", "PARCEL_CITY", "TOTAL_MKT_VALUE", "LAND_MKT_VALUE",
                                              "PARCEL_ACRES", "PROP_CLASS", "PROP_TYPE", "HOUSE_CNT", "BLDG_SQFT", "BUILT_YR",
                                              "EFFBUILT_YR", "CURRENT_ASOF"] if f in have],
                            where="PROP_CLASS = 'Residential' AND BLDG_SQFT > 0", page=2000, geom=True):
            ptype = str(r.get("PROP_TYPE") or "").upper()
            types[ptype] += 1
            if r.get("CURRENT_ASOF"):
                asof[datetime.fromtimestamp(int(r["CURRENT_ASOF"]) / 1000, timezone.utc).strftime("%Y-%m")] += 1
            pin = str(r.get("PARCEL_ID") or "").strip()
            value, size = dollars(r.get("TOTAL_MKT_VALUE")), dollars(r.get("BLDG_SQFT"))
            m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("PARCEL_ADD") or "").upper().split()))
            if not m or not r.get("_pt") or value <= 0 or size < 300 or str(r.get("HOUSE_CNT") or "1") not in ("1", "", "None") \
                    or any(w in ptype for w in ("DUPLEX", "APART", "MULTI", "MOBILE", "VACANT")):
                continue
            if pin in seen:  # a parcel listed more than once: keep its largest building (the house, not a garage)
                if size > rows[seen[pin]]["FIN_SQ_FT"]:
                    rows[seen[pin]] = None
                else:
                    continue
            kind = "condo" if "CONDO" in ptype or "TOWN" in ptype else "single family"
            row = co_row(county, pin, m.group(1), m.group(2), "", " ".join(str(r.get("PARCEL_CITY") or "").split()).title(),
                         "", kind, value, size, dollars(r.get("BUILT_YR")), None, r["_pt"], 2026,
                         dollars(r.get("LAND_MKT_VALUE")), float(r.get("PARCEL_ACRES") or 0) if kind == "single family" else 0)
            row["EFF_YEAR"] = eff_year(r.get("BUILT_YR"), r.get("EFFBUILT_YR"))
            seen[pin] = len(rows)
            rows.append(row)
        rows = [r for r in rows if r is not None]
        for r, zc in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
            r["ZIP"] = zc
        print(f"  {county} UT types:", types.most_common(10), "as of:", asof.most_common(3))
        print(f"  {county} UT: {len(rows)} homes")
        return write_rows(out, split_big_cities(tidy_cities(rows, county)))
    return fetch


STANDALONE.update({f"{name} UT": fetch_utah(name) for name in UTAH_COUNTIES})


# Portland area, Oregon (Multnomah, Washington, Clackamas): Metro's RLIS tax lots layer (services2.arcgis.com/
# McQ0OlIABe29rJJy Taxlots_with_Right_of_Way_Public, layer 3): real market value (TOTALVAL) with its land part,
# building square feet, year built, acres, site address, last sale (month only). Single-family lots (LANDUSE SFR).
# Points from the layer's state plane coordinates (EPSG 2913). No sale qualification code: sales between half and twice
# the value only. Oregon taxes follow the capped assessed value, not this market value.
RLIS_OR = "https://services2.arcgis.com/McQ0OlIABe29rJJy/ArcGIS/rest/services/Taxlots_with_Right_of_Way_Public/FeatureServer/3"
RLIS_COUNTIES = {"Multnomah": "M", "Washington": "W", "Clackamas": "C"}


def fetch_rlis_or(county: str):
    def fetch(out: Path) -> int:
        from datetime import date as _date
        from pyproj import Transformer
        plane = Transformer.from_crs(2913, 4326, always_xy=True)
        now = _date.today().strftime("%Y%m")
        rows, seen = [], set()
        for r in table_rows(RLIS_OR, ["TLID", "SITEADDR", "SITECITY", "SITEZIP", "BLDGSQFT", "A_T_ACRES", "YEARBUILT",
                                      "SALEDATE", "SALEPRICE", "X_COORD", "Y_COORD", "LANDVAL", "TOTALVAL", "HAS_MANY"],
                            where=f"COUNTY = '{RLIS_COUNTIES[county]}' AND LANDUSE = 'SFR' AND BLDGSQFT > 0", oid="FID",
                            page=2000):
            pin = str(r.get("TLID") or "").strip()
            value, size = dollars(r.get("TOTALVAL")), dollars(r.get("BLDGSQFT"))
            m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("SITEADDR") or "").upper().split()))
            if pin in seen or not m or value <= 0 or size < 300 or not r.get("X_COORD") or dollars(r.get("HAS_MANY")):
                continue
            seen.add(pin)
            lon, lat = plane.transform(float(r["X_COORD"]), float(r["Y_COORD"]))
            sd = str(r.get("SALEDATE") or "").strip()
            sale = (f"{sd[:4]}-{sd[4:6]}-01", dollars(r.get("SALEPRICE"))) if re.fullmatch(r"\d{6}", sd) and sd <= now else None
            rows.append(co_row(county, pin, m.group(1), m.group(2), "", " ".join(str(r.get("SITECITY") or "").split()).title(),
                               str(r.get("SITEZIP") or ""), "single family", value, size, dollars(r.get("YEARBUILT")), sale,
                               (round(lon, 6), round(lat, 6)), 2026, dollars(r.get("LANDVAL")), float(r.get("A_T_ACRES") or 0)))
        print(f"  {county} OR: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
        return write_rows(out, split_big_cities(tidy_cities(rows, county)))
    return fetch


STANDALONE.update({f"{name} OR": fetch_rlis_or(name) for name in RLIS_COUNTIES})


# Deschutes County, Oregon (Bend, Redmond): the county's open assessor tables (maps.deschutes.org OpenData/TablesFD):
# tax lot shapes (0), account site address (1), improvements with size and year built (2), real market values (3) and
# the two newest sales with the county's reject code (9; seller and buyer columns never requested).
DESCHUTES = "https://maps.deschutes.org/arcgis/rest/services/OpenData/TablesFD/MapServer"


def fetch_deschutes_or(out: Path) -> int:
    from collections import Counter
    pts = {str(r.get("TAXLOT") or "").strip(): r["_pt"] for r in table_rows(f"{DESCHUTES}/0", ["TAXLOT"], geom=True, page=1000)
           if r["_pt"]}
    print(f"  Deschutes: {len(pts)} tax lot points")
    vals = {str(r.get("Taxlot") or "").strip(): r for r in table_rows(f"{DESCHUTES}/3", ["Taxlot", "RMV_Land", "RMV_Total"], page=1000)}
    sales, codes = {}, Counter()
    for r in table_rows(f"{DESCHUTES}/9", ["Taxlot", "Reject_Code_1", "Reject_Description_1", "Total_Sales_Price_1",
                                           "Sales_Date_1"], page=1000):
        d, price = any_date(r.get("Sales_Date_1")), dollars(r.get("Total_Sales_Price_1"))
        code = str(r.get("Reject_Code_1") or "").strip()
        if d and price > 1000:
            codes[(code, str(r.get("Reject_Description_1") or "")[:30])] += 1
            if code in ("30", "33", "34"):  # unconfirmed, confirmed, confirmed adjusted (the rest are related, multi, distress...)
                sales[str(r.get("Taxlot") or "").strip()] = (d, price)
    print(f"  Deschutes: sale codes {codes.most_common(12)}; {len(sales)} usable sales")
    addr = {str(r.get("TaxLot") or "").strip(): r for r in table_rows(
        f"{DESCHUTES}/1", ["TaxLot", "House_Number", "Direction", "Street_Name", "Street_Type", "Unit_Number", "City", "Zip"], page=1000)}
    classes, descs, why, rows = Counter(), Counter(), Counter(), []
    for r in table_rows(f"{DESCHUTES}/2", ["Taxlot", "Land_Size_Acres", "Year_Appr", "Property_Class", "Stat_Class_Desc_1",
                                          "Total_Sqft_1", "Year_Built_1", "impr_ID_2", "Total_Sqft_2"], page=1000):
        lot = str(r.get("Taxlot") or "").strip()
        pc = str(r.get("Property_Class") or "").strip()
        desc = str(r.get("Stat_Class_Desc_1") or "").upper()
        classes[pc] += 1
        if not re.fullmatch(r"[14]\d1", pc):
            why["not improved residential"] += 1
            continue
        descs[desc] += 1
        if any(w in desc for w in ("MANUF", "MOBILE", "PLEX", "MULTI", "APART")) or dollars(r.get("Total_Sqft_2")) > 0:
            why["manufactured, multi-unit or second house"] += 1
            continue
        a, v, pt = addr.get(lot), vals.get(lot), pts.get(lot)
        size = dollars(r.get("Total_Sqft_1"))
        if not a or not v or not pt or size < 300:
            why["no address, value, point or size"] += 1
            continue
        num = str(a.get("House_Number") or "").strip()
        street = " ".join(str(x or "").strip() for x in (a.get("Direction"), a.get("Street_Name"), a.get("Street_Type")) if str(x or "").strip()).upper()
        if not num.isdigit() or not street:
            why["no site address"] += 1
            continue
        kind = "condo" if "CONDO" in desc or "TOWN" in desc else "single family"
        rows.append(co_row("Deschutes", lot, num, street, str(a.get("Unit_Number") or "").strip(),
                           " ".join(str(a.get("City") or "").split()).title(), str(a.get("Zip") or ""), kind,
                           dollars(v.get("RMV_Total")), size, dollars(r.get("Year_Built_1")), sales.get(lot), pt, 2026,
                           dollars(v.get("RMV_Land")), float(r.get("Land_Size_Acres") or 0) if kind == "single family" else 0))
    print(f"  Deschutes: classes {classes.most_common(12)}; types {descs.most_common(10)}; left out {dict(why)}")
    print(f"  Deschutes OR: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Deschutes")))


STANDALONE["Deschutes OR"] = fetch_deschutes_or


# Jackson County, Oregon (Medford, Ashland): the county's public property layers (jcportal.jacksoncountyor.gov):
# Taxlots2 (site address, land real market value, property class, acres; its city/ZIP columns are the owner's mailing
# address and are not used) and Improvements (building real market value, total square feet, year built), by ACCOUNT.
JACKSON_OR = "https://jcportal.jacksoncountyor.gov/server/rest/services/Property"


def fetch_jackson_or(out: Path) -> int:
    from collections import Counter, defaultdict
    imps = defaultdict(list)
    for r in table_rows(f"{JACKSON_OR}/Improvements/FeatureServer/0", ["ACCOUNT", "STATCLASS", "YEARBUILT", "YEARBUILTEFFECTIVE",
                                                                        "TOTALSF", "RMV"]):
        if dollars(r.get("TOTALSF")) > 0:
            imps[str(r.get("ACCOUNT") or "").strip()].append(r)
    classes, why, rows, seen = Counter(), Counter(), [], set()
    for r in table_rows(f"{JACKSON_OR}/Taxlots2/FeatureServer/1", ["ACCOUNT", "PROPCLASS", "SITEADD", "ADDRESSNUM", "ACREAGE",
                                                                    "IMPRMV", "LANDRMV"], geom=True):
        acct = str(r.get("ACCOUNT") or "").strip()
        pc = str(r.get("PROPCLASS") or "").strip()
        classes[pc] += 1
        if acct in seen or not re.fullmatch(r"[14]\d1", pc):
            why["not improved residential"] += 1
            continue
        seen.add(acct)
        b = imps.get(acct, [])
        if len(b) != 1:
            why[f"{min(len(b), 2)} buildings"] += 1
            continue
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("SITEADD") or "").upper().split()))
        # The Improvements layer's RMV is the building's market value; Taxlots2's IMPRMV is often far lower (checked on
        # sample Medford homes Jan 1 2027), so the value is the building RMV plus the lot's land RMV.
        value = dollars(b[0].get("RMV")) + dollars(r.get("LANDRMV"))
        size = dollars(b[0].get("TOTALSF"))
        if not m or not r["_pt"] or value <= 0 or size < 300:
            why["no address, point, value or size"] += 1
            continue
        row = co_row("Jackson", acct, m.group(1), m.group(2), "", "", "", "single family", value, size,
                     dollars(b[0].get("YEARBUILT")), None, r["_pt"], 2026, dollars(r.get("LANDRMV")), float(r.get("ACREAGE") or 0))
        row["EFF_YEAR"] = eff_year(b[0].get("YEARBUILT"), b[0].get("YEARBUILTEFFECTIVE"))
        rows.append(row)
    pts = [(x["LON"], x["LAT"]) for x in rows]
    for row, city, zc in zip(rows, places_at(pts, "41"), zips_at(pts)):
        row["CTU_NAME"], row["ZIP"] = (city or "").title(), zc
    print(f"  Jackson OR: classes {classes.most_common(12)}; left out {dict(why)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Jackson")))


STANDALONE["Jackson OR"] = fetch_jackson_or


# Josephine County, Oregon (Grants Pass): the county's public tax lot layer (services3.arcgis.com/qwqIu50nUr6wRrbz
# JoCo_Taxlot): real market value with its land part, living area, year built, property class, site address, last sale.
# Owner and mailing columns are never requested. Sales typed GS (good sale) only. The layer is not refreshed often.
JOSEPHINE_OR = "https://services3.arcgis.com/qwqIu50nUr6wRrbz/arcgis/rest/services/JoCo_Taxlot/FeatureServer/0"
JOSEPHINE_YEAR = 2024  # the layer's newest sale is Feb 2025 (checked Jan 1 2027): its values are the 2024-25 roll


def fetch_josephine_or(out: Path) -> int:
    from collections import Counter
    classes, stypes, newest, why, rows, seen = Counter(), Counter(), "", Counter(), [], set()
    for r in table_rows(JOSEPHINE_OR, ["ACCOUNT", "PROP_CLASS", "ST_NO", "SITUS_PREF", "ST_NAME", "SITUS_SUFF", "SITUS_CITY",
                                       "SITUS_ZIP", "RMV", "LAND_MKT", "ACREAGE", "YR_BLT", "LIVING_ARE", "MH_VALUE",
                                       "SALE_DATE", "SALE_PRICE", "SALE_TYPE", "Latitude", "Longitude"], oid="FID", geom=True):
        acct = str(r.get("ACCOUNT") or "").strip()
        pc = str(r.get("PROP_CLASS") or "").strip()
        classes[pc] += 1
        if acct in seen or not re.fullmatch(r"[14]\d1", pc) or dollars(r.get("MH_VALUE")) > 0:
            why["not improved residential"] += 1
            continue
        seen.add(acct)
        num = str(r.get("ST_NO") or "").strip()
        street = " ".join(str(r.get(k) or "").strip() for k in ("SITUS_PREF", "ST_NAME", "SITUS_SUFF") if str(r.get(k) or "").strip()).upper()
        value, size = dollars(r.get("RMV")), dollars(r.get("LIVING_ARE"))
        pt = r["_pt"]
        if not pt and r.get("Longitude") and r.get("Latitude"):
            pt = (round(float(r["Longitude"]), 6), round(float(r["Latitude"]), 6))
        if not num.isdigit() or not street or not pt or value <= 0 or size < 300:
            why["no address, point, value or size"] += 1
            continue
        d = any_date(r.get("SALE_DATE"))
        stypes[str(r.get("SALE_TYPE") or "").strip()] += 1
        newest = max(newest, d or "")
        good = str(r.get("SALE_TYPE") or "").strip().upper() == "GS"
        sale = (d, dollars(r.get("SALE_PRICE"))) if d and good and dollars(r.get("SALE_PRICE")) > 1000 else None
        rows.append(co_row("Josephine", acct, num, street, "", " ".join(str(r.get("SITUS_CITY") or "").split()).title(),
                           str(r.get("SITUS_ZIP") or ""), "single family", value, size, dollars(r.get("YR_BLT")), sale, pt,
                           JOSEPHINE_YEAR, dollars(r.get("LAND_MKT")), float(r.get("ACREAGE") or 0)))
    print(f"  Josephine OR: classes {classes.most_common(10)}; sale types {stypes.most_common(8)}; newest sale {newest}; "
          f"left out {dict(why)}; {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Josephine")))


STANDALONE["Josephine OR"] = fetch_josephine_or


# Crook County, Oregon (Prineville): the county's open tax lot tables (gis.crookcountyor.gov OpenData/TaxlotandTables):
# 0 tax lot shapes, 1 property class, 3 improvements (one row per floor; TOTAL_SQFT per improvement), 6 sales (grantor
# and grantee never requested; no qualification code, so sales between half and twice the value only), 7 site addresses,
# 10 real market values.
CROOK_OR = "https://gis.crookcountyor.gov/server/rest/services/OpenData/TaxlotandTables/MapServer"


def fetch_crook_or(out: Path) -> int:
    from collections import Counter, defaultdict
    key = lambda v: str(v or "").strip()
    pts = {key(r.get("MapTaxlot")): r["_pt"] for r in table_rows(f"{CROOK_OR}/0", ["MapTaxlot"], geom=True) if r["_pt"]}
    pclass = {key(r.get("MAPTAXLOT")): key(r.get("PROP_CLASS")) for r in table_rows(f"{CROOK_OR}/1", ["MAPTAXLOT", "PROP_CLASS"])}
    vals, years = {}, Counter()
    for r in table_rows(f"{CROOK_OR}/10", ["MAPTAXLOT", "RMV_LAND", "RMV_TOTAL", "TAX_YEAR"]):
        years[key(r.get("TAX_YEAR"))] += 1
        vals[key(r.get("MAPTAXLOT"))] = r
    houses = defaultdict(dict)
    for r in table_rows(f"{CROOK_OR}/3", ["MAPTAXLOT", "IMPR_ID", "STAT_CLASS_TYPE", "STAT_CLASS_DESC", "TOTAL_SQFT",
                                          "YEAR_BUILT", "EFF_YEAR_BUILT"]):
        if key(r.get("STAT_CLASS_TYPE")).upper() == "RESIDENCE" and dollars(r.get("TOTAL_SQFT")) > 0:
            houses[key(r.get("MAPTAXLOT"))][key(r.get("IMPR_ID"))] = r
    sales = {}
    for r in table_rows(f"{CROOK_OR}/6", ["MAPTAXLOT", "SALES_DATE", "SALES_PRICE"]):
        d, price, lot = any_date(r.get("SALES_DATE")), dollars(r.get("SALES_PRICE")), key(r.get("MAPTAXLOT"))
        if d and price > 1000 and d > sales.get(lot, ("", 0))[0]:
            sales[lot] = (d, price)
    why, rows, seen = Counter(), [], set()
    for a in table_rows(f"{CROOK_OR}/7", ["MAPTAXLOT", "NUMBER", "DIR", "STREET", "TYPE", "UNIT", "CITY", "ZIP"]):
        lot = key(a.get("MAPTAXLOT"))
        if lot in seen or not re.fullmatch(r"[14]\d1", pclass.get(lot, "")):
            why["not improved residential"] += 1
            continue
        seen.add(lot)
        h, v, pt = list(houses.get(lot, {}).values()), vals.get(lot), pts.get(lot)
        desc = key(h[0].get("STAT_CLASS_DESC")).upper() if h else ""
        if len(h) != 1 or any(w in desc for w in ("MANUF", "MOBILE", "PLEX", "MULTI")):
            why["not one house"] += 1
            continue
        num = key(a.get("NUMBER"))
        street = " ".join(key(a.get(k)) for k in ("DIR", "STREET", "TYPE") if key(a.get(k))).upper()
        if not v or not pt or not num.isdigit() or not street:
            why["no value, point or address"] += 1
            continue
        kind = "condo" if "CONDO" in desc or "TOWN" in desc else "single family"
        row = co_row("Crook", lot, num, street, key(a.get("UNIT")), key(a.get("CITY")).title(), key(a.get("ZIP")), kind,
                     dollars(v.get("RMV_TOTAL")), dollars(h[0].get("TOTAL_SQFT")), dollars(h[0].get("YEAR_BUILT")),
                     sales.get(lot), pt, 2026, dollars(v.get("RMV_LAND")), 0)
        row["EFF_YEAR"] = eff_year(h[0].get("YEAR_BUILT"), h[0].get("EFF_YEAR_BUILT"))
        rows.append(row)
    print(f"  Crook OR: tax years {years.most_common(3)}; left out {dict(why)}; {len(rows)} homes, "
          f"{sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Crook")))


STANDALONE["Crook OR"] = fetch_crook_or


# Washoe County, Nevada (Reno, Sparks): the Assessor's GSA/CAMA parcel layer (gisweb.washoecounty.gov Assessor_GSACAMA
# layer 0): taxable value for the current year with its land part, building square feet, year built, acres, site
# address. Single-family residences (land use 200). Nevada taxable value is land at market plus building at cost less
# depreciation, below market, so sale prices are left out. The owner column is never requested.
WASHOE_NV = "https://gisweb.washoecounty.gov/arcgis/rest/services/Assessor/Assessor_GSACAMA/MapServer/0"


def fetch_washoe_nv(out: Path) -> int:
    from collections import Counter
    rows, seen, years = [], set(), Counter()
    for r in table_rows(WASHOE_NV, ["APN", "STREET_NUM", "STREET_DIR", "STREET", "ADDRESS", "CITY", "ZIP", "ACREAGE",
                                    "BLDG_SF", "BLDG_YEAR", "TOTALTXBLE_CURRENT", "LANDTXBLE_CURRENT", "TAXYEAR_CURRENT"],
                        where="LAND_USE = '200' AND BLDG_SF > 0", oid="OBJECTID_1", page=2000, geom=True):
        pin = str(r.get("APN") or "").strip()
        value, size = dollars(r.get("TOTALTXBLE_CURRENT")), dollars(r.get("BLDG_SF"))
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("ADDRESS") or "").upper().split()))
        if pin in seen or not m or not r.get("_pt") or value <= 0 or size < 300:
            continue
        seen.add(pin)
        ty = dollars(r.get("TAXYEAR_CURRENT")) or 2027
        years[ty] += 1
        rows.append(co_row("Washoe", pin, m.group(1), m.group(2), "", " ".join(str(r.get("CITY") or "").split()).title(),
                           str(r.get("ZIP") or ""), "single family", value, size, dollars(r.get("BLDG_YEAR")), None,
                           r["_pt"], ty, dollars(r.get("LANDTXBLE_CURRENT")), float(r.get("ACREAGE") or 0)))
    print("  Washoe tax years:", years.most_common(3))
    print(f"  Washoe NV: {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Washoe")))


STANDALONE["Washoe NV"] = fetch_washoe_nv


# City of Madison, Wisconsin: the City Assessor's tax parcel layer (maps.cityofmadison.com OPEN_DATA2 layer 0):
# current total, land and improvement values (as of January 1, 2026), total living area, year built, lot size in
# square feet, net taxes. Single-family homes and condominiums. No ZIP (placed in Census ZIP areas), no sales.
MADISON_WI = "https://maps.cityofmadison.com/arcgis/rest/services/Public/OPEN_DATA2/FeatureServer/0"


def fetch_madison_wi(out: Path) -> int:
    from collections import Counter
    rows, seen, uses = [], set(), Counter()
    for r in table_rows(MADISON_WI, ["Parcel", "Address", "PropertyClass", "PropertyUse", "YearBuilt", "TotalLivingArea",
                                     "CurrentLand", "CurrentTotal", "NetTaxes", "LotSize"],
                        where="PropertyClass = 'Residential'", page=2000, geom=True):
        use = str(r.get("PropertyUse") or "")
        uses[use] += 1
        kind = "single family" if use.lower().startswith("single") else "condo" if "condo" in use.lower() else None
        pin = str(r.get("Parcel") or "").strip()
        value, size = dollars(r.get("CurrentTotal")), dollars(r.get("TotalLivingArea"))
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("Address") or "").upper().split()))
        if not kind or pin in seen or not m or not r.get("_pt") or value <= 0 or size < 300:
            continue
        seen.add(pin)
        street, unit = m.group(2), ""
        u = re.match(r"(.*?)\s+(?:UNIT|APT|#)\s*(\S+)$", street)
        if u:
            street, unit = u.group(1), u.group(2)
        row = co_row("Dane", pin, m.group(1), street, unit, "Madison", "", kind, value, size, dollars(r.get("YearBuilt")),
                     None, r["_pt"], 2026, dollars(r.get("CurrentLand")),
                     dollars(r.get("LotSize")) / 43560 if kind == "single family" else 0)
        row["TOTAL_TAX"] = float(r.get("NetTaxes") or 0)
        rows.append(row)
    for r, zc in zip(rows, zips_at([(r["LON"], r["LAT"]) for r in rows])):
        r["ZIP"] = zc
    print("  Madison uses:", uses.most_common(10))
    print(f"  Madison WI: {len(rows)} homes")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Dane WI"] = fetch_madison_wi


# Detroit, Michigan: the City Assessor's current parcel file (services2.arcgis.com/qvkbeam7Wirps6zC parcel_file_current):
# assessed value (Michigan assesses at half of true cash value, so doubled here), land value, total floor area, year
# built, acreage, site address and ZIP, last sale. Residential improved parcels (property class 401). Taxpayer name and
# address columns are never requested. No sale qualification code: sales between half and twice the value only.
DETROIT_MI = "https://services2.arcgis.com/qvkbeam7Wirps6zC/ArcGIS/rest/services/parcel_file_current/FeatureServer/0"


def fetch_detroit_mi(out: Path) -> int:
    rows, seen = [], set()
    for r in table_rows(DETROIT_MI, ["parcel_id", "address", "zip_code", "property_class", "amt_assessed_value",
                                     "amt_land_value", "sale_date", "amt_sale_price", "total_acreage", "year_built",
                                     "total_floor_area", "num_buildings"],
                        where="property_class = '401' AND total_floor_area > 0", oid="object_id", page=1000, geom=True):
        pin = str(r.get("parcel_id") or "").strip()
        value, size = 2 * dollars(r.get("amt_assessed_value")), dollars(r.get("total_floor_area"))
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("address") or "").upper().split()))
        if pin in seen or not m or not r.get("_pt") or value <= 0 or size < 300:
            continue
        seen.add(pin)
        d = any_date(r.get("sale_date"))
        land = dollars(r.get("amt_land_value"))
        rows.append(co_row("Wayne", pin, m.group(1), m.group(2), "", "Detroit", str(r.get("zip_code") or ""),
                           "single family", value, size, dollars(r.get("year_built")),
                           (d, dollars(r.get("amt_sale_price"))) if d else None, r["_pt"], 2026,
                           land if land < value else 0, float(r.get("total_acreage") or 0)))
    print(f"  Detroit MI: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Wayne MI"] = fetch_detroit_mi


# ---- Oakland County MI: the county's open parcel layer (EnterpriseOpenParcelDataMapService/MapServer/1, "Tax Parcel
# Plus"): assessed value (Michigan assesses at half of market value, so it is doubled), living area, class (401
# residential, 407 condominium), site address, city and ZIP. No year built there: it comes from SEMCOG's regional
# building file (Buildings_2024, one-unit homes), matched on the parcel number with its spaces and dashes taken out
# and the same ZIP. No land value and no sales. Owner and mailing fields (NAME1, NAME2, POSTALADDRESS) never requested.
OAKLAND_MI = "https://gisservices.oakgov.com/arcgis/rest/services/Enterprise/EnterpriseOpenParcelDataMapService/MapServer/1"
SEMCOG_BUILDINGS = "https://gis.semcog.org/server/rest/services/Hosted/Buildings_2024/FeatureServer/2"


def fetch_oakland_mi(out: Path) -> int:
    from collections import defaultdict
    built = defaultdict(set)
    for r in table_rows(SEMCOG_BUILDINGS, ["apn", "zipcode", "year_built"], oid="objectid",
                        where="housing_units = 1 AND res_sqft > 300 AND year_built > 1700"):
        key = re.sub(r"\D", "", str(r.get("apn") or ""))
        if len(key) == 10:
            built[(key, str(r.get("zipcode") or "")[:5])].add(int(r["year_built"]))
    print(f"  SEMCOG one-unit buildings with a 10-digit parcel number: {len(built)}")
    rows, seen = [], set()
    for r in offset_rows(OAKLAND_MI, ["KEYPIN", "SITEADDRESS", "SITECITY", "SITEZIP5", "ASSESSEDVALUE", "LIVING_AREA_SQFT",
                                      "CLASSCODE"], "CLASSCODE IN ('401', '407') AND LIVING_AREA_SQFT > 0 AND ASSESSEDVALUE > 0",
                         "KEYPIN", page=2000, geom=True):
        pin, zipcode = str(r.get("KEYPIN") or "").strip(), str(r.get("SITEZIP5") or "").strip()[:5]
        m = re.match(r"(\d+)\s+(\S.*?)(?:\s+(?:UNIT|APT|#)\s*(\S+))?$", " ".join(str(r.get("SITEADDRESS") or "").upper().split()))
        if not pin or pin in seen or not m or not int(m.group(1)) or not r.get("_pt"):
            continue
        seen.add(pin)
        kind = "condo" if str(r.get("CLASSCODE")).strip() == "407" else "single family"
        years = built.get((re.sub(r"\D", "", pin), zipcode), set())
        row = co_row("Oakland", pin, m.group(1), m.group(2), m.group(3) or "",
                     " ".join(str(r.get("SITECITY") or "").split()).title(), zipcode, kind,
                     2 * dollars(r.get("ASSESSEDVALUE")), dollars(r.get("LIVING_AREA_SQFT")),
                     years.pop() if len(years) == 1 else None, None, r["_pt"], 2026)
        if row["FIN_SQ_FT"] >= 300:
            rows.append(row)
    print(f"  Oakland MI: {len(rows)} homes, {sum(1 for r in rows if r['YEAR_BUILT'])} with a year built")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Oakland")))


STANDALONE["Oakland MI"] = fetch_oakland_mi


# Durham County (replaces the database CSV, whose sizes did not come through): the Tax Administration's "Real Property
# in Durham NC" layer (services2.arcgis.com/G5vR3cOjh6g2Ed8E Parcels_NEW): total value with its land part, heated
# area, acres, site address, last sale. Year built from the state's NC OneMap parcel layer by PIN. Owner and mailing
# columns are never requested. No sale qualification code: sales between half and twice the value only.
DURHAM_NC_LAYER = "https://services2.arcgis.com/G5vR3cOjh6g2Ed8E/ArcGIS/rest/services/Parcels_NEW/FeatureServer/0"


def fetch_durham_layer_nc(out: Path) -> int:
    from collections import Counter
    try:
        built = nc1map_points("Durham")
    except Exception as e:  # noqa: BLE001
        print("  Durham year built unavailable:", e)
        built = {}
    rows, seen, classes = [], set(), Counter()
    for r in table_rows(DURHAM_NC_LAYER, ["PIN", "LOCATION_ADDR", "PHYADDR_CITY", "PHYADDR_ZIP", "TOTAL_PROP_VALUE",
                                          "TOTAL_LAND_VALUE_ASSESSED", "HEATED_AREA", "ACREAGE", "LAND_CLASS",
                                          "PKG_SALE_PRICE", "PKG_SALE_DATE", "TOTAL_UNITS"],
                        where="HEATED_AREA > 0 AND LAND_CLASS LIKE 'RES%'", page=2000, geom=True):
        cls = " ".join(str(r.get("LAND_CLASS") or "").upper().split())
        classes[cls] += 1
        if re.search(r"VAC|2-FAM|3-FAM|4-FAM|MULTI|DUPLEX|MOBILE|MANUF|COMMON|\bMH\b", cls):
            continue
        pin = str(r.get("PIN") or "").strip()
        value, size = dollars(r.get("TOTAL_PROP_VALUE")), dollars(r.get("HEATED_AREA"))
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(str(r.get("LOCATION_ADDR") or "").upper().split()))
        if pin in seen or not m or not int(m.group(1)) or not r.get("_pt") or value <= 0 or size < 300:
            continue
        seen.add(pin)
        d = any_date(r.get("PKG_SALE_DATE"))
        kind = "condo" if re.search(r"CONDO|TOWN", cls) else "single family"
        b = built.get(pin)
        rows.append(co_row("Durham", pin, str(int(m.group(1))), m.group(2), "",
                           " ".join(str(r.get("PHYADDR_CITY") or "").split()).title(), str(r.get("PHYADDR_ZIP") or ""),
                           kind, value, size, b[1] if b else 0, (d, dollars(r.get("PKG_SALE_PRICE"))) if d else None,
                           r["_pt"], 2026, dollars(r.get("TOTAL_LAND_VALUE_ASSESSED")),
                           float(r.get("ACREAGE") or 0) if kind == "single family" else 0))
    print("  Durham classes:", classes.most_common(12))
    print(f"  Durham NC: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale, "
          f"{sum(1 for r in rows if r['YEAR_BUILT'])} with a year built")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Durham")))


STANDALONE["Durham NC"] = fetch_durham_layer_nc


# Maryland, every county and Baltimore City: the State Department of Assessments and Taxation's real property file
# ("Maryland Real Property Assessments: Hidden Property Owner Names", opendata.maryland.gov ed4q-f8tm): the full market
# value set at the home's latest three-year reassessment (land plus improvements), structure area, year built, land
# area, premise address, last transfer. Only the columns below are requested: no grantor (seller) or owner names.
# Sales count only when the state marks them as arm's-length transfers of an improved property. Map points from the
# file's own coordinates, else the state's CAMA Core layer (Maryland state plane meters) by account.
MD_SOCRATA = "https://opendata.maryland.gov/resource/ed4q-f8tm.csv"
MD_CAMA_CORE = "https://mdgeodata.md.gov/imap/rest/services/PlanningCadastre/MD_ComputerAssistedMassAppraisal/MapServer/1"
MD_JURS = {"ALLE": "Allegany", "ANNE": "Anne Arundel", "BACI": "Baltimore City", "BACO": "Baltimore", "CALV": "Calvert",
           "CARO": "Caroline", "CARR": "Carroll", "CECI": "Cecil", "CHAR": "Charles", "DORC": "Dorchester",
           "FRED": "Frederick", "GARR": "Garrett", "HARF": "Harford", "HOWA": "Howard", "KENT": "Kent",
           "MONT": "Montgomery", "PRIN": "Prince Georges", "QUEE": "Queen Annes", "STMA": "St. Marys",
           "SOME": "Somerset", "TALB": "Talbot", "WASH": "Washington", "WICO": "Wicomico", "WORC": "Worcester"}
MD_COLS = {"acct": "account_id_mdp_field_acctid", "lon": "mdp_longitude_mdp_field_digxcord_converted_to_wgs84",
           "lat": "mdp_latitude_mdp_field_digycord_converted_to_wgs84",
           "num": "premise_address_number_mdp_field_premsnum_sdat_field_20",
           "dir": "premise_address_direction_mdp_field_premsdir_sdat_field_22",
           "name": "premise_address_name_mdp_field_premsnam_sdat_field_23",
           "type": "premise_address_type_mdp_field_premstyp_sdat_field_24",
           "city": "premise_address_city_mdp_field_premcity_sdat_field_25",
           "zip": "premise_address_zip_code_mdp_field_premzip_sdat_field_26",
           "unit": "premise_address_condominium_unit_no_sdat_field_28",
           "use": "land_use_code_mdp_field_lu_desclu_sdat_field_50",
           "conv": "sales_segment_1_how_conveyed_ind_mdp_field_convey1_sdat_field_87",
           "sdate": "sales_segment_1_transfer_date_yyyy_mm_dd_mdp_field_tradate_sdat_field_89",
           "price": "sales_segment_1_consideration_mdp_field_considr1_sdat_field_90",
           "land": "current_cycle_data_land_value_mdp_field_names_nfmlndvl_curlndvl_and_sallndvl_sdat_field_164",
           "impr": "current_cycle_data_improvements_value_mdp_field_names_nfmimpvl_curimpvl_and_salimpvl_sdat_field_165",
           "assessed": "current_cycle_data_date_assessed_yyyy_mm_mdp_field_lastassd_sdat_field_169",
           "year": "c_a_m_a_system_data_year_built_yyyy_mdp_field_yearblt_sdat_field_235",
           "units": "c_a_m_a_system_data_number_of_dwelling_units_mdp_field_bldg_units_sdat_field_239",
           "sqft": "c_a_m_a_system_data_structure_area_sq_ft_mdp_field_sqftstrc_sdat_field_241",
           "area": "c_a_m_a_system_data_land_area_mdp_field_landarea_sdat_field_242",
           "luom": "c_a_m_a_system_data_land_unit_of_measure_mdp_field_luom_sdat_field_243"}


def md_records(code: str):
    import csv
    import io
    import urllib.parse
    sel = ",".join(MD_COLS.values())
    where = (f"jurisdiction_code_mdp_field_jurscode='{code}' AND {MD_COLS['sqft']} > 0 AND {MD_COLS['use']} in "
             "('Residential (R)','Residential Condominium (U)','Town House (TH)')")
    off, step = 0, 50000
    while True:
        q = urllib.parse.urlencode({"$select": sel, "$where": where, "$order": MD_COLS["acct"], "$limit": step, "$offset": off})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(urllib.request.Request(f"{MD_SOCRATA}?{q}", headers=UA), timeout=600) as r:
                    text = r.read().decode("utf-8", "replace")
                break
            except Exception as e:  # noqa: BLE001
                print(f"  MD {code} offset {off}: {e}")
                time.sleep(20 * (attempt + 1))
        else:
            raise RuntimeError(f"Maryland {code} stopped at offset {off}")
        page = list(csv.DictReader(io.StringIO(text)))
        inv = {v: k for k, v in MD_COLS.items()}
        for r in page:
            yield {inv.get(k, k): (v or "").strip() for k, v in r.items()}
        if len(page) < step:
            return
        off += step


def fetch_md(code: str):
    def fetch(out: Path) -> int:
        from collections import Counter
        name = {"Prince Georges": "Prince George's", "Queen Annes": "Queen Anne's", "St. Marys": "St. Mary's"}.get(MD_JURS[code], MD_JURS[code])
        recs = list(md_records(code))
        need = [r["acct"] for r in recs if not (r["lat"] and r["lon"])]
        pts = {}
        if need:
            from pyproj import Transformer
            plane = Transformer.from_crs(26985, 4326, always_xy=True)
            for r in table_rows(MD_CAMA_CORE, ["ACCTID", "DIGXCORD", "DIGYCORD"], where=f"JURSCODE = '{code}'", page=1000):
                if r.get("DIGXCORD") and r.get("DIGYCORD"):
                    lon, lat = plane.transform(float(r["DIGXCORD"]), float(r["DIGYCORD"]))
                    pts[str(r["ACCTID"]).strip()] = (round(lon, 6), round(lat, 6))
        print(f"  {name} MD: {len(recs)} records, {len(need)} without the file's own point, {len(pts)} state points")
        rows, seen, cycles = [], set(), Counter()
        for r in recs:
            acct = r["acct"]
            value = dollars(r["land"]) + dollars(r["impr"])
            size = dollars(r["sqft"])
            num = r["num"].lstrip("0")
            street = " ".join(" ".join((r["dir"], r["name"], r["type"])).upper().split())
            try:
                pt = (round(float(r["lon"]), 6), round(float(r["lat"]), 6)) if r["lat"] and r["lon"] else pts.get(acct)
            except ValueError:
                pt = pts.get(acct)
            if acct in seen or not pt or value <= 0 or size < 300 or not num.isdigit() or not street \
                    or dollars(r["units"]) > 1:
                continue
            seen.add(acct)
            cycles[r["assessed"][:4]] += 1
            kind = "single family" if r["use"].startswith("Residential (R)") else "condo"
            d = any_date(r["sdate"].replace(".", "-")) if r["conv"].startswith("Private arms-length transfer, Improved") else None
            area = float(r["area"] or 0)
            acres = area / 43560 if r["luom"] == "S" else area if r["luom"] == "A" else 0
            rows.append(co_row(name, acct, num, street, r["unit"].lstrip("0"), " ".join(r["city"].split()).title(),
                               r["zip"], kind, value, size, dollars(r["year"]), (d, dollars(r["price"])) if d else None, pt,
                               2026, dollars(r["land"]), acres if kind == "single family" else 0))
        print(f"  {name} MD: {len(rows)} homes, {sum(1 for r in rows if r['SALE_DATE'])} with a sale; "
              f"assessed in {cycles.most_common(5)}")
        return write_rows(out, split_big_cities(tidy_cities(rows, name)))
    return fetch


STANDALONE.update({f"{name} MD": fetch_md(code) for code, name in MD_JURS.items()})


# Lancaster County, Nebraska (Lincoln): the County Assessor's parcel layer on the City of Lincoln's map server
# (gis.lincoln.ne.gov Assessor/ParcelInformation layer 1): current assessed value (Nebraska assesses homes at market
# value), residential floor area, year built, site address with city and ZIP. Improved residential parcels only. No
# land value split and no sales in the layer. Owner and mailing columns are never requested.
LANCASTER_NE = "https://gis.lincoln.ne.gov/public/rest/services/Assessor/ParcelInformation/MapServer/1"


def fetch_lancaster_ne(out: Path) -> int:
    from collections import Counter
    rows, seen, classes = [], set(), Counter()
    for r in table_rows(LANCASTER_NE, ["PARCELID", "SITEADDRESS", "CLASSCD", "CLASSDSCRP", "RESFLRAREA", "RESYRBLT",
                                       "RESSTRTYP", "CNTASSDVAL", "GIS_AREA", "UnitNumber"],
                        where="RESFLRAREA > 0 AND CNTASSDVAL > 0", page=2000, geom=True):
        classes[str(r.get("CLASSDSCRP"))] += 1
        if not str(r.get("CLASSCD") or "").startswith("R"):
            continue
        pin = str(r.get("PARCELID") or "").strip()
        parts = [p.strip() for p in str(r.get("SITEADDRESS") or "").split(",")]
        m = re.match(r"(\d+)\s+(\S.*)$", " ".join(parts[0].upper().split())) if parts else None
        value, size = dollars(r.get("CNTASSDVAL")), dollars(r.get("RESFLRAREA"))
        if pin in seen or not m or not r.get("_pt") or value <= 0 or size < 300:
            continue
        seen.add(pin)
        kind = "condo" if re.search(r"CONDO|TOWN", str(r.get("RESSTRTYP") or "").upper()) else "single family"
        rows.append(co_row("Lancaster", pin, m.group(1), m.group(2), str(r.get("UnitNumber") or "").strip(),
                           parts[1].title() if len(parts) > 1 else "Lincoln", parts[3] if len(parts) > 3 else "", kind,
                           value, size, dollars(r.get("RESYRBLT")), None, r["_pt"], 2026, 0,
                           float(r.get("GIS_AREA") or 0) / 43560 if kind == "single family" else 0))
    print("  Lancaster classes:", classes.most_common(10))
    print(f"  Lancaster NE: {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Lancaster")))


STANDALONE["Lancaster NE"] = fetch_lancaster_ne


def csv_query_rows(base: str, select: str, where: str, order: str, step: int = 50000, group: str = ""):
    """Every row of a Socrata dataset query, as dicts, read in pages."""
    import csv
    import io
    import urllib.parse
    off = 0
    while True:
        args = {"$select": select, "$where": where, "$order": order, "$limit": step, "$offset": off}
        if group:
            args["$group"] = group
        q = urllib.parse.urlencode(args)
        for attempt in range(5):
            try:
                with urllib.request.urlopen(urllib.request.Request(f"{base}?{q}", headers=UA), timeout=600) as r:
                    text = r.read().decode("utf-8", "replace")
                break
            except Exception as e:  # noqa: BLE001
                print(f"  {base} offset {off}: {e}")
                time.sleep(20 * (attempt + 1))
        else:
            raise RuntimeError(f"{base} stopped at offset {off}")
        page = list(csv.DictReader(io.StringIO(text)))
        yield from page
        if len(page) < step:
            return
        off += step


# New York City: the Department of Finance's property valuation and assessment data (data.cityofnewyork.us 8y4t-faws,
# fiscal year 2027 roll): market value with its land part, for tax class 1 (one- to three-family homes). Place, site
# address, building area, lot area and year built from the City Planning PLUTO file (64uk-42ks) by borough-block-lot.
# Owner columns are never requested. No sales.
NYC_DOF = "https://data.cityofnewyork.us/resource/8y4t-faws.csv"
NYC_PLUTO = "https://data.cityofnewyork.us/resource/64uk-42ks.csv"
NYC_BOROS = {"1": ("New York", "Manhattan"), "2": ("Bronx", "Bronx"), "3": ("Kings", "Brooklyn"),
             "4": ("Queens", "Queens"), "5": ("Richmond", "Staten Island")}


def fetch_nyc(boro: str):
    def fetch(out: Path) -> int:
        from collections import Counter
        county, city = NYC_BOROS[boro]
        pluto = {}
        for r in csv_query_rows(NYC_PLUTO, "bbl,address,zipcode,bldgarea,resarea,lotarea,yearbuilt,yearalter1,unitsres,"
                              "bldgclass,latitude,longitude", f"borocode='{boro}' AND landuse in ('1','2')", "bbl"):
            try:
                pluto[str(int(float(r["bbl"])))] = r
            except ValueError:
                continue
        years, classes = Counter(), Counter()
        best = {}
        latest = max(r["year"] for r in csv_query_rows(NYC_DOF, "year,count(*)",
                                                         f"boro='{boro}' AND curtaxclass='1'", "year", group="year"))
        year_is = f"year='{latest}'"
        try:  # the year column may be text or a number
            import urllib.parse
            urllib.request.urlopen(urllib.request.Request(NYC_DOF + "?" + urllib.parse.urlencode(
                {"$select": "parid", "$where": year_is, "$limit": 1}), headers=UA), timeout=120).read()
        except Exception:  # noqa: BLE001
            year_is = f"year={latest}"
        for r in csv_query_rows(NYC_DOF, "parid,year,period,curtaxclass,curmkttot,curmktland,bldg_class,units",
                                f"boro='{boro}' AND curtaxclass='1' AND {year_is}", "parid"):
            years[r["year"]] += 1
            k = r["parid"]
            if (r["year"], r["period"]) > (best.get(k, {}).get("year", ""), best.get(k, {}).get("period", "")):
                best[k] = r
        top = max(years, key=lambda y: (y, years[y])) if years else ""
        rows = []
        for k, r in best.items():
            if r["year"] != top:
                continue
            cls = r["bldg_class"].strip().upper()
            classes[cls[:2]] += 1
            kind = "single family" if cls.startswith("A") else "two-three family" if cls.startswith(("B", "C0")) else None
            p = pluto.get(k)
            if not kind or not p:
                continue
            value, size = dollars(r["curmkttot"]), dollars(p["bldgarea"])
            m = re.match(r"(\d+)(-\d+)?\s+(\S.*)$", " ".join(p["address"].upper().split()))
            try:
                pt = (round(float(p["longitude"]), 6), round(float(p["latitude"]), 6))
            except ValueError:
                continue
            if not m or value <= 0 or size < 300 or dollars(p["unitsres"]) > 3:
                continue
            row = co_row(county, k, m.group(1), m.group(3), "", city, p["zipcode"], kind, value, size,
                         dollars(p["yearbuilt"]), None, pt, 2026, dollars(r["curmktland"]), dollars(p["lotarea"]) / 43560)
            row["ADDR_FULL"] = f"{m.group(1)}{m.group(2) or ''} {m.group(3)}"
            row["EFF_YEAR"] = eff_year(p["yearbuilt"], p["yearalter1"])
            rows.append(row)
        print(f"  {city} NY: roll years {years.most_common(3)}, classes {classes.most_common(8)}; {len(rows)} homes")
        return write_rows(out, split_big_cities(rows, 30000))
    return fetch


STANDALONE.update({f"{county} NY": fetch_nyc(b) for b, (county, _) in NYC_BOROS.items()})


# ---- Florida: the Department of Revenue's statewide parcel layer (published by the state GIS office), which joins
# every county property appraiser's parcel map with the state tax roll (NAL file): just value (JV, Florida's market
# value), living area, year built, the two latest sales and the property address. Owner and fiduciary columns are
# in the layer and are never asked for. County numbers are the Department of Revenue's (11 Alachua ... 77 Washington).
FL_LAYER = "https://services9.arcgis.com/Gh9awoU677aKree0/arcgis/rest/services/Florida_Statewide_Cadastral/FeatureServer/0"
FL_FIELDS = ["PARCEL_ID", "ASMNT_YR", "DOR_UC", "JV", "ACT_YR_BLT", "TOT_LVG_AR", "NO_RES_UNT", "SALE_PRC1", "SALE_YR1",
             "SALE_MO1", "QUAL_CD1", "VI_CD1", "PHY_ADDR1", "PHY_CITY", "PHY_ZIPCD"]
FL_COUNTIES = dict(zip(range(11, 78), [
    "Alachua", "Baker", "Bay", "Bradford", "Brevard", "Broward", "Calhoun", "Charlotte", "Citrus", "Clay", "Collier",
    "Columbia", "Miami-Dade", "DeSoto", "Dixie", "Duval", "Escambia", "Flagler", "Franklin", "Gadsden", "Gilchrist",
    "Glades", "Gulf", "Hamilton", "Hardee", "Hendry", "Hernando", "Highlands", "Hillsborough", "Holmes", "Indian River",
    "Jackson", "Jefferson", "Lafayette", "Lake", "Lee", "Leon", "Levy", "Liberty", "Madison", "Manatee", "Marion",
    "Martin", "Monroe", "Nassau", "Okaloosa", "Okeechobee", "Orange", "Osceola", "Palm Beach", "Pasco", "Pinellas",
    "Polk", "Putnam", "St. Johns", "St. Lucie", "Santa Rosa", "Sarasota", "Seminole", "Sumter", "Suwannee", "Taylor",
    "Union", "Volusia", "Wakulla", "Walton", "Washington"]))
# State use codes: 001 single family, 004 condominium unit.
FL_KINDS = {"001": "single family", "004": "condo"}


def tidy_cities(rows: list[dict], county: str) -> list[dict]:
    """District rolls leave some situs cities blank, misspelled or holding a ZIP. A home whose city name is rare (under
    5 homes) or has digits takes the most common good city name among homes within about a mile; failing that, the
    county's name."""
    from collections import Counter, defaultdict
    counts = Counter(r["CTU_NAME"] for r in rows if r["CTU_NAME"])
    good = {c for c, n in counts.items() if n >= 5 and not re.search(r"\d", c)}
    cells: dict = defaultdict(Counter)
    cell = lambda r: (round(r["LAT"] * 100), round(r["LON"] * 100))
    for r in rows:
        if r["CTU_NAME"] in good:
            cells[cell(r)][r["CTU_NAME"]] += 1
    fixed = 0
    for r in rows:
        if r["CTU_NAME"] in good:
            continue
        y, x = cell(r)
        near: Counter = Counter()
        for d in (1, 2):
            for dy in range(-d, d + 1):
                for dx in range(-d, d + 1):
                    near.update(cells.get((y + dy, x + dx), {}))
            if near:
                break
        r["CTU_NAME"] = near.most_common(1)[0][0] if near else f"{county} County"
        fixed += 1
    print(f"  {county}: {fixed} homes given a nearby city name")
    return rows


def split_big_cities(rows: list[dict], limit: int = 40000) -> list[dict]:
    """A city with more homes than one file should hold is grouped by ZIP: 'Miami (33133)'."""
    from collections import Counter
    n = Counter(r["CTU_NAME"] for r in rows)
    for r in rows:
        if n[r["CTU_NAME"]] > limit and r.get("ZIP") and r["ZIP"] != "00000":
            r["CTU_NAME"] = f"{r['CTU_NAME']} ({r['ZIP']})"
    return rows


def fl_rows(county: str, records) -> list[dict]:
    from collections import Counter
    rows, seen, quals = [], Counter(), Counter()
    for r in records:
        kind = FL_KINDS.get(str(r.get("DOR_UC") or "").strip())
        m = re.match(r"(\d+)(?:-\d+)?\s+(\S.*)$", " ".join(str(r.get("PHY_ADDR1") or "").upper().split()))
        pt = r.get("_pt")
        if not kind or not m or not int(m.group(1)) or not pt or dollars(r.get("NO_RES_UNT")) > 1:
            continue
        price, yr, mo = dollars(r.get("SALE_PRC1")), dollars(r.get("SALE_YR1")), dollars(r.get("SALE_MO1"))
        qual = str(r.get("QUAL_CD1") or "").strip()
        quals[qual] += 1
        # Department of Revenue codes 01-10 mark sales it counts as arm's length (qualified); 11 and up do not.
        sold = price >= 10000 and yr > 1900 and 1 <= mo <= 12 and qual.isdigit() and 1 <= int(qual) <= 10
        street = m.group(2)
        rows.append({"COUNTY_PIN": str(r.get("PARCEL_ID") or "").strip(), "ANUMBER": str(int(m.group(1))), "ST_NAME": street,
                     "CTU_NAME": " ".join(str(r.get("PHY_CITY") or "").split()).title() or "Unincorporated",
                     "ZIP": str(r.get("PHY_ZIPCD") or "")[:5], "CO_NAME": county,
                     "EMV_TOTAL": dollars(r.get("JV")), "TOTAL_TAX": 0, "FIN_SQ_FT": dollars(r.get("TOT_LVG_AR")),
                     "YEAR_BUILT": dollars(r.get("ACT_YR_BLT")), "USECLASS1": f"Res {kind}", "DWELL_TYPE": kind,
                     "SALE_DATE": f"{yr}-{mo:02d}-01" if sold else None, "SALE_VALUE": price if sold else None,
                     "LON": pt[0], "LAT": pt[1], "VALUE_YEAR": dollars(r.get("ASMNT_YR")) or None})
        seen[(rows[-1]["ANUMBER"], street, rows[-1]["CTU_NAME"])] += 1
    print(f"  {county}: sale qualification codes {quals.most_common(8)}")
    # condo units that share one address with no unit number can't be told apart: left out
    rows = [r for r in rows if r["COUNTY_PIN"] and seen[(r["ANUMBER"], r["ST_NAME"], r["CTU_NAME"])] == 1]
    return split_big_cities(rows)


def fl_records(number: int):
    """Homes of one county, paged by row id with the county and use-code filter (a test county took 3 minutes);
    each parcel's centre comes from the server (centroid), or from its outline where the server gives none."""
    last, shape = 0, {"returnGeometry": "false", "returnCentroid": "true"}
    where = f"CO_NO = {number} AND DOR_UC IN ('001','004')"
    while True:
        q = {"where": f"{where} AND OBJECTID > {last}", "outFields": ",".join(FL_FIELDS + ["OBJECTID"]),
             "orderByFields": "OBJECTID", "resultRecordCount": 2000, "outSR": 4326, "f": "json"}
        try:
            feats = get_json(FL_LAYER + "/query", {**q, **shape}, tries=2 if "returnCentroid" in shape else 6,
                             timeout=300).get("features", [])
        except RuntimeError as e:  # the server refuses centroids for some counties' parcels: outlines instead
            if "returnCentroid" not in shape:
                raise
            print(f"  centroids refused ({e}); asking for outlines")
            feats = [{}]
        if feats and "centroid" not in feats[0] and "geometry" not in feats[0]:  # no centroids here: outlines instead
            print("  no centroids from the server; asking for outlines")
            shape = {"returnGeometry": "true", "geometryPrecision": 5, "maxAllowableOffset": 0.0005}
            feats = get_json(FL_LAYER + "/query", {**q, **shape}, tries=6, timeout=300).get("features", [])
        if not feats:
            return
        for f in feats:
            r = f["attributes"]
            c = f.get("centroid") or {}
            r["_pt"] = (round(c["x"], 6), round(c["y"], 6)) if "x" in c else center(f.get("geometry"))
            yield r
        last = feats[-1]["attributes"]["OBJECTID"]


FL_PORTAL = "https://floridarevenue.com"
FL_DOCS = "/property/dataportal/Documents/PTO Data Portal/"


def fl_folder(path: str) -> dict[str, str]:
    """File name -> its path on the Department of Revenue's data portal (a SharePoint library)."""
    url = (FL_PORTAL + "/property/dataportal/_api/web/GetFolderByServerRelativeUrl('"
           + urllib.parse.quote(FL_DOCS + path) + "')/Files")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        text = r.read().decode("utf-8", "replace")
    return dict(zip(re.findall(r"<d:Name>([^<]*)</d:Name>", text), re.findall(r"<d:ServerRelativeUrl>([^<]*)<", text)))


def fl_points(z) -> dict[str, tuple[float, float]]:
    """Parcel number -> (lon, lat) from the county's parcel point shapefile."""
    import io
    import shapefile
    from pyproj import CRS, Transformer
    names = {n.lower(): n for n in z.namelist()}
    shp = next(n for n in z.namelist() if n.lower().endswith(".shp"))
    base = shp[:-4].lower()
    prj = names.get(base + ".prj")
    to = Transformer.from_crs(CRS.from_wkt(z.read(prj).decode("latin-1")) if prj else 4326, 4326, always_xy=True)
    r = shapefile.Reader(shp=io.BytesIO(z.read(shp)), shx=io.BytesIO(z.read(names[base + ".shx"])),
                         dbf=io.BytesIO(z.read(names[base + ".dbf"])), encoding="latin-1")
    fields = [f[0] for f in r.fields[1:]]
    key = pick(fields, r"^PARCEL_?ID$", r"^PARCELNO$", r"PARCEL", r"^PIN$", r"^FOLIO$")
    print(f"  point file fields {fields}, key {key}")
    at, out, bad = fields.index(key), {}, 0
    for i in range(len(r)):
        try:  # some counties' files are outlines, a few with empty shapes that the reader refuses
            shp = r.shape(i)
            pts = shp.points
        except Exception:
            bad += 1
            continue
        if not pts:
            continue
        x, y = pts[0] if len(pts) == 1 else ((shp.bbox[0] + shp.bbox[2]) / 2, (shp.bbox[1] + shp.bbox[3]) / 2)
        lon, lat = to.transform(x, y)
        out[fl_key(r.record(i)[at])] = (round(lon, 6), round(lat, 6))
    if bad:
        print(f"  {bad} empty shapes skipped")
    return out


def fl_key(pin) -> str:
    """Parcel numbers are written with and without dashes and spaces in different files."""
    return re.sub(r"[^0-9A-Z]", "", str(pin or "").upper())


def fetch_fl(number: int):
    """One county from the Department of Revenue's final tax roll file (NAL) and its parcel point file."""
    def run(out: Path) -> int:
        county = FL_COUNTIES[number]
        year = date.today().year if date.today().month >= 11 else date.today().year - 1  # final rolls post in autumn
        nal = fl_folder(f"Tax Roll Data Files/NAL/{year}F")
        nal_path = next(p for n, p in nal.items() if f" {number} " in f" {n} ")
        pins = fl_folder(f"Map Data/{year}F/{year}F PIN")
        want = re.sub(r"[^a-z]", "", county.lower())
        tries = {want, want.replace("st", "saint", 1), want.replace("miamidade", "dade"), want.replace("miamidade", "miami")}
        found = sorted((p for n, p in pins.items() if re.sub(r"[^a-z]", "", n.lower().split("_")[0]) in tries),
                       key=lambda p: "condo" in p.lower())  # Miami-Dade also posts a separate condo point file
        print(f"  {county}: roll {nal_path}; points {found}")
        points = {}
        for pin_path in found:
            for k, v in fl_points(open_zip(FL_PORTAL + urllib.parse.quote(pin_path))).items():
                points.setdefault(k, v)
        z = open_zip(FL_PORTAL + urllib.parse.quote(nal_path))
        member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        cols = ["PARCEL_ID", "ASMNT_YR", "DOR_UC", "JV", "ACT_YR_BLT", "TOT_LVG_AREA", "NO_RES_UNTS", "SALE_PRC1",
                "SALE_YR1", "SALE_MO1", "QUAL_CD1", "PHY_ADDR1", "PHY_CITY", "PHY_ZIPCD"]

        def records():
            for r in zip_csv(z, member, cols):
                if r["DOR_UC"] in FL_KINDS:
                    r["TOT_LVG_AR"], r["NO_RES_UNT"] = r["TOT_LVG_AREA"], r["NO_RES_UNTS"]
                    r["_pt"] = points.get(fl_key(r["PARCEL_ID"]))
                    yield r
        print(f"  {county}: {len(points)} map points, sample {list(points.items())[:2]}")
        return write_rows(out, fl_rows(county, records()))
    return run


STANDALONE.update({f"{name} FL": fetch_fl(no) for no, name in FL_COUNTIES.items()})


# ---- Texas: each county's appraisal district posts its whole certified roll as free downloads. Texas does not make
# sale prices public, so Texas homes carry no sales; the comparison is with nearby homes' values, which is also
# what a Texas "unequal appraisal" protest asks about. Owner columns are in the files and are never read.
def shp_centers(z, member_dbf: str, key: str) -> dict[str, tuple[float, float]]:
    """Parcel key -> (lon, lat) of the middle of its outline's box, from a zipped shapefile in any projection."""
    import io
    import shapefile
    from pyproj import CRS, Transformer
    base = member_dbf[:-4]
    names = {n.lower(): n for n in z.namelist()}
    prj = z.read(names[(base + ".prj").lower()]).decode("latin-1")
    to = Transformer.from_crs(CRS.from_wkt(prj), 4326, always_xy=True)
    r = shapefile.Reader(shp=io.BytesIO(z.read(names[(base + ".shp").lower()])),
                         shx=io.BytesIO(z.read(names[(base + ".shx").lower()])),
                         dbf=io.BytesIO(z.read(names[(base + ".dbf").lower()])), encoding="latin-1")
    at = [f[0] for f in r.fields[1:]].index(key)
    out = {}
    for i in range(len(r)):
        try:
            b = r.shape(i).bbox
        except Exception:
            continue
        lon, lat = to.transform((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        out[str(r.record(i)[at]).strip()] = (round(lon, 6), round(lat, 6))
    return out


def tx_address(num, street, unit="") -> tuple[str, str] | None:
    num, street = str(num or "").strip(), " ".join(str(street or "").upper().split())
    if not num.isdigit() or not int(num) or not street:
        return None
    unit = " ".join(str(unit or "").upper().replace("#", " ").split())
    return str(int(num)), street + (f" #{unit}" if unit else "")


def tx_row(county, pin, addr, city, zipcode, kind, value, size, year, pt, value_year):
    if not addr or not pt or not kind or dollars(value) <= 0:
        return None
    return {"COUNTY_PIN": str(pin).strip(), "ANUMBER": addr[0], "ST_NAME": addr[1],
            "CTU_NAME": " ".join(str(city or "").split()).title(), "ZIP": str(zipcode or "").strip()[:5],
            "CO_NAME": county, "EMV_TOTAL": dollars(value), "TOTAL_TAX": 0, "FIN_SQ_FT": dollars(size),
            "YEAR_BUILT": dollars(year), "USECLASS1": f"Res {kind}", "DWELL_TYPE": kind,
            "SALE_DATE": None, "SALE_VALUE": None, "LON": pt[0], "LAT": pt[1], "VALUE_YEAR": value_year}


DCAD = "https://www.dallascad.org/ViewPDFs.aspx?type=3&id=\\\\DCAD.ORG\\WEB\\WEBDATA\\WEBFORMS\\"


def fetch_dallas_tx(out: Path) -> int:
    from collections import Counter
    year = date.today().year if date.today().month >= 8 else date.today().year - 1  # rolls are certified in July
    z = open_zip(DCAD + f"DATA%20PRODUCTS\\DCAD{year}_CURRENT.ZIP")
    use = {}
    for r in zip_csv(z, "LAND.CSV", ["ACCOUNT_NUM", "SECTION_NUM", "SPTD_CD"]):
        if r["SECTION_NUM"] == "1":
            use[r["ACCOUNT_NUM"]] = r["SPTD_CD"]
    print("  Dallas use codes:", Counter(use.values()).most_common(12))
    res: dict[str, tuple | None] = {}
    for r in zip_csv(z, "RES_DETAIL.CSV", ["ACCOUNT_NUM", "BLDG_CLASS_DESC", "YR_BUILT", "TOT_LIVING_AREA_SF"]):
        a = r["ACCOUNT_NUM"]
        res[a] = None if a in res else ("condo" if "CONDO" in r["BLDG_CLASS_DESC"].upper() else "single family",
                                        r["TOT_LIVING_AREA_SF"], r["YR_BUILT"])
    vals = {r["ACCOUNT_NUM"]: (r["TOT_VAL"], r["CITY_JURIS_DESC"]) for r in
            zip_csv(z, "ACCOUNT_APPRL_YEAR.CSV", ["ACCOUNT_NUM", "TOT_VAL", "CITY_JURIS_DESC"])}
    gz = open_zip(DCAD + f"GIS%20PRODUCTS\\PARCEL{year}.zip")
    dbf = next(n for n in gz.namelist() if n.lower().endswith(".dbf"))
    pts = shp_centers(gz, dbf, "Acct")
    print(f"  Dallas: {len(use)} land rows, {len(res)} houses, {len(vals)} values, {len(pts)} map points")
    rows = []
    for r in zip_csv(z, "ACCOUNT_INFO.CSV", ["ACCOUNT_NUM", "DIVISION_CD", "STREET_NUM", "FULL_STREET_NAME", "UNIT_ID",
                                             "PROPERTY_CITY", "PROPERTY_ZIPCODE"]):
        a = r["ACCOUNT_NUM"]
        h, v = res.get(a), vals.get(a)
        if r["DIVISION_CD"] != "RES" or not h or not v or not use.get(a, "").startswith("A1"):
            continue
        city = r["PROPERTY_CITY"] or v[1]
        row = tx_row("Dallas", a, tx_address(r["STREET_NUM"], r["FULL_STREET_NAME"], r["UNIT_ID"]), city,
                     r["PROPERTY_ZIPCODE"], h[0], v[0], h[1], h[2], pts.get(a), year)
        if row:
            rows.append(row)
    return write_rows(out, split_big_cities(rows))


HCAD = "https://download.hcad.org/data/"


def tab_rows(z, member: str, want: list[str]):
    """Rows of one tab-separated table inside a zip, wanted columns only (by heading)."""
    import csv
    import io
    name = next(n for n in z.namelist() if n.lower().endswith(member.lower()))
    with z.open(name) as raw:
        rd = csv.reader(io.TextIOWrapper(raw, encoding="latin-1", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)
        header = [h.strip() for h in next(rd)]
        keep = [(header.index(w), w) for w in want]
        for row in rd:
            yield {w: (row[i].strip() if i < len(row) else "") for i, w in keep}


def gdb_centers(z, key_hint: str = "acct") -> dict[str, tuple[float, float]]:
    """Parcel number -> (lon, lat) from a zipped file geodatabase's parcel layer (read with GDAL via pyogrio)."""
    import tempfile
    import pyogrio
    import shapely
    from pyproj import Transformer
    d = tempfile.mkdtemp()
    z.extractall(d)
    gdb = next(p for p in Path(d).rglob("*.gdb") if p.is_dir())
    layers = pyogrio.list_layers(gdb)
    print("  layers:", [tuple(x) for x in layers][:10])
    layer = next(str(n) for n, g in layers if g and "polygon" in str(g).lower())
    info = pyogrio.read_info(gdb, layer=layer)
    fields = list(info["fields"])
    print("  parcel layer", layer, "fields", fields, "crs", info.get("crs"))
    hints = (key_hint,) if isinstance(key_hint, str) else key_hint
    key = next(f for h in hints for f in fields if h.lower() in f.lower())
    print("  key", key)
    _, _, geoms, (keys,) = pyogrio.raw.read(gdb, layer=layer, columns=[key])
    shapes = shapely.from_wkb(geoms)
    keep = ~(shapely.is_missing(shapes) | shapely.is_empty(shapes))
    shapes, keys = shapes[keep], keys[keep]
    cent = shapely.centroid(shapes)
    to = Transformer.from_crs(info["crs"], 4326, always_xy=True)
    lon, lat = to.transform(shapely.get_x(cent), shapely.get_y(cent))
    return {str(k).strip(): (round(float(x), 6), round(float(y), 6)) for k, x, y in zip(keys, lon, lat) if k}


def fetch_harris_tx(out: Path) -> int:
    from collections import Counter
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    b = open_zip(HCAD + f"CAMA/{year}/Real_building_land.zip")
    homes: dict[str, tuple | None] = {}
    for r in tab_rows(b, "building_res.txt", ["acct", "property_use_cd", "impr_tp", "date_erected", "heat_ar"]):
        a = r["acct"]
        homes[a] = None if a in homes else (r["property_use_cd"], r["impr_tp"], r["heat_ar"], r["date_erected"])
    print("  Harris building uses:", Counter((h[0], h[1]) for h in homes.values() if h).most_common(15))
    del b
    pts = gdb_centers(open_zip(HCAD + "GIS/Parcels.zip"), "HCAD_NUM")
    print(f"  Harris: {len(homes)} buildings, {len(pts)} map points, sample {list(pts.items())[:2]}")
    a = open_zip(HCAD + f"CAMA/{year}/Real_acct_owner.zip")
    rows = []
    want = ["acct", "str_num", "str", "str_sfx", "str_sfx_dir", "str_pfx", "str_unit", "site_addr_2", "site_addr_3",
            "state_class", "tot_mkt_val"]
    for r in tab_rows(a, "real_acct.txt", want):
        h = homes.get(r["acct"])
        if not h or r["state_class"] not in ("A1",) or h[0] != "A1":
            continue
        street = " ".join(x for x in (r["str_pfx"], r["str"], r["str_sfx"], r["str_sfx_dir"]) if x)
        kind = "condo" if h[1] in ("1005", "1006") or r["str_unit"] else "single family"
        row = tx_row("Harris", r["acct"], tx_address(r["str_num"], street, r["str_unit"]), r["site_addr_2"],
                     r["site_addr_3"], kind, r["tot_mkt_val"], h[2], h[3], pts.get(r["acct"]), year)
        if row:
            rows.append(row)
    return write_rows(out, split_big_cities(rows))


STANDALONE.update({"Dallas TX": fetch_dallas_tx, "Harris TX": fetch_harris_tx})


# Many Texas appraisal districts post their roll in the same fixed-width "appraisal export" layout (Legacy 8.0.x):
# PROP.TXT (one line per property-owner; owner columns sit between the columns read here and are never cut out),
# IMP_INFO.TXT (improvements) and IMP_DET.TXT (improvement pieces with area and year built). Positions are 1-based
# from the districts' published layout.
PACS_PROP = {"prop_id": (1, 12), "prop_type_cd": (13, 5), "prop_val_yr": (18, 5), "geo_id": (547, 50),
             "situs_street_prefx": (1040, 10), "situs_street": (1050, 50), "situs_street_suffix": (1100, 10),
             "situs_city": (1110, 30), "situs_zip": (1140, 10), "imprv_state_cd": (2732, 10),
             "market_value": (4214, 14), "situs_num": (4460, 15), "situs_unit": (4475, 5)}
PACS_IMP = {"prop_id": (1, 12), "imprv_id": (17, 12), "imprv_type_cd": (29, 10), "imprv_state_cd": (64, 5)}
PACS_DET = {"prop_id": (1, 12), "imprv_id": (17, 12), "det_id": (29, 12), "type_cd": (41, 10), "type_desc": (51, 25), "yr_built": (86, 4),
            "area": (94, 15)}
# Pieces of a house that count as living area (main area and its upper floors), by code or description.
PACS_LIVING = re.compile(r"^(MA\d?|1ST|2ND|3RD|1/2|LA\d?|RES|MAIN|RESMAIN|RESUPPER|RESADDN|HSE|HOUSE)$|MAIN AREA|LIVING|FLOOR|STORY",
                         re.I)


def pacs_cut(line: str, cols: dict) -> dict:
    r = {k: line[a - 1:a - 1 + n].strip() for k, (a, n) in cols.items()}
    r["prop_id"] = r["prop_id"].lstrip("0")  # '000000000132' -> '132', as the districts' maps write it
    return r


PACS_LONG = {"PROP.TXT": "APPRAISAL_INFO.TXT", "IMP_INFO.TXT": "APPRAISAL_IMPROVEMENT_INFO.TXT",
             "IMP_DET.TXT": "APPRAISAL_IMPROVEMENT_DETAIL.TXT"}


def pacs_lines(z, suffix: str):
    """One table's lines; districts name the files either way (short 'PROP.TXT' or long 'APPRAISAL_INFO.TXT')."""
    import io
    name = next((n for n in z.namelist() if n.upper().endswith(PACS_LONG[suffix])), None) or \
        next(n for n in z.namelist() if n.upper().endswith(suffix))
    with z.open(name) as f:
        yield from io.TextIOWrapper(f, encoding="latin-1", newline="")


def pacs_rows(county: str, z, points: dict, value_year: int) -> list[dict]:
    from collections import Counter
    first_imp: dict[str, str] = {}
    nres: Counter = Counter()
    imp_states: Counter = Counter()
    imps: dict[str, set] = {}
    for line in pacs_lines(z, "IMP_INFO.TXT"):
        r = pacs_cut(line, PACS_IMP)
        st, tp = r["imprv_state_cd"].upper(), r["imprv_type_cd"].upper()
        imp_states[(tp, st)] += 1
        if (st.startswith("A") and st != "A2") or (not st and tp in ("R", "RES")):
            if r["imprv_id"] not in imps.setdefault(r["prop_id"], set()):  # some exports repeat a line per owner
                imps[r["prop_id"]].add(r["imprv_id"])
                nres[r["prop_id"]] += 1
            first_imp.setdefault(r["prop_id"], r["imprv_id"])
    print(f"  {county}: improvement type/state {imp_states.most_common(15)}")
    # Living area per residential improvement. A property counts when exactly one of its residential improvements has
    # living area (a garage or shed booked as its own improvement doesn't stop it; two houses on one lot do).
    imp_size: Counter = Counter()
    imp_built: dict[tuple, int] = {}
    codes: Counter = Counter()
    pieces: set = set()
    for line in pacs_lines(z, "IMP_DET.TXT"):
        r = pacs_cut(line, PACS_DET)
        p, imp = r["prop_id"], r["imprv_id"]
        if p not in imps or imp not in imps[p] or (p, r["det_id"]) in pieces:
            continue
        pieces.add((p, r["det_id"]))
        codes[(r["type_cd"], r["type_desc"])] += 1
        if PACS_LIVING.search(r["type_cd"]) or PACS_LIVING.search(r["type_desc"]):
            imp_size[(p, imp)] += dollars(r["area"])
            y = dollars(r["yr_built"])
            if 1800 < y <= value_year and ((p, imp) not in imp_built or y < imp_built[(p, imp)]):
                imp_built[(p, imp)] = y
    living: dict[str, list] = {}
    for (p, imp), a in imp_size.items():
        if a > 0:
            living.setdefault(p, []).append(imp)
    size: Counter = Counter()
    built: dict[str, int] = {}
    for p, ims in living.items():
        if len(ims) == 1:
            size[p] = imp_size[(p, ims[0])]
            if (p, ims[0]) in imp_built:
                built[p] = imp_built[(p, ims[0])]
    print(f"  {county}: {sum(1 for v in living.values() if len(v) > 1)} properties with several houses skipped")
    print(f"  {county}: improvement piece codes {codes.most_common(25)}")
    rows, states, seen = [], Counter(), set()
    for line in pacs_lines(z, "PROP.TXT"):
        r = pacs_cut(line, PACS_PROP)
        p = r["prop_id"]
        if p in seen or r["prop_type_cd"] != "R":
            continue
        seen.add(p)
        st = r["imprv_state_cd"].upper()
        states[st] += 1
        if p not in size or not st.startswith("A") or st == "A2":
            continue
        street = " ".join(x for x in (r["situs_street_prefx"], r["situs_street"], r["situs_street_suffix"]) if x)
        kind = "condo" if r["situs_unit"] else "single family"
        row = tx_row(county, p, tx_address(r["situs_num"], street, r["situs_unit"]), r["situs_city"], r["situs_zip"],
                     kind, r["market_value"], size[p], built.get(p, 0), points.get(p) or points.get(r["geo_id"]),
                     dollars(r["prop_val_yr"]) or value_year)
        if row:
            rows.append(row)
    print(f"  {county}: state codes {states.most_common(15)}; {len(size)} houses with area; {len(rows)} homes")
    return split_big_cities(tidy_cities(rows, county))


TRAVIS_PARCELS = "https://taxmaps.traviscountytx.gov/arcgis/rest/services/Parcels/FeatureServer/0"


def fetch_travis_tx(out: Path) -> int:
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request("https://traviscad.org/publicinformation", headers=UA),
                                  timeout=120).read().decode("utf-8", "replace")
    link = next(u for u in re.findall(r'href="([^"]+\.zip)"', page)
                if f"{year}" in u and "Certified" in urllib.parse.unquote(u) and "JSON" not in u.upper())
    print("  Travis roll:", link)
    z = open_zip(link)
    print("  files:", z.namelist()[:30])
    meta = get_json(TRAVIS_PARCELS, {"f": "json"})
    key = next(f["name"] for f in meta["fields"] if f["name"].upper() in ("PROP_ID", "PROPID", "PID"))
    points = {str(r[key]).strip(): r["_pt"] for r in table_rows(TRAVIS_PARCELS, [key], geom=True,
                                                                oid=meta.get("objectIdField") or "OBJECTID") if r["_pt"]}
    print(f"  Travis: {len(points)} map points")
    return write_rows(out, pacs_rows("Travis", z, points, year))


TARRANT_PARCELS = "https://mapit.tarrantcounty.com/arcgis/rest/services/Dynamic/TADParcels/FeatureServer/0"


def fetch_tarrant_tx(out: Path) -> int:
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    points = {str(r["ACCOUNT"]).strip().lstrip("0"): r["_pt"]
              for r in table_rows(TARRANT_PARCELS, ["ACCOUNT"], geom=True) if r["_pt"] and r.get("ACCOUNT")}
    print(f"  Tarrant: {len(points)} map points, sample {list(points.items())[:2]}")
    z = open_zip("https://www.tad.org/content/data-download/000_Tarrant_All_Taxing_Units.zip")
    return write_rows(out, pacs_rows("Tarrant", z, points, year))


EPCAD = "https://export.epcad.org/datasets/"


def fetch_elpaso_tx(out: Path) -> int:
    """El Paso's district posts its certified PACS export and a parcel map (file geodatabase) on its Open Government
    page (epcad.org/OpenGovernment)."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    raw = gdb_centers(open_zip(f"https://blob.epcad.org/gis/parcels{year}.zip"),
                      ("prop_id", "propid", "property_id", "pid", "account", "acct", "geo_id"))
    points = {}
    for k, v in raw.items():
        points.setdefault(k.split(".")[0].lstrip("0"), v)
        points.setdefault(k, v)
    print(f"  El Paso: {len(points)} map points, sample {list(points.items())[:2]}")
    z = open_zip(EPCAD + f"{year}_Certified_Export_Files.zip")
    return write_rows(out, pacs_rows("El Paso", z, points, year))


def fetch_kaufman_tx(out: Path) -> int:
    """Kaufman's district posts its certified PACS export and a parcel shapefile (kaufman-cad.org/public-info)."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request("https://kaufman-cad.org/public-info/", headers=UA),
                                  timeout=120).read().decode("utf-8", "replace")
    roll = next(u for u in re.findall(r'href="([^"]+\.zip)"', page) if f"{year}-Certified" in u)
    maps = urllib.request.urlopen(urllib.request.Request("https://kaufman-cad.org/digital-mapping-information/",
                                                         headers=UA), timeout=120).read().decode("utf-8", "replace")
    parcels = next(u for u in re.findall(r'href="([^"]+Parcels\.zip)"', maps, re.I))
    print("  Kaufman roll:", roll, "map:", parcels)
    pz = open_zip(parcels)
    dbf = next(n for n in pz.namelist() if n.lower().endswith(".dbf"))
    points = {k.split(".")[0].lstrip("0"): v for k, v in shp_centers(pz, dbf, "PROP_ID").items()}
    print(f"  Kaufman: {len(points)} map points, sample {list(points.items())[:2]}")
    return write_rows(out, pacs_rows("Kaufman", open_zip(roll), points, year))


def fetch_nueces_tx(out: Path) -> int:
    """Nueces' district posts its certified PACS export and parcel shapefiles on nuecescad.net/downloads-reports."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request("https://nuecescad.net/downloads-reports/", headers=UA),
                                  timeout=120).read().decode("utf-8", "replace")
    links = re.findall(r'href="([^"]+\.zip)"', page)
    roll = next(u for u in links if "Certified" in u and "Export" in u and f"/{year}/" in u)
    parcels = next(u for u in links if "NCAD_Parcels_" in u)  # newest is listed first
    print("  Nueces roll:", roll, "map:", parcels)
    pz = open_zip(parcels)
    dbf = next(n for n in pz.namelist() if n.lower().endswith(".dbf"))
    points = {k.split(".")[0].lstrip("0"): v for k, v in shp_centers(pz, dbf, "PROP_ID").items()}
    print(f"  Nueces: {len(points)} map points, sample {list(points.items())[:2]}")
    return write_rows(out, pacs_rows("Nueces", open_zip(roll), points, year))


def bis_rows(county: str, z, points: dict, value_year: int) -> list[dict]:
    """Homes from a BIS Consultants export (externalnal.tab: one line per parcel with situs, use code, heated area,
    year built, market value and estimated taxes). Districts name a few columns differently. Owner, mailing and
    agent columns are in the file and never read."""
    import csv
    import io
    from collections import Counter
    name = next(n for n in z.namelist() if n.lower().endswith("externalnal.tab"))
    with z.open(name) as raw:
        rd = csv.reader(io.TextIOWrapper(raw, encoding="latin-1", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)
        head = [h.strip() for h in next(rd)]
        col = lambda *names: next((head.index(n) for n in names if n in head), None)
        c = {"id": col("PARCEL ID", "ACCOUNT"), "alt": col("STRAP", "GEO ACCOUNT NUM"),
             "use": col("BUILDING PTD", "PARCEL USE CD"), "num": col("SITUS STREET NUM"),
             "street": col("SITUS STREET NAME"), "sfx": col("SITUS STREET SFX"), "unit": col("SITUS UNIT"),
             "city": col("SITUS CITY"), "area": col("BLDG HEAT AREA"), "year": col("YEAR_BUILT"), "value": col("MKT VAL")}
        taxes = [i for i, h in enumerate(head) if re.fullmatch(r"T\d+ ESTIMATED TAX", h)]
        print(f"  {county}: columns used {c}, {len(taxes)} tax columns")
        rows, uses, hit = [], Counter(), 0
        for line in rd:
            g = lambda k: line[c[k]].strip() if c[k] is not None and c[k] < len(line) else ""
            use = g("use").upper()
            uses[use] += 1
            if not use.startswith("A") or use.startswith("A2"):
                continue
            p, alt = g("id"), g("alt")
            pt = points.get(p.lstrip("0")) or points.get(p) or points.get(alt) or points.get(alt.lstrip("0"))
            hit += bool(pt)
            street = " ".join(x for x in (g("street"), g("sfx")) if x)
            row = tx_row(county, p, tx_address(g("num"), street, g("unit")), g("city"), "", "single family", g("value"),
                         g("area"), g("year"), pt, value_year)
            if row and row["FIN_SQ_FT"] > 0:
                tax = sum(float(line[i] or 0) for i in taxes if i < len(line) and re.fullmatch(r"-?[\d.]+", line[i].strip() or "0"))
                row["TOTAL_TAX"] = round(tax) if tax > 0 else 0
                rows.append(row)
    print(f"  {county}: use codes {uses.most_common(12)}; {hit} homes placed on the map; {len(rows)} homes")
    return split_big_cities(tidy_cities(rows, county))


def fetch_johnson_tx(out: Path) -> int:
    """Johnson's district posts its certified roll (BIS export) and a parcel shapefile on johnsoncad.com/downloads."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request("https://johnsoncad.com/downloads/", headers=UA),
                                  timeout=120).read().decode("utf-8", "replace")
    links = re.findall(r'href="([^"]+\.zip)"[^>]*>(.*?)</a>', page, re.S)
    roll = next(u for u, label in links if f"{year} Certified Records" in re.sub(r"<[^>]+>", "", label))
    gis = next(u for u, label in links if "GIS Data" in re.sub(r"<[^>]+>", "", label))
    print("  Johnson roll:", roll, "map:", gis)
    gz = open_zip(gis)
    dbf = next(n for n in gz.namelist() if n.lower().endswith("parcels.dbf"))
    raw = shp_centers(gz, dbf, "GIS")
    print(f"  Johnson: {len(raw)} map points, sample {list(raw.items())[:3]}")
    points = {}
    for k, v in raw.items():
        points[k] = v
        points.setdefault(k.split(".")[0].lstrip("0"), v)
    return write_rows(out, bis_rows("Johnson", open_zip(roll), points, year))


def fetch_gregg_tx(out: Path) -> int:
    """Gregg's district posts its certified roll (BIS export) and a parcel shapefile (key prop_id) on gcad.org/download."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request("https://gcad.org/download/", headers=UA),
                                  timeout=120).read().decode("utf-8", "replace")
    links = re.findall(r'href="([^"]+\.zip)"', page)
    roll = next(u for u in links if f"{year}-Certified-Real" in u)
    parcels = next(u for u in links if f"{year}-Parcel-Shape" in u)
    print("  Gregg roll:", roll, "map:", parcels)
    pz = open_zip(parcels)
    dbf = next(n for n in pz.namelist() if n.lower().endswith(".dbf") and "parcel" in n.lower())
    points = {k.split(".")[0].lstrip("0"): v for k, v in shp_centers(pz, dbf, "prop_id").items()}
    print(f"  Gregg: {len(points)} map points, sample {list(points.items())[:2]}")
    return write_rows(out, bis_rows("Gregg", open_zip(roll), points, year))


def fetch_grayson_tx(out: Path) -> int:
    """Grayson's district posts its PACS export (as of the latest supplement) and parcel shapefiles (key PROP_ID)."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    pz = open_zip("https://maps.graysonappraisal.org/shapefilesforwebsite/graysoncad.zip")
    points = {k.split(".")[0].lstrip("0"): v for k, v in shp_centers(pz, "Parcels.dbf", "PROP_ID").items()}
    print(f"  Grayson: {len(points)} map points, sample {list(points.items())[:2]}")
    return write_rows(out, pacs_rows("Grayson", open_zip("https://maps.graysonappraisal.org/ORR_Export/GCAD_Export.zip"),
                                     points, year))


def fetch_brazos_tx(out: Path) -> int:
    """Brazos' district posts its certified PACS export (brazoscad.org/certified-data-downloads) and certified parcel
    shapefiles (brazoscad.org/tax-information/gis, key PROP_ID)."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read().decode("utf-8", "replace")
    roll = next(u for u in re.findall(r'href="([^"]+\.zip)"', get("https://brazoscad.org/certified-data-downloads/"))
                if f"/{year}-CERTIFIED" in u.upper())
    gis = re.findall(r'href="([^"]+BrazosCADParcels_[^"]+\.zip)"[^>]*>([^<]*)', get("https://brazoscad.org/tax-information/gis/"))
    parcels = next((u for u, label in gis if f"{year} Certified" in label), gis[0][0])
    print("  Brazos roll:", roll, "map:", parcels)
    pz = open_zip(parcels)
    dbf = next(n for n in pz.namelist() if n.lower().endswith(".dbf"))
    points = {k.split(".")[0].lstrip("0"): v for k, v in shp_centers(pz, dbf, "PROP_ID").items()}
    print(f"  Brazos: {len(points)} map points, sample {list(points.items())[:2]}")
    return write_rows(out, pacs_rows("Brazos", open_zip(roll), points, year))


def fetch_cameron_tx(out: Path) -> int:
    """Cameron's district posts its certified PACS export and a public parcel shapefile (key PROP_ID) on
    cameroncad.org/Pages/Data."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request("https://www.cameroncad.org/Pages/Data", headers=UA),
                                  timeout=120).read().decode("utf-8", "replace")
    links = [urllib.parse.urljoin("https://www.cameroncad.org/", u) for u in re.findall(r'href="([^"]+\.zip)"', page)]
    roll = next(u for u in links if f"cameron-{year}-certified-appraisal-export" in u)
    parcels = next(u for u in links if "parcels_public" in u)
    print("  Cameron roll:", roll, "map:", parcels)
    pz = open_zip(parcels)
    points = {k.split(".")[0].lstrip("0"): v for k, v in shp_centers(pz, "parcels_public.dbf", "PROP_ID").items()
              if k.split(".")[0].lstrip("0")}
    print(f"  Cameron: {len(points)} map points, sample {list(points.items())[:2]}")
    return write_rows(out, pacs_rows("Cameron", open_zip(roll), points, year))


def fetch_jefferson_tx(out: Path) -> int:
    """Jefferson's district posts its certified PACS export and a parcel shapefile (key Prop_ID) on jcad.org/data-download."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request("https://jcad.org/data-download/", headers=UA),
                                  timeout=120).read().decode("utf-8", "replace")
    links = re.findall(r'href="([^"]+\.zip)"', page)
    roll = next(u for u in links if f"CERTIFIED-{year}_0_PUBLIC" in u or f"{year}-CERTIFIED_{year}_0_PUBLIC" in u)
    parcels = next(u for u in links if "JCAD_GIS" in u)
    print("  Jefferson roll:", roll, "map:", parcels)
    pz = open_zip(parcels)
    dbf = next(n for n in pz.namelist() if n.lower().endswith("parcels.dbf"))
    points = {k.split(".")[0].lstrip("0"): v for k, v in shp_centers(pz, dbf, "Prop_ID").items()
              if k.split(".")[0].lstrip("0")}
    print(f"  Jefferson: {len(points)} map points, sample {list(points.items())[:2]}")
    return write_rows(out, pacs_rows("Jefferson", open_zip(roll), points, year))


def fetch_taylor_tx(out: Path) -> int:
    """Taylor's district posts its certified PACS roll and parcel shapefiles (key PROP_ID) on taylor-cad.org/data-downloads."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request("https://taylor-cad.org/data-downloads/", headers=UA),
                                  timeout=120).read().decode("utf-8", "replace")
    links = re.findall(r'href="([^"]+\.zip)"', page)
    roll = next(u for u in links if f"TaylorCAD_{year}_Certified_Appr_Roll" in u)
    parcels = next(u for u in links if "GIS_Shapefile" in u)
    print("  Taylor roll:", roll, "map:", parcels)
    pz = open_zip(parcels)
    dbf = next(n for n in pz.namelist() if n.lower().endswith("parcels.dbf"))
    points = {k.split(".")[0].lstrip("0"): v for k, v in shp_centers(pz, dbf, "PROP_ID").items()
              if k.split(".")[0].lstrip("0")}
    print(f"  Taylor: {len(points)} map points, sample {list(points.items())[:2]}")
    return write_rows(out, pacs_rows("Taylor", open_zip(roll), points, year))


def fetch_ector_tx(out: Path) -> int:
    """Ector's district posts its certified real-property roll as a spreadsheet and a parcel file with each parcel's
    latitude and longitude (ectorcad.org/home/downloads). The roll has no situs city, so the city taxing unit names it."""
    import io
    import tempfile
    import openpyxl
    import shapefile
    from collections import Counter
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request("https://www.ectorcad.org/home/downloads", headers=UA),
                                  timeout=120).read().decode("utf-8", "replace")
    links = [urllib.parse.urljoin("https://www.ectorcad.org/", u) for u in re.findall(r'href="([^"]+\.ZIP)"', page, re.I)]
    roll = next(u for u in links if f"{year}_CERTIFIED_RE_APPRAISAL_ROLL" in u.upper())
    parcels = next(u for u in links if "SURFACEPARCEL" in u.upper())
    print("  Ector roll:", roll, "map:", parcels)
    pz = open_zip(parcels)
    names = {n.lower(): n for n in pz.namelist()}
    r = shapefile.Reader(dbf=io.BytesIO(pz.read(names["surfaceparcel.dbf"])), encoding="latin-1")
    fields = [f[0] for f in r.fields[1:]]
    ip, ilat, ilon = fields.index("PIN"), fields.index("Latitude"), fields.index("Longitude")
    points = {}
    for rec in r.iterRecords():
        try:
            lat, lon = float(rec[ilat]), float(rec[ilon])
        except (TypeError, ValueError):
            continue
        if 25 < lat < 37 and -107 < lon < -93:
            points[str(rec[ip]).strip()] = (round(lon, 6), round(lat, 6))
    print(f"  Ector: {len(points)} map points, sample {list(points.items())[:2]}")
    z = open_zip(roll)
    with tempfile.TemporaryFile() as tmp:
        tmp.write(z.read(next(n for n in z.namelist() if n.lower().endswith(".xlsx"))))
        tmp.seek(0)
        it = openpyxl.load_workbook(tmp, read_only=True).worksheets[0].iter_rows(values_only=True)
        head = [str(h or "").strip() for h in next(it)]
        col = {h: i for i, h in enumerate(head) if h != "CITY"}
        tax_city = max(i for i, h in enumerate(head) if h == "CITY")  # the second CITY column is the taxing city
        g = lambda row, h: str(row[col[h]] if col[h] < len(row) and row[col[h]] is not None else "").strip()
        rows, uses = [], Counter()
        for row in it:
            use = g(row, "PROPERTY_CLASSIFICATION_CODE").upper()
            uses[use] += 1
            if not use.startswith("A") or use.startswith("A2"):
                continue
            city = str(row[tax_city] or "").strip() if tax_city < len(row) else ""
            city = re.sub(r"^CITY OF\s+", "", re.sub(r"^\d+-", "", city.upper()).strip()).strip() or "Ector County"
            street = " ".join(x for x in (g(row, "STREET_DIRECTION"), g(row, "STREET_NAME"), g(row, "STREET_SUFFIX")) if x)
            kind = "condo" if "CONDO" in g(row, "IMPROVEMENT_TYPE").upper() else "single family"
            out_row = tx_row("Ector", g(row, "ACCOUNT_NUMBER"), tx_address(g(row, "STREET_NUMBER"), street, ""), city, "",
                             kind, g(row, "TOTAL_VALUE"), g(row, "IMPROVEMENT_AREA"), g(row, "YEAR_BUILT"),
                             points.get(g(row, "GIS_IDENTIFICATION_NUM")), year)
            if out_row and out_row["FIN_SQ_FT"] > 0:
                rows.append(out_row)
    print(f"  Ector: use codes {uses.most_common(12)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Ector")))


BASTROP_PARCELS = "https://services3.arcgis.com/wdTkTU0MdZbNBEZy/ArcGIS/rest/services/ParcelARI/FeatureServer/0"


def fetch_bastrop_tx(out: Path) -> int:
    """Bastrop's district posts its certified roll (BIS export) on bastropcad.org; the parcel map is its public
    ParcelARI layer."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request("https://bastropcad.org/exports-valuation-reports/",
                                                         headers=UA), timeout=120).read().decode("utf-8", "replace")
    roll = next(u for u in re.findall(r'href="([^"]+\.zip)"', page) if f"{year}-RE-PUBLIC" in u and "CERTIFICATION" in u)
    roll = urllib.parse.urljoin("https://bastropcad.org/", roll)
    meta = get_json(BASTROP_PARCELS, {"f": "json"})
    names = [f["name"] for f in meta["fields"]]
    keys = [k for k in ("prop_id", "PROP_ID", "geo_id", "pid") if k in names]
    print("  Bastrop roll:", roll, "map keys:", keys, "fields:", [n for n in names if not HIDE_FIELD.search(n)])
    points = {}
    for r in table_rows(BASTROP_PARCELS, keys, geom=True, oid=meta.get("objectIdField") or "objectid"):
        if r["_pt"]:
            for k in keys:
                v = str(r.get(k) or "").strip().split(".")[0]
                if v:
                    points.setdefault(v, r["_pt"])
                    points.setdefault(v.lstrip("0"), r["_pt"])
    print(f"  Bastrop: {len(points)} map keys, sample {list(points.items())[:3]}")
    return write_rows(out, bis_rows("Bastrop", open_zip(roll), points, year))


def layer_points(url: str, county: str) -> dict:
    """Parcel key -> (lon, lat) from a district's public parcel layer keyed by prop_id (BIS Consultants hosts one
    '<District>CADWebService' layer per district on ArcGIS Online)."""
    meta = get_json(url, {"f": "json"})
    names = [f["name"] for f in meta["fields"]]
    keys = [k for k in ("prop_id", "PROP_ID", "geo_id", "pid") if k in names]
    points = {}
    for r in table_rows(url, keys, geom=True, oid=meta.get("objectIdField") or "objectid"):
        if r["_pt"]:
            for k in keys:
                v = str(r.get(k) or "").strip().split(".")[0]
                if v:
                    points.setdefault(v, r["_pt"])
                    points.setdefault(v.lstrip("0"), r["_pt"])
    print(f"  {county}: {len(points)} map keys ({keys}), sample {list(points.items())[:2]}")
    return points


BELL_PARCELS = "https://services7.arcgis.com/EHW2HuuyZNO7DZct/arcgis/rest/services/BellCADWebService/FeatureServer/0"


def fetch_bell_tx(out: Path) -> int:
    """Bell's district posts its certified roll (BIS export) on bellcad.org/data-portal; the map is its public
    BellCADWebService parcel layer."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request("https://bellcad.org/data-portal/", headers=UA),
                                  timeout=120).read().decode("utf-8", "replace")
    links = re.findall(r'(//bellcad\.org/wp-content/uploads/[^"&\s<>]+\.zip)', page)
    roll = "https:" + next(u for u in links if f"{year}-Bell-County-Certified-Export" in u)
    print("  Bell roll:", roll)
    return write_rows(out, bis_rows("Bell", open_zip(roll), layer_points(BELL_PARCELS, "Bell"), year))


GUADALUPE_PARCELS = "https://services9.arcgis.com/1l4hbpt78hjlsIcl/arcgis/rest/services/GuadalupeCADWebService/FeatureServer/0"


def fetch_guadalupe_tx(out: Path) -> int:
    """Guadalupe's district posts its certified PACS roll (newest supplement) on guadalupead.org/certified-appraisal-roll;
    the map is its public GuadalupeCADWebService parcel layer (prop_id)."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request("https://guadalupead.org/certified-appraisal-roll/", headers=UA),
                                  timeout=120).read().decode("utf-8", "replace")
    links = [u for u in re.findall(r'href="([^"]+\.zip)"', page)
             if f"/{year}-GCO-" in u and "MINERAL" not in u.upper()]
    supp = lambda u: int((re.findall(r"Supp\D*(\d+)", u, re.I) or ["0"])[-1])
    roll = max(links, key=supp)
    print("  Guadalupe roll:", roll)
    return write_rows(out, pacs_rows("Guadalupe", open_zip(roll), layer_points(GUADALUPE_PARCELS, "Guadalupe"), year))


SMITH_PARCELS = "https://services5.arcgis.com/KgTmADyzXWOLUPKd/arcgis/rest/services/Parcels/FeatureServer/0"


def fetch_smith_tx(out: Path) -> int:
    """Smith's district posts its certified real-property roll as CSV (smithcad.org/downloads.html); the roll has no
    situs city, so the county 911 district's public parcel layer (PIN = roll account) gives the point, city and ZIP."""
    from collections import Counter
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    places = {}
    for r in table_rows(SMITH_PARCELS, ["PIN", "POSTAL_CITY", "ZIPCODE"], geom=True):
        pin = str(r.get("PIN") or "").strip().upper()
        if pin and r["_pt"]:
            places.setdefault(pin, (r["_pt"], r.get("POSTAL_CITY") or "", str(r.get("ZIPCODE") or "")))
    print(f"  Smith: {len(places)} map points, sample {list(places.items())[:2]}")
    z = open_zip(f"https://www.smithcad.org/data/{year}/{year}_Real_Property_Certifled_AppraisalRoll_cd.zip")
    member = next(n for n in z.namelist() if n.lower().endswith("extract1.csv"))
    taxes = [f"D{i}_TAX" for i in range(1, 28)]
    want = ["ACCOUNT NUM", "USE CODE", "STREET_NUMBER", "STREET_DIRECTION", "STREET_NAME", "STREET_SUFFIX", "MKT VAL",
            "IMPROVEMENT TYPE", "HEATED AREA", "YEAR_BUILT"] + taxes
    rows, uses, kinds = [], Counter(), Counter()
    for r in zip_csv(z, member, want):
        use = r["USE CODE"].strip().upper()
        imp = r["IMPROVEMENT TYPE"].strip().upper()
        uses[use[:2]] += 1
        if not use.startswith("A"):
            continue
        kinds[imp] += 1
        if "MOBILE" in imp or "MANUF" in imp:
            continue
        place = places.get(r["ACCOUNT NUM"].strip().upper())
        if not place:
            continue
        street = " ".join(x for x in (r["STREET_DIRECTION"], r["STREET_NAME"], r["STREET_SUFFIX"]) if x.strip())
        kind = "condo" if "CONDO" in imp or "TOWN" in imp else "single family"
        row = tx_row("Smith", r["ACCOUNT NUM"], tx_address(r["STREET_NUMBER"], street), place[1], place[2], kind,
                     r["MKT VAL"], r["HEATED AREA"], r["YEAR_BUILT"], place[0], year)
        if row and row["FIN_SQ_FT"] > 0:
            row["TOTAL_TAX"] = round(sum(float(v) for v in (r[t].replace(",", "") for t in taxes)
                                         if re.fullmatch(r"-?[\d.]+", v)))
            rows.append(row)
    print(f"  Smith: use codes {uses.most_common(12)}; improvement types {kinds.most_common(12)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Smith")))


def fetch_galveston_tx(out: Path) -> int:
    """Galveston's district posts its certified PACS roll (galvestoncad.org/preliminary-and-certified-roll-export-data)
    and a parcel shapefile keyed by PID, the property id (galvestoncad.org/gis-data)."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read().decode("utf-8", "replace")
    rolls = re.findall(r'href="([^"]+\.zip)"', get("https://galvestoncad.org/preliminary-and-certified-roll-export-data/"))
    roll = next(u for u in rolls if f"/{year}" in u and "CERT" in u.upper())
    parcels = next(u for u in re.findall(r'href="([^"]+\.zip)"', get("https://galvestoncad.org/gis-data/"))
                   if u.rstrip("/").endswith("/parcels.zip"))
    print("  Galveston roll:", roll, "map:", parcels)
    points = {k.split(".")[0].lstrip("0"): v for k, v in shp_centers(open_zip(parcels), "parcels.dbf", "PID").items()}
    print(f"  Galveston: {len(points)} map points, sample {list(points.items())[:2]}")
    return write_rows(out, pacs_rows("Galveston", open_zip(roll), points, year))


MIDLAND_PAGE = "https://midcad.org/open-records/"
MIDLAND_PARCELS = "https://services5.arcgis.com/1pOc2HE5GDuzMESK/arcgis/rest/services/MidlandCADWebService/FeatureServer/0"


def delim_rows(z, member_test, want: list[str]):
    """Rows of one delimited text file inside a zip (tab, pipe or comma, read from the heading line), holding only
    the wanted columns."""
    import csv
    import io
    name = next(n for n in z.namelist() if member_test(n))
    with z.open(name) as raw:
        text = io.TextIOWrapper(raw, encoding="latin-1", newline="")
        first = text.readline()
        sep = max("\t|,", key=first.count)
        header = [h.strip().strip('"') for h in first.rstrip("\r\n").split(sep)]
        keep = [(header.index(w), w) for w in want if w in header]
        for row in csv.reader(text, delimiter=sep):
            yield {w: (row[i].strip() if i < len(row) else "") for i, w in keep}


def prop_key(v) -> str:
    """'R000012345' and 'R12345' both become 'R12345'."""
    m = re.fullmatch(r"([A-Za-z]*)0*(\d+)", str(v or "").strip())
    return (m.group(1).upper() + m.group(2)) if m else ""


def fetch_midland_tx(out: Path) -> int:
    """Midland's district posts its certified roll free on midcad.org/open-records: a 'collectors' file (situs
    address, state use code, land and improvement values) and a 'web' file (building segments with size and year
    built). Owner columns are never read. The map is its public MidlandCADWebService parcel layer (prop_id_text)."""
    from collections import Counter, defaultdict
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    page = urllib.request.urlopen(urllib.request.Request(MIDLAND_PAGE, headers=UA), timeout=120).read().decode("utf-8", "replace")
    links = re.findall(r'href="([^"]+\.zip)"', page)
    coll = next(u for u in links if f"/{year}-MIDLAND-CERTIFIED-COLLECTORS" in u.upper().replace("%20", "-"))
    web = next(u for u in links if f"/{year}-MIDLAND-CERTIFIED-WEB" in u.upper().replace("%20", "-"))
    print("  Midland roll:", coll, web)
    points = {}
    for r in table_rows(MIDLAND_PARCELS, ["prop_id_text"], geom=True, oid="ObjectID_1"):
        k = prop_key(r.get("prop_id_text"))
        if k and r["_pt"]:
            points.setdefault(k, r["_pt"])
    print(f"  Midland: {len(points)} map points, sample {list(points.items())[:2]}")
    wz = open_zip(web)
    main_codes = {r["webxbld_code"] for r in delim_rows(wz, lambda n: n.lower().endswith("export_webxbld.txt"),
                                                        ["webxbld_code", "webxbld_ma"]) if r["webxbld_ma"].lower() == "true"}
    print("  Midland main-area codes:", sorted(main_codes))
    segs = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))  # id -> impseq -> [sqft, year, biggest piece]
    for r in delim_rows(wz, lambda n: n.lower().endswith("export_webbld.txt"),
                        ["webbld_id", "webbld_impseq", "webbld_code", "webbld_constyr", "webbld_sqft"]):
        code = r["webbld_code"].upper()
        if code not in main_codes or code.startswith("MH"):
            continue
        s = segs[prop_key(r["webbld_id"])][r["webbld_impseq"]]
        sq = dollars(r["webbld_sqft"])
        s[0] += sq
        if sq > s[2]:
            s[1], s[2] = dollars(r["webbld_constyr"]), sq
    cz = open_zip(coll)
    want = ["collector_id", "collector_yr", "collector_strnum", "collector_strdir", "collector_street", "collector_strsfx",
            "collector_unitnum", "collector_strzip", "collector_lndhs", "collector_lndnonhs", "collector_imphs",
            "collector_impnonhs", "collector_ptdimphs", "collector_ptdimpnonhs", "collector_ptdlndhs", "collector_ptdlndnonhs"]
    rows, codes, why, seen = [], Counter(), Counter(), set()
    for r in delim_rows(cz, lambda n: n.lower().endswith(".txt"), want):
        k = prop_key(r["collector_id"])
        if not k.startswith("R") or k in seen:
            continue
        seen.add(k)
        ptd = (r.get("collector_ptdimphs") or r.get("collector_ptdimpnonhs") or "").upper()
        codes[ptd[:2]] += 1
        if not ptd.startswith(("A1", "A3", "A4")):
            why["not A1/A3/A4"] += 1
            continue
        b = [v for v in segs.get(k, {}).values() if v[0] > 0]
        if len(b) != 1:
            why[f"{min(len(b), 2)} houses"] += 1
            continue
        pt = points.get(k)
        if not pt:
            why["no point"] += 1
            continue
        street = " ".join(x for x in (r["collector_strdir"], r["collector_street"], r["collector_strsfx"]) if x.strip())
        value = sum(dollars(r.get(c)) for c in ("collector_lndhs", "collector_lndnonhs", "collector_imphs", "collector_impnonhs"))
        row = tx_row("Midland", k, tx_address(r["collector_strnum"], street, r["collector_unitnum"]), "",
                     r["collector_strzip"], "condo" if ptd.startswith("A4") else "single family", value, b[0][0], b[0][1], pt, year)
        if row:
            rows.append(row)
        else:
            why["no address or value"] += 1
    print(f"  Midland: state codes {codes.most_common(10)}; left out {dict(why)}; {len(rows)} homes")
    pts = [(x["LON"], x["LAT"]) for x in rows]
    for row, city, zc in zip(rows, places_at(pts, "48"), zips_at(pts)):
        row["CTU_NAME"] = city.title() if city else ""
        if not re.fullmatch(r"7\d{4}", row["ZIP"]):
            row["ZIP"] = zc
    return write_rows(out, split_big_cities(tidy_cities(rows, "Midland")))


BRAZORIA_ROLLS = "kZYMUV7ZD6GgiyP3moR0gLKHGc1l5Qd0c9xV"  # pCloud public folder "2026 Certified Roll Data" on brazoriacad.org
BRAZORIA_PARCELS = "https://services6.arcgis.com/j94FvPaik4etwHFk/arcgis/rest/services/BrazoriaCADWebService/FeatureServer/0"


def fetch_brazoria_tx(out: Path) -> int:
    """Brazoria's district shares its certified PACS roll in a public pCloud folder linked from
    brazoriacad.org/public-gis-and-property-data-downloads; the map is its public BrazoriaCADWebService layer."""
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    files = []

    def walk(node):
        if node.get("isfolder"):
            for c in node.get("contents") or []:
                walk(c)
        elif node.get("name", "").lower().endswith(".zip"):
            files.append(node)
    walk(get_json("https://api.pcloud.com/showpublink", {"code": BRAZORIA_ROLLS})["metadata"])
    roll = next(f for f in files if re.match(rf"{year}-\d\d-\d\d_{year}_BRAZORIA_COUNTY_CERTIFIED", f["name"].upper()))
    link = get_json("https://api.pcloud.com/getpublinkdownload", {"code": BRAZORIA_ROLLS, "fileid": roll["fileid"]})
    url = "https://" + link["hosts"][0] + link["path"]
    print("  Brazoria roll:", roll["name"], roll.get("size"))
    z = open_zip(url)
    print("  Brazoria files:", [n for n in z.namelist()][:30])
    return write_rows(out, pacs_rows("Brazoria", z, layer_points(BRAZORIA_PARCELS, "Brazoria"), year))


BEXAR_SARA = "https://gis.sara-tx.org/ags1/rest/services/FW_Bexar/BCAD_Parcels_PROD/FeatureServer/0"
BEXAR_CITIES = "https://services2.arcgis.com/82iS1Pc7dgs3LFZv/arcgis/rest/services/Bexar_parcels_all/FeatureServer/0"


def fetch_bexar_tx(out: Path) -> int:
    """Bexar's appraisal roll as the San Antonio River Authority republishes it (BCAD_Parcels_PROD: value, living area,
    year built, state code, situs); its situs city is blank, so a public copy of the district's parcel file gives the city."""
    from collections import Counter
    cities = {}
    for r in table_rows(BEXAR_CITIES, ["Prop_ID", "SITUS_CITY"], oid="FID"):
        c = str(r.get("SITUS_CITY") or "").strip()
        if c and r.get("Prop_ID") is not None:
            cities[str(r["Prop_ID"]).split(".")[0]] = c
    print(f"  Bexar: {len(cities)} city names, {Counter(cities.values()).most_common(8)}")
    want = ["Prop_id", "Prop_yr", "Yr_blt", "Sq_ft", "State_cd", "Market_val", "Situs_num", "Situs_street_prefix",
            "Situs_street", "Situs_street_sufix", "Situs_unit", "Situs_Zip"]
    rows, states, years = [], Counter(), Counter()
    for r in table_rows(BEXAR_SARA, want, geom=True):
        st = str(r.get("State_cd") or "").strip().upper()
        states[st] += 1
        if not st.startswith("A") or st.startswith("A2") or not r["_pt"]:
            continue
        yr = int(r.get("Prop_yr") or 0)
        years[yr] += 1
        pid = str(r.get("Prop_id") or "").split(".")[0]
        street = " ".join(str(r.get(k) or "").strip() for k in ("Situs_street_prefix", "Situs_street", "Situs_street_sufix")
                          if str(r.get(k) or "").strip())
        unit = str(r.get("Situs_unit") or "").strip()
        zipcode = str(r.get("Situs_Zip") or "").strip()[:5]
        row = tx_row("Bexar", pid, tx_address(r.get("Situs_num"), street, unit), cities.get(pid, ""), zipcode,
                     "condo" if unit else "single family", r.get("Market_val"), r.get("Sq_ft"), r.get("Yr_blt"),
                     r["_pt"], yr)
        if row and row["FIN_SQ_FT"] > 0:
            rows.append(row)
    # That copy's city is often the owner's mailing city (Houston, Anchorage...): name each home by its ZIP's usual city.
    by_zip: dict[str, Counter] = {}
    for row in rows:
        if row["CTU_NAME"]:
            by_zip.setdefault(row["ZIP"], Counter())[row["CTU_NAME"]] += 1
    for row in rows:
        top = by_zip.get(row["ZIP"])
        row["CTU_NAME"] = top.most_common(1)[0][0] if top else ""
    print(f"  Bexar: state codes {states.most_common(12)}; value years {years.most_common(4)}; {len(rows)} homes; "
          f"cities {Counter(r['CTU_NAME'] for r in rows).most_common(25)}")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Bexar")))


DENTON_PARCELS = "https://services1.arcgis.com/qr14biwnHA6Vis6l/arcgis/rest/services/Denton_CAD_Parcels/FeatureServer/0"


def fetch_denton_tx(out: Path) -> int:
    """Denton's appraisal roll as a public parcel layer (Denton_CAD_Parcels: tax year, state code, market value, main
    living area, year built, situs). A property with several owners has one row per owner, so values are summed by pid."""
    from collections import Counter
    want = ["pid", "pYear", "stateCodes", "situsStreetNumb", "situs_street_address", "situsCity", "situsZip",
            "imprvActualYearBuilt", "imprvMainArea", "imprvClasses", "ownerMarketValue", "ownerPct"]
    props, states, years = {}, Counter(), Counter()
    for r in table_rows(DENTON_PARCELS, want, geom=True):
        st = str(r.get("stateCodes") or "").strip().upper()
        states[st] += 1
        if not st.startswith("A") or st.startswith("A2") or not r["_pt"]:
            continue
        pid = str(r.get("pid") or "").split(".")[0]
        p = props.get(pid)
        if p:
            p["value"] += dollars(r.get("ownerMarketValue"))
        else:
            props[pid] = {**r, "value": dollars(r.get("ownerMarketValue"))}
    rows = []
    for pid, r in props.items():
        yr = int(r.get("pYear") or 0)
        years[yr] += 1
        num = str(r.get("situsStreetNumb") or "").strip()
        full = " ".join(str(r.get("situs_street_address") or "").upper().split())
        street = full[len(num):].strip() if num and full.startswith(num + " ") else ""
        unit = ""
        m = re.search(r"\s+(?:UNIT|APT|#|STE)\s*([\w-]+)$", street)
        if m:
            street, unit = street[:m.start()].strip(), m.group(1)
        row = tx_row("Denton", pid, tx_address(num, street, unit), r.get("situsCity"), r.get("situsZip"),
                     "condo" if unit else "single family", r["value"], r.get("imprvMainArea"),
                     r.get("imprvActualYearBuilt"), r["_pt"], yr)
        if row and row["FIN_SQ_FT"] > 0:
            rows.append(row)
    print(f"  Denton: state codes {states.most_common(12)}; tax years {years.most_common(4)}; {len(rows)} homes")
    return write_rows(out, split_big_cities(tidy_cities(rows, "Denton")))


STANDALONE.update({"Travis TX": fetch_travis_tx, "Tarrant TX": fetch_tarrant_tx, "El Paso TX": fetch_elpaso_tx,
                   "Kaufman TX": fetch_kaufman_tx, "Nueces TX": fetch_nueces_tx, "Johnson TX": fetch_johnson_tx,
                   "Bastrop TX": fetch_bastrop_tx,
                   "Gregg TX": fetch_gregg_tx, "Grayson TX": fetch_grayson_tx,
                   "Brazos TX": fetch_brazos_tx, "Cameron TX": fetch_cameron_tx,
                   "Jefferson TX": fetch_jefferson_tx, "Taylor TX": fetch_taylor_tx,
                   "Ector TX": fetch_ector_tx, "Bell TX": fetch_bell_tx,
                   "Guadalupe TX": fetch_guadalupe_tx, "Smith TX": fetch_smith_tx, "Midland TX": fetch_midland_tx,
                   "Galveston TX": fetch_galveston_tx, "Brazoria TX": fetch_brazoria_tx,
                   "Bexar TX": fetch_bexar_tx, "Denton TX": fetch_denton_tx})


COLLIN = "https://link.collincad.org/public/folder/blc8m6dbs0glddi_ixn5-a/CurrentGIS/parcels_with_appraisal_data_R5.zip"
COLLIN_FIELDS = ["PROP_ID", "situs_num", "situs_stre", "situs_st_1", "situs_st_2", "situs_city", "situs_zip", "situs_disp",
                 "living_are", "yr_blt", "state_cd", "prop_type_", "cert_val_y", "cert_marke", "curr_val_y", "curr_marke"]


def collin_rows(records, centers) -> list[dict]:
    from collections import Counter
    rows, states = [], Counter()
    for r in records:
        st = str(r.get("state_cd") or "").strip().upper()
        states[st] += 1
        if not st.startswith("A") or st == "A2":
            continue
        pid = str(r.get("PROP_ID") or "").strip().split(".")[0]
        street = " ".join(str(r.get(k) or "").strip() for k in ("situs_stre", "situs_st_1", "situs_st_2") if str(r.get(k) or "").strip())
        value, vy = (r.get("cert_marke"), r.get("cert_val_y")) if dollars(r.get("cert_marke")) else (r.get("curr_marke"), r.get("curr_val_y"))
        kind = "condo" if "CONDO" in str(r.get("situs_disp") or "").upper() or st == "A4" else "single family"
        row = tx_row("Collin", pid, tx_address(str(r.get("situs_num") or "").split(".")[0], street), r.get("situs_city"),
                     r.get("situs_zip"), kind, value, r.get("living_are"), r.get("yr_blt"), centers.get(pid), dollars(vy) or None)
        if row:
            rows.append(row)
    print(f"  Collin state codes: {states.most_common(15)}")
    return split_big_cities(rows)


def fetch_collin_tx(out: Path) -> int:
    import io
    import shapefile
    z = open_zip(COLLIN)
    dbf = next(n for n in z.namelist() if n.lower().endswith(".dbf"))
    centers = shp_centers(z, dbf, "PROP_ID")
    centers = {k.split(".")[0]: v for k, v in centers.items()}
    with z.open(dbf) as f:
        reader = shapefile.Reader(dbf=io.BytesIO(f.read()), encoding="latin-1")
        have = {x[0] for x in reader.fields[1:]}
        records = [rec.as_dict() for rec in reader.iterRecords(fields=[c for c in COLLIN_FIELDS if c in have])]
    print(f"  Collin: {len(records)} parcels, {len(centers)} map points, sample {records[1000:1001]}")
    return write_rows(out, collin_rows(records, centers))


STANDALONE["Collin TX"] = fetch_collin_tx


WCAD = "https://data.wcad.org/resource/"


def geo_center(geom) -> tuple[float, float] | None:
    """Middle of a GeoJSON outline's points (rough, like center())."""
    pts = []
    def walk(c):
        if c and isinstance(c[0], (int, float)):
            pts.append(c)
        else:
            for x in c or []:
                walk(x)
    walk((geom or {}).get("coordinates"))
    if not pts:
        return None
    return round(sum(p[0] for p in pts) / len(pts), 6), round(sum(p[1] for p in pts) / len(pts), 6)


def fetch_williamson_tx(out: Path) -> int:
    """Williamson's district publishes its property export on its open-data site: values and situs (ij43-xknu),
    building segments with area and year built (4kxj-e8c3), and the parcel map (an3x-cnmw)."""
    from collections import Counter
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    key = lambda v: re.sub(r"\D", "", str(v or "")).lstrip("0")
    vals = {}
    for r in socrata_rows("ij43-xknu", "propertyid,marketvalue,situsstreetnumber,situsstreetname,situsstreetsuffix,"
                          "situscity,situszip", "marketvalue > 0", base=WCAD):
        vals[key(r.get("propertyid"))] = r
    print(f"  Williamson: {len(vals)} values, sample {list(vals.values())[:1]}")
    size: Counter = Counter()
    built: dict[str, int] = {}
    codes: Counter = Counter()
    for r in socrata_rows("4kxj-e8c3", "propertyid,type,description,area,actyrbuilt", "area > 0", base=WCAD):
        p, t, d = key(r.get("propertyid")), str(r.get("type") or ""), str(r.get("description") or "")
        codes[(t, d)] += 1
        if PACS_LIVING.search(t) or PACS_LIVING.search(d):
            size[p] += dollars(r.get("area"))
            y = dollars(r.get("actyrbuilt"))
            if 1800 < y <= year and (p not in built or y < built[p]):
                built[p] = y
    print(f"  Williamson segment codes {codes.most_common(25)}; {len(size)} homes with living area")
    rows, seen, uses = [], 0, Counter()
    for r in socrata_rows("an3x-cnmw", "propertyid,usecd,geometry", "usecd = 'RES'", page=5000, base=WCAD):
        seen += 1
        p = key(r.get("propertyid"))
        v = vals.get(p)
        if not v or size.get(p, 0) <= 0:
            continue
        street = " ".join(str(v.get(k) or "").strip() for k in ("situsstreetname", "situsstreetsuffix") if v.get(k))
        row = tx_row("Williamson", r["propertyid"], tx_address(v.get("situsstreetnumber"), street), v.get("situscity"),
                     v.get("situszip"), "single family", v.get("marketvalue"), size[p], built.get(p, 0),
                     geo_center(r.get("geometry")), year)
        if row:
            rows.append(row)
    print(f"  Williamson: {seen} residential parcels, {len(rows)} homes")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Williamson TX"] = fetch_williamson_tx


FBCAD_GIS = "https://www.fbcad.org/wp-content/uploads/{y}/07/FBCAD{y}CertifiedGISData-ParcelsShapefiles.zip"
HIDE_FIELD = re.compile(r"own|name|mail|addr_?line|legal|dba|care", re.I)


def gdb_records(z, layer_hint: str = ""):
    """(field names, rows, centres) of the polygon layer of a zipped file geodatabase. Owner-like columns are never
    read; centres are in lon/lat."""
    import tempfile
    import pyogrio
    import shapely
    from pyproj import Transformer
    d = tempfile.mkdtemp()
    z.extractall(d)
    gdbs = [p for p in Path(d).rglob("*.gdb") if p.is_dir()]
    for gdb in gdbs:
        for name, geom in pyogrio.list_layers(gdb):
            if not geom or "polygon" not in str(geom).lower() or layer_hint.lower() not in (str(gdb) + str(name)).lower():
                continue
            info = pyogrio.read_info(gdb, layer=name)
            fields = [f for f in info["fields"] if not HIDE_FIELD.search(f)]
            print(f"  {gdb.name}/{name}: {info.get('features')} rows, fields {fields}")
            _, _, geoms, cols = pyogrio.raw.read(gdb, layer=name, columns=fields)
            cent = shapely.centroid(shapely.from_wkb(geoms))
            to = Transformer.from_crs(info["crs"], 4326, always_xy=True)
            lon, lat = to.transform(shapely.get_x(cent), shapely.get_y(cent))
            rows = [dict(zip(fields, vals)) for vals in zip(*cols)]
            return fields, rows, [(round(float(x), 6), round(float(y), 6)) for x, y in zip(lon, lat)]
    raise ValueError(f"no polygon layer like {layer_hint!r} in {gdbs}")


def pick(fields, *patterns) -> str | None:
    """The first field whose name matches one of the patterns, tried in order."""
    for p in patterns:
        for f in fields:
            if re.search(p, f, re.I):
                return f
    return None


def fetch_fortbend_tx(out: Path) -> int:
    year = date.today().year if date.today().month >= 8 else date.today().year - 1
    fields, recs, pts = gdb_records(open_zip(FBCAD_GIS.format(y=year)), "CamaSummary")
    f = {"id": pick(fields, r"^Property_Number$", r"^prop(erty)?_?id$", r"CAD_Reference"),
         "num": pick(fields, r"^Situs_Street_Number$"), "street": None,
         "addr": pick(fields, r"^situs$", r"situs_?addr"), "city": None, "zip": None,
         "value": pick(fields, r"^Total_Value$", r"^(curr)?market", r"market", r"appr.*val"),
         "area": pick(fields, r"living", r"sq.*f(oo)?t", r"square", r"bldg.*area"),
         "year": pick(fields, r"^Year_Built$", r"act.*yr", r"yr.*bu?i?lt", r"year.*built"),
         "state": pick(fields, r"Building_SPTB", r"state.*c(o)?d"), "apt": pick(fields, r"Situs_APT")}
    print("  Fort Bend columns used:", f, "sample", {k: recs[100].get(v) for k, v in f.items() if v} if len(recs) > 100 else "")
    rows = []
    for r, pt in zip(recs, pts):
        st = str(r.get(f["state"]) or "").upper() if f["state"] else "A1"
        if not st.startswith("A") or st.startswith("A2"):
            continue
        # Situs reads "3111 Point Clear DR, Missouri City, TX  77459"
        m = re.match(r"\s*(\d+)\s+([^,]+?)\s*,\s*([^,]+?)\s*,\s*TX\s+(\d{5})", str(r.get(f["addr"]) or ""), re.I)
        if not m:
            continue
        addr = tx_address(m.group(1), m.group(2), r.get(f["apt"]) if f["apt"] else "")
        row = tx_row("Fort Bend", r.get(f["id"]), addr, m.group(3), m.group(4), "condo" if st.startswith("A4") else
                     "single family", r.get(f["value"]), r.get(f["area"]), r.get(f["year"]) if f["year"] else 0, pt, year)
        if row:
            rows.append(row)
    return write_rows(out, split_big_cities(rows))


STANDALONE["Fort Bend TX"] = fetch_fortbend_tx


# Hays County, Texas: the appraisal district's property data export (hayscad.com, 2026 values as of Nov 18, 2026), a zip
# of zips with one text file each: PROPERTY (market value, land value, living square footage, situs address), IMPROVEMENT
# (state code A1 = single-family home), SEGMENT (main-area year built) and LAND (acres). The OWNER and SALES files are
# never read (Texas sale prices are not public anyway). Map points are the centres of the district's 2024 lot shapefile,
# keyed by property id, so homes built on lots drawn after early 2024 have no point and are left out.
HAYS_TX = "https://hayscad.com/wp-content/uploads/2026/11/2026-PROPERTY-DATA-EXPORT-FILES-AS-OF-11-18-2026.zip"
HAYS_LOTS = "https://hayscad.com/wp-content/uploads/2024/04/shapefile-data.zip"


def hays_rows(z, part: str, want: list[str]):
    """Rows (wanted columns only) of the one text file inside the export's nested zip whose name holds `part`."""
    import csv
    import io
    import zipfile
    inner = zipfile.ZipFile(io.BytesIO(z.read(next(n for n in z.namelist() if f"-FILE-{part}-" in n.upper()))))
    name = next(n for n in inner.namelist() if n.lower().endswith(".txt"))
    with inner.open(name) as f:
        text = io.TextIOWrapper(f, encoding="utf-8", errors="replace", newline="")
        head = text.readline()
        sep = "\t" if "\t" in head else "|" if "|" in head else ","
        cols = next(csv.reader([head], delimiter=sep))
        idx = [cols.index(w) for w in want]
        for vals in csv.reader(text, delimiter=sep):
            if len(vals) >= len(cols):
                yield dict(zip(want, (vals[i] for i in idx)))


def lot_centres(url: str, key: str) -> dict:
    """{key value: (lon, lat)} from the polygon shapefile inside a zip (a nested Lots.zip is opened too)."""
    import io
    import zipfile
    import shapefile
    from pyproj import CRS, Transformer
    z = open_zip(url)
    names = z.namelist()
    if not any(n.endswith(".shp") for n in names):
        z = zipfile.ZipFile(io.BytesIO(z.read(next(n for n in names if n.lower().endswith("lots.zip")))))
        names = z.namelist()
    stem = next(n for n in names if n.lower().endswith("lots.shp"))[:-4]
    shp = shapefile.Reader(shp=io.BytesIO(z.read(stem + ".shp")), dbf=io.BytesIO(z.read(stem + ".dbf")))
    to = Transformer.from_crs(CRS.from_wkt(z.read(stem + ".prj").decode()), 4326, always_xy=True)
    k = next(i for i, f in enumerate(shp.fields[1:]) if f[0].upper() == key)
    out = {}
    for sr in shp.iterShapeRecords():
        pid = str(sr.record[k]).strip()
        if not sr.shape.points or pid in ("", "0"):
            continue
        b = sr.shape.bbox
        lon, lat = to.transform((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        out[pid] = (round(lon, 6), round(lat, 6))
    return out


def fetch_hays_tx(out: Path) -> int:
    from collections import Counter, defaultdict
    pts = lot_centres(HAYS_LOTS, "PROP_ID")
    print(f"  Hays lots with a point: {len(pts)}")
    z = open_zip(HAYS_TX)
    codes, imps = defaultdict(set), Counter()
    for r in hays_rows(z, "IMPROVEMENT", ["PropertyID", "Type", "StateCode"]):
        if r["StateCode"].upper().startswith("A"):
            codes[r["PropertyID"]].add(r["StateCode"].upper())
            imps[r["PropertyID"]] += 1
    print("  Hays improvement codes:", Counter(c for s in codes.values() for c in s).most_common(10))
    year = {}
    for r in hays_rows(z, "SEGMENT", ["PropertyID", "Type", "ActYrBuilt"]):
        y = int(dollars(r["ActYrBuilt"]))
        if r["Type"].upper().startswith("MA") and 1700 < y <= 2027 and (r["PropertyID"] not in year or y < year[r["PropertyID"]]):
            year[r["PropertyID"]] = y
    acres = defaultdict(float)
    for r in hays_rows(z, "LAND", ["PropertyID", "Acres", "SquareFeet"]):
        acres[r["PropertyID"]] += float(r["Acres"] or 0) or float(r["SquareFeet"] or 0) / 43560
    rows, seen = [], set()
    for r in hays_rows(z, "PROPERTY", ["PropertyID", "CurrMarketValue", "CurrLandValue", "SquareFootage",
                                       "SitusPreDirectional", "SitusStreetNumber", "SitusStreetName", "SitusStreetSuffix",
                                       "SitusCity", "SitusZip"]):
        pid = r["PropertyID"].strip()
        kind = codes.get(pid)
        if pid in seen or not kind or imps[pid] != 1 or kind - {"A", "A1", "A4"} or pid not in pts:
            continue
        street = " ".join(" ".join([r["SitusPreDirectional"], r["SitusStreetName"], r["SitusStreetSuffix"]]).split())
        row = tx_row("Hays", pid, tx_address(r["SitusStreetNumber"], street), r["SitusCity"], r["SitusZip"],
                     "condo" if "A4" in kind else "single family", r["CurrMarketValue"], r["SquareFootage"],
                     year.get(pid, 0), pts[pid], 2026)
        if not row or row["FIN_SQ_FT"] < 300 or not row["CTU_NAME"]:
            continue
        seen.add(pid)
        land = dollars(r["CurrLandValue"])
        row["EMV_LAND"] = land if 0 < land < row["EMV_TOTAL"] else 0
        row["ACRES"] = round(acres.get(pid, 0), 4) if "A1" in kind else 0
        rows.append(row)
    print(f"  Hays TX: {len(rows)} homes")
    return write_rows(out, split_big_cities(rows))


STANDALONE["Hays TX"] = fetch_hays_tx


# Built but not published yet: left out of the weekly run until they are ready.
PAUSED: set[str] = set(SHARED_DOWNLOADS)  # their full-export downloads fail (server error) or lack addresses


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
    # Illinois, Texas and Florida are refreshed by their own workflow (new-states-data), not the weekly run.
    names = sorted({c for c in (set(counties(args.service, fields["CO_NAME"])) | set(STANDALONE)) - PAUSED
                    if not c.endswith((" IL", " TX", " FL"))}) if args.counties == "all" else \
        [c.strip() for c in args.counties.split(",") if c.strip()]
    print(f"{len(names)} counties:", ", ".join(names))
    for c in names:
        dest = args.out / f"{file_stem(c)}.jsonl"
        try:
            n = STANDALONE[c](dest) if c in STANDALONE else fetch_county(args.service, fields, c, dest)
        except Exception as e:  # one county's server being down should not stop the others
            print(f"{c}: FAILED {e!r}")
            dest.unlink(missing_ok=True)
            continue
        print(f"{c}: {n} parcels")
        if c in EXTRAS:
            (args.out / "extra").mkdir(exist_ok=True)
            with (args.out / "extra" / f"{file_stem(c)}.jsonl").open("w") as fh:
                for src in EXTRAS[c]:
                    print(f"  {src['city']} home sizes: {fetch_extra(src, fh)} rows")
        if c == "Becker":
            (args.out / "extra").mkdir(exist_ok=True)
            with (args.out / "extra" / "becker.jsonl").open("w") as fh:
                print(f"  Becker County parcel database: {fetch_becker(fh)} houses")
        if c in RECEIVED_MN:
            (args.out / "extra").mkdir(exist_ok=True)
            with (args.out / "extra" / f"{file_stem(c)}.jsonl").open("w") as fh:
                print(f"  {c} County's own records: {received_mn(c, fh)} houses")
        if c in COUNTY_LAYERS:
            (args.out / "extra").mkdir(exist_ok=True)
            with (args.out / "extra" / f"{file_stem(c)}.jsonl").open("w") as fh:
                print(f"  {c} County's own parcel layer: {fetch_layer(fh, *COUNTY_LAYERS[c])} houses")
        if c == "Stearns":
            (args.out / "extra").mkdir(exist_ok=True)
            with (args.out / "extra" / "stearns.jsonl").open("w") as fh:
                print(f"  Stearns County building tables: {fetch_stearns(fh)} houses")


if __name__ == "__main__":
    main()
