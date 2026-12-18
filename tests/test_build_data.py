import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_data  # noqa: E402
import fetch_parcels  # noqa: E402
import os



def row(pin, num, street, city, emv, sqft, year, use="Res 1 unit", sale=None, price=None, pre=None):
    return {"COUNTY_PIN": pin, "ANUMBER": num, "ST_PRE_DIR": pre, "ST_NAME": street, "ST_POS_TYP": "Ln",
            "CTU_NAME": city, "CO_NAME": "Clay", "EMV_TOTAL": emv, "TOTAL_TAX": emv * 0.012,
            "FIN_SQ_FT": sqft, "YEAR_BUILT": year, "USECLASS1": use, "DWELL_TYPE": "Single Family",
            "SALE_DATE": sale, "SALE_VALUE": price, "HOMESTEAD": "Y"}


def write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows))


def test_cleans_rows(tmp_path):
    write(tmp_path / "clay.jsonl", [
        row("1", 101, "Oak", "MOORHEAD", 350000, 1800, 1995, sale="20250815", price=360000),
        row("2", 103, "Oak", "MOORHEAD", 400000, 1850, 1996, pre="N"),
        row("3", 5, "Main", "MOORHEAD", 900000, 9000, 1980, use="Apartment"),  # not a house
        row("4", 0, "Birch", "MOORHEAD", 300000, 1500, 1990),                  # no house number
    ])
    homes = build_data.read_jsonl(tmp_path / "clay.jsonl")
    assert [h["addr"] for h in homes] == ["101 OAK LN", "103 N OAK LN"]
    assert homes[0]["city"] == "Moorhead" and homes[0]["sale"] == "2025-08-15"


def test_arcgis_epoch_dates():
    assert build_data.sale_iso(1355443200000) == "2012-12-14"


