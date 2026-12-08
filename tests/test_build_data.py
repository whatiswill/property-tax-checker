import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_data  # noqa: E402


def make_gpkg(path: Path) -> None:
    con = sqlite3.connect(str(path))
    con.execute("CREATE TABLE gpkg_contents (table_name TEXT)")
    con.execute(
        "CREATE TABLE parcels (fid INTEGER, COUNTY_PIN TEXT, ANUMBER INTEGER, ST_PRE_DIR TEXT,"
        " ST_NAME TEXT, ST_POS_TYP TEXT, CTU_NAME TEXT, CO_NAME TEXT, EMV_TOTAL REAL,"
        " TOTAL_TAX REAL, FIN_SQ_FT REAL, YEAR_BUILT INTEGER, USECLASS1 TEXT, DWELL_TYPE TEXT,"
        " SALE_DATE TEXT, SALE_VALUE REAL, HOMESTEAD TEXT)")
    rows = [
        ("1", 101, None, "Oak", "Ln", "APPLE VALLEY", "Dakota", 350000, 4100, 1800, 1995,
         "Res 1 unit", "Single Family", "2026-05-01", 360000, "Y"),
        ("2", 103, "N", "Oak", "Ln", "APPLE VALLEY", "Dakota", 400000, 4700, 1850, 1996,
         "Residential", "Single Family", "20250815", 395000, "Y"),
        ("3", 5, None, "Main", "St", "EAGAN", "Dakota", 900000, 20000, 9000, 1980,
         "Apartment", "", None, None, "N"),  # skipped: apartments
        ("4", 7, None, "Elm", "St", "EDINA", "Hennepin", 500000, 6000, 2000, 1960,
         "Res 1 unit", "Single Family", None, None, "Y"),  # skipped: other county
        ("5", 0, None, "Birch", "Rd", "EAGAN", "Dakota", 300000, 3500, 1500, 1990,
         "Res 1 unit", "Single Family", None, None, "Y"),  # skipped: no house number
    ]
    con.executemany("INSERT INTO parcels VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()


def test_reads_only_county_homes(tmp_path):
    gpkg = tmp_path / "p.gpkg"
    make_gpkg(gpkg)
    homes = build_data.read_homes(gpkg, "Dakota")
    assert [h["addr"] for h in homes] == ["101 OAK LN", "103 N OAK LN"]
    assert homes[0]["city"] == "Apple Valley"
    assert homes[1]["sale"] == "2025-08-15"
    assert homes[0]["emv"] == 350000 and homes[0]["sqft"] == 1800


def test_writes_one_file_per_city(tmp_path):
    gpkg = tmp_path / "p.gpkg"
    make_gpkg(gpkg)
    homes = build_data.read_homes(gpkg, "Dakota")
    index = build_data.write_site_data(homes, tmp_path / "out", "Dakota")
    assert index["cities"] == [{"name": "Apple Valley", "file": "apple-valley.json", "homes": 2}]
    rows = json.loads((tmp_path / "out" / "apple-valley.json").read_text())
    assert rows[0][:5] == ["1", "101 OAK LN", 1800, 1995, 350000]
    # No owner names or anything beyond what the page needs.
    assert len(rows[0]) == len(build_data.ROW)