def test_publishes_good_counties_and_skips_thin_ones(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    write(raw / "clay.jsonl", [row(str(i), i + 1, "Oak", "MOORHEAD", 300000 + i, 1500 + i, 1990) for i in range(600)])
    write(raw / "becker.jsonl", [row(str(i), i + 1, "Elm", "DETROIT LAKES", 250000, 0, 0) for i in range(600)])
    monkeypatch.chdir(tmp_path)
    index = build_data.build(raw, tmp_path / "out")
    assert [c["name"] for c in index["counties"]] == ["Clay"]
    assert json.loads((tmp_path / "data_report.json").read_text())["becker"]["rows"] == 600
    assert index["skipped"][0]["name"] == "Becker"
    rows = json.loads((tmp_path / "out" / "clay" / "moorhead.json").read_text())
    assert len(rows) == 600 and len(rows[0]) == build_data.ROW.index("cond")  # no condition data: those columns left off


def test_partial_run_keeps_other_counties(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    raw = tmp_path / "raw"
    raw.mkdir()
    write(raw / "clay.jsonl", [row(str(i), i + 1, "Oak", "MOORHEAD", 300000, 1500, 1990) for i in range(600)])
    out = tmp_path / "out"
    out.mkdir()
    (out / "index.json").write_text(json.dumps({"counties": [{"name": "Anoka", "slug": "anoka", "cities": []}],
                                                "skipped": []}))
    index = build_data.build(raw, out)
    assert [c["name"] for c in index["counties"]] == ["Anoka", "Clay"]


def test_class_codes_and_post_city(tmp_path):
    r = row("9", 409, "Quixote", None, 500000, 2754, 1975, use="100")
    r["POSTCOMM"] = "Lakeland"
    write(tmp_path / "w.jsonl", [r, row("8", 1, "Mill", "X", 90000, 0, 0, use="300")])
    homes = build_data.read_jsonl(tmp_path / "w.jsonl")
    assert len(homes) == 1 and homes[0]["city"] == "Lakeland"


def test_parcel_center_and_location(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert fetch_parcels.center({"rings": [[[-93.2, 44.8], [-93.1, 44.8], [-93.1, 44.9], [-93.2, 44.9]]]}) == (-93.15, 44.85)
    assert fetch_parcels.center({"x": -93.123456789, "y": 44.5}) == (-93.12346, 44.5)
    assert fetch_parcels.center(None) is None
    r = row("1", 101, "Oak", "MOORHEAD", 350000, 1800, 1995)
    r["LAT"], r["LON"] = 46.87391, -96.76951
    write(tmp_path / "clay.jsonl", [r])
    h = build_data.read_jsonl(tmp_path / "clay.jsonl")[0]
    assert (h["lat"], h["lon"]) == (46.8739, -96.7695)


def test_zip_stands_in_when_county_has_no_city_names(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    rows = []
    for i in range(600):
        r = row(str(i), i + 1, "Oak", None, 200000 + i, 1400, 1960)
        r["ZIP"] = "55811-1234" if i < 300 else (55999 if i < 590 else None)
        rows.append(r)
    write(raw / "st.-louis.jsonl", rows)
    monkeypatch.chdir(tmp_path)
    index = build_data.build(raw, tmp_path / "out")
    cities = {c["name"]: c["homes"] for c in index["counties"][0]["cities"]}
    assert cities == {"Duluth / Hermantown (55811)": 300, "ZIP 55999": 290}
    assert (tmp_path / "out" / "st.-louis" / "duluth-hermantown-55811.json").exists()


def test_zip_area_ignores_junk():
    assert build_data.zip_area("") == "" and build_data.zip_area("00000") == "" and build_data.zip_area(None) == ""
def test_address_finder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    raw = tmp_path / "raw"
    raw.mkdir()
    write(raw / "clay.jsonl", [row(str(i), 1000 + i, "Oak", "MOORHEAD", 300000 + i, 1800, 1995) for i in range(600)])
    out = tmp_path / "data"
    index = build_data.build(raw, out)
    assert index["find_buckets"] == 1000
    bucket = json.loads((out / "find" / "5.json").read_text())   # 1005 % 1000
    assert bucket["k"] == ["clay/moorhead.json|Moorhead|Clay"]
    assert bucket["r"] == [["1005 OAK LN", 0]]
    assert len(list((out / "find").glob("*.json"))) == 600


def test_city_table_fills_missing_sizes(tmp_path, monkeypatch):
    """Hennepin sends no home sizes to the state; Minneapolis publishes its own."""
    raw = tmp_path / "raw"
    (raw / "extra").mkdir(parents=True)
    rows, extra = [], []
    for i in range(700):
        r = row(str(i), 100 + i, "Lincoln", "Minneapolis", 300000, 0, 1950)
        r.update(ST_POS_TYP="Street", ST_POS_DIR="Northeast")
        rows.append(r)
        # the city leaves the quadrant off; the year built confirms the match
        extra.append({"CITY": "Minneapolis", "ADDR": f"{100 + i} LINCOLN ST ", "FIN_SQ_FT": 1200,
                      "YEAR_BUILT": 1950 if i else 1999, "EMV_TOTAL": 310000})
    rows[1]["SUB_ID1"] = "204"                                             # a unit: never matched
    rows += [row(f"e{i}", i + 1, "Elm", "Edina", 500000, 0, 1960) for i in range(600)]  # no city table
    write(raw / "hennepin.jsonl", rows)
    write(raw / "extra" / "hennepin.jsonl", extra)
    monkeypatch.chdir(tmp_path)
    index = build_data.build(raw, tmp_path / "out")
    county = index["counties"][0]
    assert county["partial"] is True
    assert [(c["name"], c["homes"]) for c in county["cities"]] == [("Minneapolis", 698)]
    home = json.loads((tmp_path / "out" / "hennepin" / "minneapolis.json").read_text())[0]
    assert home[1] == "102 LINCOLN STREET NORTHEAST" and home[2] == 1200 and home[4] == 310000


def test_addr_key_matches_spelling_variants():
    assert build_data.addr_key("3194 11th Avenue South") == build_data.addr_key("3194 11 AVE S ")
    assert build_data.addr_key("Main St") == ""


def test_county_database_fills_by_parcel_number(tmp_path, monkeypatch):
    """Becker posts its own parcel database; rows are joined on the parcel number."""
    raw = tmp_path / "raw"
    (raw / "extra").mkdir(parents=True)
    rows, extra = [], []
    for i in range(600):
        r = row(f"03.{i:04d}.000", 100 + i, "125", None, 200000, 0, 0)
        r.update(ST_POS_TYP=None, CO_NAME="Becker", TOTAL_TAX=None, DWELL_TYPE=None)
        rows.append(r)
        extra.append({"PIN": f"03{i:04d}000", "FIN_SQ_FT": 1500, "YEAR_BUILT": "1980", "DWELL_TYPE": "1 Story Frame",
                      "SALE_DATE": "2024-06-01", "SALE_VALUE": 250000, "EMV_TOTAL": 260000, "TOTAL_TAX": 1900,
                      "CTU_NAME": "Detroit Lakes" if i else "Detoit Lakes", "ADDR": f"{100 + i} 125TH AVE"})
    write(raw / "becker.jsonl", rows)
    write(raw / "extra" / "becker.jsonl", extra)
    monkeypatch.chdir(tmp_path)
    index = build_data.build(raw, tmp_path / "out")
    assert [(c["name"], c["homes"]) for c in index["counties"][0]["cities"]] == [("Detroit Lakes", 600)]
    home = json.loads((tmp_path / "out" / "becker" / "detroit-lakes.json").read_text())[0]
    assert home[1:9] == ["100 125TH AVE", 1500, 1980, 260000, 1900, "1 story frame", "2024-06-01", 250000]


def test_stearns_size_is_first_floor_times_stories():
    """Stearns publishes first-floor area and stories; one house per parcel, newest value, good sales only."""
    b = lambda pin, first, sty, kind="SINGLE FAMILY": {"PRDISP": pin, "BLDGTYPE": kind, "FIRSTFLOOR": first, "BL_STY": sty, "YEARBUILT": 1990}
    rows = fetch_parcels.stearns_rows(
        [b("01.1", 1000, 1.5), b("01.2", 900, 1.0), b("01.2", 400, 1.0), b("01.3", 800, 1.0, "MOBILE HOME"), b("01.4", None, 2.0)],
        [{"PIN": "01.1", "StreetAddress": "12 OAK ST ", "City": "ALBANY"}],
        [{"Pin": "01.1", "TaxYear": 2026, "TotalEmv": "$190,000.00"}, {"Pin": "01.1", "TaxYear": 2027, "TotalEmv": "$200,500.00"}],
        [{"PARCEL": "01.1", "SALEDATE": "11/18/2024 12:00:00 AM", "SALEPRICE": "$180,000.00"},
         {"PARCEL": "01.1", "SALEDATE": "5/20/2062 12:00:00 AM", "SALEPRICE": "$1.00"}])
    assert rows == [{"PIN": "01.1", "FIN_SQ_FT": 1500, "YEAR_BUILT": 1990, "DWELL_TYPE": "1.5 story", "SALE_DATE": "2024-11-18",
                     "SALE_VALUE": 180000, "CTU_NAME": "Albany", "ADDR": "12 OAK ST", "EMV_TOTAL": 200500}]


def test_county_published_without_a_big_city_that_has_no_sizes(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    rows = [row(f"A{i}", 100 + i, "Oak", "Sartell", 200000, 1500, 1990) for i in range(600)]
    rows += [row(f"B{i}", 100 + i, "Elm", "Saint Cloud", 200000, None, 0) for i in range(1200)]
    write(raw / "stearns.jsonl", rows)
    monkeypatch.chdir(tmp_path)
    county = build_data.build(raw, tmp_path / "out")["counties"][0]
    assert county["except"] == ["Saint Cloud"] and "partial" not in county and county["size_note"]
    assert [c["name"] for c in county["cities"]] == ["Sartell"]


def test_isanti_and_steele_rows():
    assert fetch_parcels.isanti_rows([
        {"PIN": "010010100", "FIN_SQ_FT": 1092, "YEAR_BUILT": 1976, "SALE_DATE": "10/27/2014", "SALE_VALUE": 165206,
         "City": "ISANTI", "PropertyAddress": "26999  TUCKER TRL NE"},
        {"PIN": "2", "FIN_SQ_FT": 0}]) == [
        {"PIN": "010010100", "FIN_SQ_FT": 1092, "YEAR_BUILT": 1976, "SALE_DATE": "2014-10-27", "SALE_VALUE": 165206,
         "CTU_NAME": "Isanti", "ADDR": "26999 TUCKER TRL NE"}]
    day = 86400000
    sale = lambda pin, when, price, size, reject=None: {"PIN": pin, "SALE_DATE": when * day, "ADJUSTED_SALE_AMOUNT": price,
                                                        "COUNTY_REJECT_CODE": reject, "YEARBUILT": 1988,
                                                        "TOTAL_LIVING_AREA": size, "PROPERTY_ADDRESS": "   12 OAK ST"}
    rows = fetch_parcels.steele_rows([sale("1", 19000, 250000, 2125), sale("1", 20000, 15000, 2125, "R"), sale("2", 19000, 0, 0)])
    assert rows == [{"PIN": "1", "FIN_SQ_FT": 2125, "YEAR_BUILT": 1988, "SALE_DATE": "2022-01-08", "SALE_VALUE": 250000,
                     "ADDR": "12 OAK ST"}]


def test_goodhue_rows_build_into_homes(tmp_path, monkeypatch):
    """A county outside the state file: parcels and appraisal rows become state-format rows."""
    parcels = [{"PIN": f"55{i:07d}", "C0HSENO1": str(100 + i), "C0STRNM": "MAIN", "C0STRTP": "ST", "C0STRDIR": None,
                "C0CITY": "RED WING", "C0ZIP": 55066, "C0SALEDT": "30-AUG-2006", "C0SALPRC": 327500,
                "_pt": (-92.5, 44.5)} for i in range(600)]
    appraisal = [{"APPRCL": int(f"55{i:07d}"), "LIVE_SQ_FT": 1556, "YR_BUILT": 1997, "ESTTOTVAL": 457000,
                  "TPCLS1_DSC": "1A/1B/4BB RESIDENTIAL SINGLE UNIT", "STORIES": 1.5} for i in range(600)]
    appraisal.append(dict(appraisal[0]))  # two houses on the first parcel: left out
    rows = fetch_parcels.goodhue_rows(parcels, appraisal)
    assert len(rows) == 599 and rows[0]["COUNTY_PIN"] == "550000001"
    raw = tmp_path / "raw"
    raw.mkdir()
    write(raw / "goodhue.jsonl", rows)
    monkeypatch.chdir(tmp_path)
    build_data.build(raw, tmp_path / "out")
    home = json.loads((tmp_path / "out" / "goodhue" / "red-wing.json").read_text())[0]
    assert home[:9] == ["550000001", "101 MAIN ST", 1556, 1997, 457000, 5256, "1.5 story", "2006-08-30", 327500]  # 1.15%
    assert home[9:11] == [44.5, -92.5]


def test_ohio_place_names():
    assert fetch_parcels.ohio_place("CITY OF DUBLIN", "43017") == "Dublin"
    assert fetch_parcels.ohio_place("WASHINGTON TWP", "43016") == "Washington Township"
    assert fetch_parcels.ohio_place("VILLAGE OF OBETZ", "43207") == "Obetz"
    assert fetch_parcels.ohio_place("CITY OF COLUMBUS", "43202-1010") == "Columbus (43202)"
    assert fetch_parcels.ohio_place("COLUMBUS-HILLIARD CSD", "43026") == "Columbus (43026)"
    assert fetch_parcels.ohio_place("COLS-PRAIRIE TWP", "43228") == "Columbus (43228)"
    assert fetch_parcels.ohio_place("DUBLIN-WASH TWP", "43017") == "Dublin"
    assert fetch_parcels.ohio_place("GROVE CITY-PLEASANT TWP", "43123") == "Grove City"


def test_franklin_oh_rows_build_into_homes(tmp_path, monkeypatch):
    from datetime import date
    base = {"CVTTXDSCRP": "CITY OF COLUMBUS", "ZIPCD": "43202", "HOMSTD": "N", "X_COORD": 1823726.0,
            "Y_COORD": 738685.0, "OWNERNME1": "SOMEONE"}
    recs = [dict(base, PARCELID=f"010-{i:06d}", CLASSCD="510", SITEADDRES=f"{i + 2} W PACEMONT RD",
                 RESFLRAREA=1000 + i, RESYRBLT=1925, TOTVALUEBA=300000 + i * 10,
                 SALEDATE=date(2025, 5, 1) if i == 0 else date(2021, 10, 25), SALEPRICE=310000 if i == 0 else 0)
            for i in range(600)]
    recs.append(dict(base, PARCELID="010-000001", CLASSCD="520", SITEADDRES="872 - 874 SUMMIT ST",
                     RESFLRAREA=2218, RESYRBLT=1900, TOTVALUEBA=422400, SALEDATE=None, SALEPRICE=0))
    rows = fetch_parcels.franklin_oh_rows(recs, lambda x, y: (-83.0, 40.0))
    assert len(rows) == 600 and "OWNERNME1" not in rows[0] and not any("SOMEONE" in json.dumps(r) for r in rows)
    assert rows[0]["SALE_DATE"] == "2025-05-01" and rows[1]["SALE_DATE"] is None
    raw = tmp_path / "raw"
    raw.mkdir()
    write(raw / "franklin-oh.jsonl", rows)
    monkeypatch.chdir(tmp_path)
    index = build_data.build(raw, tmp_path / "out")
    c = index["counties"][0]
    assert (c["name"], c["slug"], c["state"]) == ("Franklin", "franklin-oh", "OH")
    assert c["cities"][0]["name"] == "Columbus (43202)"
    first = json.loads((tmp_path / "out" / "franklin-oh" / "columbus-43202.json").read_text())[0]
    assert first[1] == "10 W PACEMONT RD" or first[1].endswith("W PACEMONT RD")


def test_county_name_and_state():
    assert build_data.county_name("st.-louis") == ("St. Louis", "MN")
    assert build_data.county_name("franklin-oh") == ("Franklin", "OH")


def test_hamilton_oh_rows():
    parcels = [{"parcel_number": "0010001000200", "prop_class_code": 510, "area_description": "MT WASHINGTON 00",
                "location_house_number": 2319, "location_street_direction": None, "location_street_name": "SUSSEX",
                "location_street_suffix": "AVE", "location_zip": None, "tax_district_desc": "CINTI CORP-CINTI CSD",
                "homestead_flag": "N", "transfer_date": "2005-12-01 00:00:00", "sale_amount": 116000,
                "total_market_value": 182490, "annual_taxes": 3790.54, "active_flag": "Y"},
               {"parcel_number": "5000001000100", "prop_class_code": 510, "area_description": "ANDERSON 01",
                "location_house_number": 10, "location_street_name": "ELM", "location_street_suffix": "ST",
                "tax_district_desc": "ANDERSON TWP-FOREST HILLS LSD", "total_market_value": 300000, "sale_amount": 0},
               {"parcel_number": "0010001000900", "prop_class_code": 401, "location_house_number": 1,
                "location_street_name": "MAIN", "tax_district_desc": "CINTI CORP-CINTI CSD", "total_market_value": 9e6}]
    bldg = [{"PARCELID": "0010001000200", "LIVE_FSQFT": 1643, "YEARBUILT": 1936},
            {"PARCELID": "5000001000100", "LIVE_FSQFT": 2000, "YEARBUILT": 1990},
            {"PARCELID": "5000001000100", "LIVE_FSQFT": 900, "YEARBUILT": 1990}]  # two buildings: left out
    rows = fetch_parcels.hamilton_oh_rows(parcels, bldg)
    assert len(rows) == 1
    r = rows[0]
    assert r["CTU_NAME"] == "Cincinnati (Mt Washington)" and r["FIN_SQ_FT"] == 1643 and r["SALE_DATE"] == "2005-12-01"
    assert fetch_parcels.ohio_place("NORWOOD CORP-NORWOOD CSD", None) == "Norwood"
    assert build_data.county_name("hamilton-oh") == ("Hamilton", "OH")


def test_ohio_layer_rows():
    lick = list(fetch_parcels.licking_rows([{"Parcel": "010-017838-05.003", "SiteAddress": "10838 SMOKE RD SW",
        "SitePostalCity": "ETNA", "SitePostalZip": "43062", "LUC": 511, "MarketTotalValue": 367100, "LivingAreaSqFt": 1770,
        "YearBuilt": 1987, "T1Date": 1660622400000, "T1SaleAmount": 0, "T1Valid": "N", "_pt": (-82.7, 39.9)}]))[0]
    assert lick["ANUMBER"] == "10838" and lick["CTU_NAME"] == "Etna" and lick["SALE_VALUE"] is None and lick["LAT"] == 39.9
    cuy = list(fetch_parcels.cuyahoga_rows([{"parcel_id": "00219048", "parcel_addr": "1451", "parcel_predir": "W",
        "parcel_street": "77", "parcel_suffix": "ST", "parcel_city": "CLEVELAND", "parcel_zip": 44102, "tax_luc": "5100",
        "tax_market_total": 126600, "net_tax_total": 2905.92, "total_res_liv_area": 1400, "max_age": 106,
        "res_bldg_count": 1, "cur_tax_year": 2026, "last_transfer_date": 555739200000, "last_sales_amount": 7500}]))[0]
    assert cuy["ST_NAME"] == "W 77 ST" and cuy["YEAR_BUILT"] == 1920 and cuy["SALE_DATE"] == "1987-08-12"
    assert fetch_parcels.oh_kind("5500") == "condo" and fetch_parcels.oh_kind(401) is None
    dela = list(fetch_parcels.delaware_rows(
        [{"PARCEL_NO": "31723009051000", "FullAddress": "5210 TRALEE LN WESTERVILLE, OH 43082", "ClassCode": "510",
          "CurrentValue": 560200, "ProposedValue": 610600, "FinishedLivingArea": 3422}],
        [{"ADDR1": "5210 TRALEE LN", "ADDR2": "WESTERVILLE, OH 43082", "MARKET_TOT": 560200, "ANNUALTAX": 11000.5,
          "YRBUILT": 2005, "SALE_DATE": 1280880000000, "SALE_AMNT": 329420, "SQFT": 3422}]))[0]
    assert dela["EMV_TOTAL"] == 610600 and dela["YEAR_BUILT"] == 2005 and dela["CTU_NAME"] == "Westerville"
    assert dela["ST_NAME"] == "TRALEE LN" and dela["SALE_VALUE"] == 329420
    fair = list(fetch_parcels.fairfield_rows([
        {"PARID": "1", "PADDR1": "6450 WINCHESTER RD NW", "MADDR1": "6450 WINCHESTER RD NW", "MZIP1": "43112", "MAPNUM": "1200",
         "LUC": "511", "APPRVAL": 364690, "SFLA": 2012, "YRBLT": 1979},
        {"PARID": "2", "PADDR1": "6460 WINCHESTER RD NW", "MADDR1": "PO BOX 9", "MZIP1": "90210", "MAPNUM": "1200",
         "LUC": "510", "APPRVAL": 300000, "SFLA": 1800, "YRBLT": 1980}]))
    assert [r["ZIP"] for r in fair] == ["43112", "43112"]
    gr = list(fetch_parcels.greene_rows([{"Parcel_Number": "L35-0002-0005-0-0004-00", "Property_Address": "84 S EAST ST",
        "Address_City": "BELLBROOK", "Address_ZipCode": "45305", "Land_Use_Code": "510", "Appraised_Total": 156790.0,
        "Living_Area": 1200, "Year_Built": "1956", "Total_Taxes": 3717.67, "Sale_Date": 1118275200000, "Sale_Price": 103000.0,
        "Valid_Sale": 1, "Card": 1}]))[0]
    assert gr["YEAR_BUILT"] == 1956 and gr["TOTAL_TAX"] == 3717.67


def test_summit_and_stark_rows():
    pts = {"100002": (-81.6, 41.0), "10000016": (-81.4, 40.8)}
    rows = [r for r in fetch_parcels.summit_rows(
        [{"PARCEL": "0100002", "ADRNO": "860", "ADRDIR": "N", "ADRSTR": "SUMMIT", "ADRSUF": "ST", "LUC": "510",
          "USER2": "44203", "UDATE1": "BARBERTON"},
         {"PARCEL": "0100003", "ADRNO": "862", "ADRDIR": "", "ADRSTR": "SUMMIT", "ADRSUF": "ST", "LUC": "500",
          "USER2": "44203", "UDATE1": "BARBERTON"}],
        [{"PARCEL": "0100002", "SFLA": "1040", "YRBLT": "1965"}],
        [{"PARCEL": "0100002", "TAXYR": "2026", "SEQ": "0", "APRLAND": "1", "APRBLDG": "1"},
         {"PARCEL": "0100002", "TAXYR": "2027", "SEQ": "0", "APRLAND": "20000", "APRBLDG": "100000"}],
        [{"PARCEL": "0100002", "SALEDATE": "10-MAY-2004", "PRICE": "92000"},
         {"PARCEL": "0100002", "SALEDATE": "30-DEC-2010", "PRICE": ""}], pts) if r]
    assert len(rows) == 1
    r = rows[0]
    assert (r["ANUMBER"], r["ST_NAME"], r["CTU_NAME"], r["ZIP"]) == ("860", "N SUMMIT ST", "Barberton", "44203")
    assert (r["EMV_TOTAL"], r["FIN_SQ_FT"], r["YEAR_BUILT"], r["SALE_DATE"], r["SALE_VALUE"]) == (120000, 1040, 1965, "2004-05-10", 92000)
    assert fetch_parcels.stark_address(" 2558 PROSPECT ST NE CANTON OH 44721 ") == ("2558", "PROSPECT ST NE", "CANTON", "44721")
    assert fetch_parcels.stark_address("100 MAIN ST N NORTH CANTON OH 44720")[2] == "NORTH CANTON"
    assert fetch_parcels.stark_address("9 BROADWAY EAST SPARTA OH 44626")[1:3] == ("BROADWAY", "EAST SPARTA")
    rows = [r for r in fetch_parcels.stark_rows(
        [{"PARCEL_ID": "10000016", "ROLL_TYPE": "RP_OH", "SITUS_ADDRESS": " 12 OAK AVE NW CANTON OH 44708 ",
          "USE_CODE": "510", "APPR_TOTAL_VAL": "80100"}],
        [{"PARCEL_ID": "10000016", "LIVING_AREA_SQ_FT": "1692", "ACT_YR_BUILT": "1925"}],
        [{"PARCEL_ID": "10000016", "TRANSFER_DATE": "15-DEC-19", "STATED_VALUE": "70000"}], pts) if r]
    assert rows[0]["SALE_DATE"] == "2019-12-15" and rows[0]["CTU_NAME"] == "Canton" and rows[0]["LAT"] == 40.8
    block = open(fetch_parcels.__file__).read().split("def summit_rows")[1].split("def write_rows")[0]
    assert "OWNER" not in block and "OLDOWN" not in block and "OWN1" not in block


def test_shared_download_rows():
    rows = list(fetch_parcels.shared_rows(
        "Ottawa",
        [{"Parcel Number": "001-00001-00003-000", "Parcel Number U": "0010000100003000", "Land Use Code": 510,
          "Appraised Total 100": 220390, "Current Tax": 3830.54, "Location Address": "7061 N WILDFLOWER DR",
          "Location City State Zip": "CURTICE OH 43412", "Date Conveyed": "5/2/2013 12:00:00 AM",
          "Consideration": 160000, "Valid Sale": "True"},
         {"Parcel Number": "x", "Parcel Number U": "0010000100004000", "Land Use Code": 100,
          "Appraised Total 100": 1, "Current Tax": 0, "Location Address": "C R 60", "Location City State Zip": "",
          "Date Conveyed": "1/1/1900 12:00:00 AM", "Consideration": 0, "Valid Sale": "False"}],
        [{"Parcel Number U": "0010000100003000", "Living Area": 2020, "Year Built": 1920}],
        {"10000100003000": (-83.3, 41.6)}))
    assert len(rows) == 1
    r = rows[0]
    assert (r["ANUMBER"], r["ST_NAME"], r["CTU_NAME"], r["ZIP"]) == ("7061", "N WILDFLOWER DR", "Curtice", "43412")
    assert (r["EMV_TOTAL"], r["FIN_SQ_FT"], r["YEAR_BUILT"], r["SALE_DATE"], r["SALE_VALUE"], r["TOTAL_TAX"]) == \
        (220390, 2020, 1920, "2013-05-02", 160000, 3830.54)


def test_ohio_tax_estimates():
    assert 0.013 < fetch_parcels.FRANKLIN_OH_RATES["010"] < 0.02  # Columbus, tax year 2025 sheet
    assert {"fairfield-oh", "licking-oh", "summit-oh"} <= set(build_data.COUNTY_TAX_RATE)
    assert fetch_parcels.clermont_place("LOVELANDCITY-MIAMITWP-LOVELANDCSD") == "Loveland"
    assert fetch_parcels.clermont_place("GOSHEN TWP / GOSHEN LSD") == "Goshen Township"
    assert fetch_parcels.clermont_place("BATAVIA VILL/CLE NESTRN LSD") == "Batavia"
    assert fetch_parcels.clermont_place("BATAVIA TWP BATAVIA LSD") == "Batavia Township"
    assert fetch_parcels.clermont_place("WAS TWP") == "Washington Township"
    assert fetch_parcels.union_city("PLAIN CITY OH") == "PLAIN CITY"
    assert fetch_parcels.union_city("MARYSVILLE 9107") == "MARYSVILLE"
    assert fetch_parcels.union_city("OH") == ""
    rows = [r for r in fetch_parcels.union_rows([{"ParcelNo": "1", "Address": "26057 STOKES RD", "city": "EAST LIBERTY",
            "ZipCode": "EAST LIBERTY OH 43319", "PARCELCLASS": "510", "appraisedTotalValue": 283430, "LivingArea": 1792,
            "yearBuilt": "1908", "netTax1H": 1425.27, "netTax2H": 1425.27, "saleDate": 1637539200000, "salePrice": 215000.0,
            "isValidSale": 1, "_pt": (-83.5, 40.3)}]) if r]
    assert rows[0]["ZIP"] == "43319" and rows[0]["TOTAL_TAX"] == 2850.54 and rows[0]["SALE_VALUE"] == 215000


def test_fixed_width_and_xml_exports():
    import io
    import zipfile
    rows = list(fetch_parcels.fixed_rows(["A1   SMIT1500"], {"PARID": (0, 5), "OWN1": (5, 4), "SFLA": (9, 4)}, ["PARID", "SFLA"]))
    assert rows == [{"PARID": "A1", "SFLA": "1500"}]
    line = "0014215903000".ljust(69) + "1003".rjust(10) + " " * 6 + "RD".ljust(8) + "E".ljust(8) + " " * 6 + "GANGES".ljust(50) + "SHILOH".ljust(130) + "44878" + " " * 16 + "511"
    home = next(fetch_parcels.fixed_rows([line], fetch_parcels.RICHLAND_COLUMNS["PARDAT"], list(fetch_parcels.RICHLAND_COLUMNS["PARDAT"])))
    assert (home["ADRNO"], home["ADRSTR"], home["ADRSUF"], home["CITYNAME"], home["ZIP1"], home["LUC"]) == ("1003", "GANGES", "RD", "SHILOH", "44878", "511")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Parcel Dwelling.xml", '<Parcel_Dwellings><Parcel_Dwelling Parcel_Number_U="1" Living_Area="1200"><Year_Built>1990</Year_Built>'
                                           '<Owner_Name>X</Owner_Name></Parcel_Dwelling></Parcel_Dwellings>')
    got = list(fetch_parcels.zip_xml(zipfile.ZipFile(buf), "Parcel Dwelling.xml", ["Parcel Number U", "Living Area", "Year Built"]))
    assert got == [{"Parcel Number U": "1", "Living Area": "1200", "Year Built": "1990"}]


def test_value_year_comes_with_each_county(tmp_path, monkeypatch):
    """Each county's values carry their assessment year, and homes valued for another year are left out of comparisons."""
    rows = [{**row(str(i), 100 + i, "Oak", "MOORHEAD", 300000 + i, 1800, 1995), "MKT_YEAR": 2026} for i in range(600)]
    rows.append({**row("old", 999, "Oak", "MOORHEAD", 250000, 1800, 1995), "MKT_YEAR": 2025})
    rows.append({**row("pay", 998, "Oak", "MOORHEAD", 250000, 1800, 1995), "TAX_YEAR": 2027})  # pay year 2027 = 2026 value
    monkeypatch.chdir(tmp_path)
    raw = tmp_path / "raw"
    raw.mkdir()
    write(raw / "clay.jsonl", rows)
    out = tmp_path / "out"
    index = build_data.build(raw, out)
    clay = index["counties"][0]
    assert clay["value_year"] == 2026 and clay["pay_year"] == 2027 and clay["other_year_dropped"] == 1
    assert "Minnesota" in clay["source"]
    homes = json.loads((out / "clay" / "moorhead.json").read_text())
    assert "999 OAK LN" not in {h[1] for h in homes} and "998 OAK LN" in {h[1] for h in homes}


def test_county_with_no_year_says_so():
    homes = [{"vy": 0}] * 10
    assert build_data.same_year("nowhere-oh", homes) == (homes, {})
    kept, facts = build_data.same_year("franklin-oh", homes)
    assert facts["value_year"] == 2026 and "no year column" in facts["year_basis"]


def test_summit_2027_label_holds_2026_reappraisal_values():
    v = {"TAXYR": "2027", "COSTDATE": "19-JUN-2026"}
    assert fetch_parcels.summit_value_year(v) == 2026
    assert fetch_parcels.summit_value_year({**v, "COSTDATE": "05-NOV-2026"}) == 2027


def test_governmax_rows():
    parcels = [{"mpropertyNumber": "061-010-00-007.001", "mlocStrDir": " ", "mlocStrNo": 6100.0, "mlocStrName": "COUNTY",
                "mlocStrSuffix": "RD", "mlocStrSuffixDir": "", "mlocCity": " ", "mlocZipCode": " ", "mClassificationId": 511.0,
                "MKT_Tot_Total": 335100.0, "SaleDate": 44011.0, "ValidSale": "Y", "SaleAmount": 250000.0, "AnnualTax": 4031.48,
                "Par_Deleted": "N"}]
    dwellings = [{"PropertyNumber": "061-010-00-007.001", "CardNumber": 1.0, "FinishedLivingArea": 1710.0, "YearBuilt": 1976.0}]
    points = {fetch_parcels.pin_key("061-010-00-007.001"): (-84.5, 41.5)}
    assert list(fetch_parcels.governmax_rows("Williams", parcels, dwellings, points)) == []  # no city, no place table
    row = list(fetch_parcels.governmax_rows("Williams", parcels, dwellings, points, {"061-010-00-007.001": "Bryan"}))[0]
    assert (row["ANUMBER"], row["ST_NAME"], row["CTU_NAME"], row["FIN_SQ_FT"], row["YEAR_BUILT"]) == ("6100", "COUNTY RD", "Bryan", 1710, 1976)
    assert (row["SALE_DATE"], row["SALE_VALUE"], row["TOTAL_TAX"]) == ("2020-06-29", 250000, 4031.48)


def test_place_finder_prefers_village_over_township():
    square = lambda a, b: [[[a, a], [b, a], [b, b], [a, b], [a, a]]]
    find = fetch_parcels.place_finder([("Bryan", square(1, 2)), ("Pulaski Township", square(0, 4))])
    assert find((1.5, 1.5)) == "Bryan" and find((3, 3)) == "Pulaski Township" and find((9, 9)) == "" and find(None) == ""


def test_clt_table_reads_header_rows_and_fixed_width():
    import fetch_parcels as fp
    lines = iter(['"PARID","JUR","OWN1","SFLA","YRBLT","TAXYR"\n', '"0100","04","SOMEONE","1,200","1960","2025"\n'])
    assert list(fp.clt_table(lines, "DWELL")) == [{"PARID": "0100", "SFLA": "1,200", "YRBLT": "1960", "TAXYR": "2025",
                                                  "CDU": "", "GRADE": "", "YRREMOD": "", "EFFYR": ""}]
    fixed = "010010000100".ljust(59) + " 1960 ".ljust(448) + "   1680  " + "x" * 50
    assert list(fp.clt_table(iter([fixed]), "DWELL")) == [{"PARID": "010010000100", "YRBLT": "1960", "SFLA": "1680"}]


def test_value_that_carries_forward_is_not_called_a_2026_value():
    """A county with no county-wide change for 2026 keeps its file's own year; the carry is a separate fact."""
    assert build_data.CARRIED_INTO["muskingum-oh"] == 2026 and "franklin-oh" not in build_data.CARRIED_INTO
    import subprocess
    js = ("const F=require('./site/compare.js');"
          "console.log(F.standsFor({value_year:2025,carried_into:2026}),F.standsFor({value_year:2025}),F.standsFor({}))")
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=Path(__file__).resolve().parents[1])
    assert out.stdout.split() == ["2026", "2025", "0"]


def test_ramsey_rows_come_from_the_county_with_their_year():
    r = next(fetch_parcels.ramsey_rows([{
        "ParcelID": "292922140105", "BuildingNumber": "807", "StreetName": "LAWSON", "StreetSuffixType": "AVE",
        "StreetSuffixDirection": "E", "SiteCityName": "SAINT PAUL", "SiteZIP5": "55106", "EMVYear": 2026, "EMVTotal": 214900.0,
        "TotalTax": None, "TotalTax1": 3378.66, "UseType1": "1A/1B/4BB RESIDENTIAL SINGLE UNIT", "DwellingType": "SINGLE FAMILY",
        "LivingAreaSquareFeet": 1200, "YearBuilt": 1910, "LastSaleDate": 1600000000000, "SalePrice": 150000,
        "Latitude": 44.97, "Longitude": -93.07}]))
    assert (r["VALUE_YEAR"], r["EMV_TOTAL"], r["TOTAL_TAX"], r["CTU_NAME"]) == (2026, 214900, 3378.66, "Saint Paul")
    assert (r["SALE_DATE"], r["SALE_VALUE"]) == ("2020-09-13", 150000)
    assert fetch_parcels.STANDALONE["Ramsey"] is fetch_parcels.fetch_ramsey
    assert not any("Owner" in f or "Name1" in f for f in fetch_parcels.RAMSEY_FIELDS)


# ---- Massachusetts (the state's parcel files, one per town) ----------------------------------------------------
def test_ma_address_handles_units_ranges_and_blanks():
    assert fetch_parcels.ma_address("36 WASHINGTON ST") == ("36", "WASHINGTON ST")
    assert fetch_parcels.ma_address("10A main st") == ("10", "MAIN ST #A")
    assert fetch_parcels.ma_address("12-14 ELM ST") == ("12", "ELM ST")
    assert fetch_parcels.ma_address("4 CANAL PK #508", "508") == ("4", "CANAL PK #508")
    assert fetch_parcels.ma_address("10 LEVERETT AV", "2-C") == ("10", "LEVERETT AV #2-C")
    assert fetch_parcels.ma_address("WASHINGTON ST") is None
    assert fetch_parcels.ma_address(" ") is None


def test_ma_rows_keep_houses_and_condos_and_never_owner_columns():
    recs = [
        {"PROP_ID": "10_90", "LOC_ID": "M_245651_871743", "TOTAL_VAL": 519000, "FY": 2026, "LS_DATE": "20050128",
         "LS_PRICE": 320000, "USE_CODE": "1010", "SITE_ADDR": "36 WASHINGTON ST", "YEAR_BUILT": 1900, "RES_AREA": 2210,
         "OWNER1": "SOMEBODY"},
        {"PROP_ID": "10_91", "LOC_ID": "", "TOTAL_VAL": 456500, "FY": 2026, "LS_DATE": "20020109", "LS_PRICE": 10,
         "USE_CODE": "101", "SITE_ADDR": "", "ADDR_NUM": "40", "FULL_STR": "WASHINGTON ST", "YEAR_BUILT": 1935, "RES_AREA": 1360},
        {"PROP_ID": "7", "USE_CODE": "1040", "SITE_ADDR": "1 TWO FAMILY RD", "TOTAL_VAL": 1, "FY": 2026},  # two-family: left out
        {"PROP_ID": "8", "USE_CODE": "102", "SITE_ADDR": "5 SHARED WAY", "TOTAL_VAL": 300000, "FY": 2026, "RES_AREA": 900},
        {"PROP_ID": "9", "USE_CODE": "102", "SITE_ADDR": "5 SHARED WAY", "TOTAL_VAL": 310000, "FY": 2026, "RES_AREA": 950},
    ]
    rows = list(fetch_parcels.ma_rows("Plymouth", "Abington", recs, lambda unit, x, y: (-70.9, 42.1)))
    assert [r["COUNTY_PIN"] for r in rows] == ["10_90", "10_91"]  # the two units nobody can tell apart are left out
    a, b = rows
    assert (a["ANUMBER"], a["ST_NAME"], a["CTU_NAME"], a["CO_NAME"]) == ("36", "WASHINGTON ST", "Abington", "Plymouth")
    assert (a["EMV_TOTAL"], a["FIN_SQ_FT"], a["YEAR_BUILT"], a["VALUE_YEAR"]) == (519000, 2210, 1900, 2025)  # FY 2026 = Jan 1, 2025
    assert (a["SALE_DATE"], a["SALE_VALUE"], a["LON"], a["LAT"]) == ("2005-01-28", 320000, -70.9, 42.1)
    assert (b["ANUMBER"], b["ST_NAME"]) == ("40", "WASHINGTON ST") and b["SALE_VALUE"] is None and b["LAT"] is None  # $10 deed is no sale
    assert not any("OWNER" in k for r in rows for k in r)


def test_ma_towns_cover_the_state_once():
    numbers = [n for towns in fetch_parcels.MA_TOWNS.values() for n in towns]
    assert len(numbers) == 351 and sorted(numbers) == list(range(1, 352)) and len(fetch_parcels.MA_TOWNS) == 14
    assert all(f"{c} MA" in fetch_parcels.STANDALONE for c in fetch_parcels.MA_TOWNS)


def test_town_years_keeps_each_towns_year_and_holds_back_old_towns():
    def home(city, vy):
        return {"city": city, "vy": vy}
    homes = [home("Quincy", 2026)] * 3 + [home("Quincy", 2025)] + [home("Worcester", 2025)] * 2 + [home("Boston", 2022)] * 4
    kept, years, held = build_data.town_years(homes, 2024)
    assert years == {"Quincy": 2026, "Worcester": 2025} and held == {"Boston": 2022}
    assert len(kept) == 5 and all(h["city"] != "Boston" for h in kept)


def test_massachusetts_county_is_built_town_by_town(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    raw = tmp_path / "raw"
    raw.mkdir()

    def row(i, town, fy_year):
        return {"COUNTY_PIN": f"{town}{i}", "ANUMBER": str(i + 1), "ST_NAME": "ELM ST", "CTU_NAME": town, "CO_NAME": "Norfolk",
                "EMV_TOTAL": 500000 + i, "TOTAL_TAX": 0, "FIN_SQ_FT": 1500, "YEAR_BUILT": 1950, "USECLASS1": "Res single family",
                "DWELL_TYPE": "single family", "LAT": 42.2, "LON": -71.0, "VALUE_YEAR": fy_year}
    rows = [row(i, "Quincy", 2026) for i in range(600)] + [row(i, "Milton", 2025) for i in range(600)] \
        + [row(i, "Holbrook", 2021) for i in range(600)]
    (raw / "norfolk-ma.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    index = build_data.build(raw, tmp_path / "out")
    county = index["counties"][0]
    assert (county["name"], county["state"], county["slug"]) == ("Norfolk", "MA", "norfolk-ma")
    assert {c["name"]: c["vy"] for c in county["cities"]} == {"Quincy": 2026, "Milton": 2025}
    assert county["except"] == ["Holbrook"] and "value_year" not in county
    first = json.loads((tmp_path / "out" / "norfolk-ma" / "quincy.json").read_text())[0]
    assert first[build_data.ROW.index("tax")] == round(first[build_data.ROW.index("emv")] * 0.01178)  # Quincy


def test_ct_rows_keep_houses_and_condos_market_value_and_never_owner_columns():
    base = {"ZIP_CODE": "06106", "Occupancy": 1, "Living_Area": 1120, "AYB": 1939, "_pt": (-72.7, 41.7)}
    recs = [
        {**base, "Town_Name": "West Hartford", "Location": "69 PIONEER DRIVE", "CAMA_Link": "82590-1", "Assessed_Total": 357910,
         "Appraised_Land": 181500, "Appraised_Building": 318000, "Appraised_Outbuilding": 700,
         "State_Use_Description": "Res Dwelling", "Sale_Price": 750000, "Sale_Date": "3/22/2024 0:00", "Owner": "SOMEBODY"},
        {**base, "Town_Name": "Hartford", "Location": None, "Location_1": "97 MONTROSE ST", "CAMA_Link": "37070-1",
         "Assessed_Total": 63504, "Appraised_Land": 17600, "Appraised_Building": 153700, "Appraised_Outbuilding": 1500,
         "State_Use_Description": "ONE FAMILY", "Sale_Price": 0, "Sale_Date": "1/1/1900 12:00:00 AM"},
        {**base, "Town_Name": "New Haven", "Location": "311 SAINT RONAN ST #B-4", "CAMA_Link": "52070-2", "Assessed_Total": 350700,
         "State_Use_Description": "Condominium", "Sale_Price": 175000, "Sale_Date": "12-Nov-24"},
        {**base, "Town_Name": "New Haven", "Location": "135 CLINTON AV", "CAMA_Link": "52070-3", "Assessed_Total": 317030,
         "State_Use_Description": "Two Family", "Occupancy": 2},  # two-family: left out
        {**base, "Town_Name": "Avon", "Location_1": "LOVELY STREET", "CAMA_Link": "02060-1", "Assessed_Total": 361300,
         "State_Use_Description": "One Family"},  # no house number: left out
    ]
    rows = list(fetch_parcels.ct_rows(recs))
    assert [r["COUNTY_PIN"] for r in rows] == ["82590-1", "37070-1", "52070-2"]
    wh, hartford, condo = rows
    assert (wh["ANUMBER"], wh["ST_NAME"], wh["CTU_NAME"], wh["CO_NAME"]) == ("69", "PIONEER DRIVE", "West Hartford", "Connecticut")
    assert wh["EMV_TOTAL"] == round(357910 / 0.7) and (wh["SALE_DATE"], wh["SALE_VALUE"]) == ("2024-03-22", 750000)
    assert wh["VALUE_YEAR"] == 2021 and (wh["LON"], wh["LAT"]) == (-72.7, 41.7)  # revalues in 2026: the file holds 2021 values
    assert hartford["EMV_TOTAL"] == 172800 and hartford["SALE_VALUE"] is None  # Hartford's lower assessment share
    assert (condo["DWELL_TYPE"], condo["ST_NAME"], condo["SALE_DATE"]) == ("condo", "SAINT RONAN ST #B-4", "2024-11-12")
    assert not any("OWNER" in k.upper() for r in rows for k in r)
    assert not any(f.lower().startswith(("owner", "co_owner", "mailing")) for f in fetch_parcels.CT_FIELDS)
    assert len(fetch_parcels.CT_VALUED) == 169 and fetch_parcels.CT_VALUED["Stamford"] == 2022


def test_connecticut_marks_towns_whose_new_values_are_not_in_the_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    raw = tmp_path / "raw"
    raw.mkdir()

    def row(i, town, year):
        return {"COUNTY_PIN": f"{town}{i}", "ANUMBER": str(i + 1), "ST_NAME": "ELM ST", "CTU_NAME": town, "CO_NAME": "Connecticut",
                "EMV_TOTAL": 300000 + i, "TOTAL_TAX": 0, "FIN_SQ_FT": 1500, "YEAR_BUILT": 1950, "USECLASS1": "Res single family",
                "DWELL_TYPE": "single family", "LAT": 41.7, "LON": -72.7, "VALUE_YEAR": year}
    rows = [row(i, "Hartford", 2021) for i in range(600)] + [row(i, "Stamford", 2022) for i in range(600)]
    (raw / "connecticut-ct.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    county = build_data.build(raw, tmp_path / "out")["counties"][0]
    assert (county["name"], county["state"], county["slug"]) == ("Connecticut", "CT", "connecticut-ct")
    towns = {c["name"]: c for c in county["cities"]}
    assert towns["Hartford"]["vy"] == 2021 and towns["Hartford"]["rv"] == 2026
    assert towns["Stamford"]["vy"] == 2022 and "rv" not in towns["Stamford"]


def test_drop_copies_keeps_one_per_parcel():
    import build_data
    h = {"pin": "1", "addr": "1 MAIN ST", "sqft": 1500, "year": 1990, "emv": 200000, "price": 0, "sale": ""}
    sold = dict(h, price=210000, sale="2025-05-01")
    other = dict(h, pin="2")
    out = build_data.drop_copies([h, sold, dict(h), other])
    assert len(out) == 2 and any(x["price"] == 210000 for x in out)


def test_local_tax_rates_match_towns_with_zip_suffix():
    import tax_rates
    rates = {"county": {"wake-nc": 0.005}, "town": {"wake-nc": {"cary": 0.0088}}}
    assert tax_rates.rate_for(rates, "wake-nc", "Cary (27511)") == 0.0088
    assert tax_rates.rate_for(rates, "wake-nc", "Wake County") == 0.005
    assert tax_rates.rate_for(rates, "harris-tx", "Houston") is None


def test_condition_grade_and_effective_year_read_every_county_style():
    import fetch_parcels as fp
    assert [fp.cond_num(v) for v in ["GOOD", "GD", "A  AV", "AV-AVERAGE", "VP-VERY POOR", "P-", "EXCELLENT", "", "NO CONTRIBUTORY VALU", "3-AVERAGE"]] == \
        [5, 5, 4, 4, 1, 2, 7, 0, 0, 4]
    assert [fp.grade_num(v) for v in ["C", "C+", "B-", "C+1", "B+.5", "AA-", "X", "060", "", "100%", "85%"]] == [9, 10, 11, 10, 13, 17, 18, 0, 0, 9, 7]
    assert fp.eff_year("1950", "2016.00000", ".00000", "", "0") == 2016
    assert fp.dwelling_quality([{"p": "1", "c": "FR", "g": "D+", "y": "1920", "r": "1985"}, {"p": "1", "c": "EX"}],
                               "p", cond="c", grade="g", built="y", later=("r",)) == \
        {"1": {"COND_SCALE": 3, "GRADE_SCALE": 7, "EFF_YEAR": 1985}}
