"""Builds tax_rates.json: the tax rate a home pays on each extra dollar of value, by county and by town.

The site's yearly savings line is (county value - comparison value) x rate. Where a county's file has each home's own
bill, the site divides that bill by the value. Where it has none, it used to use one statewide stand-in; this table
gives the local rate instead. Rates are what applies to a dollar of the value the site shows (market value):
  - Connecticut: town mill rate (fiscal year ending June 2027, grand list 2025) x 70% assessment / 1000.
    State open data: data.ct.gov "Mill Rates" (emyx-j53e).
  - North Carolina: county rate 2026-27 + the municipal rate 2025-26 where the county's file names the town (NCDOR Local Government
    Division spreadsheets). Special district rates (fire, school districts) are not included.
  - Virginia: county rate per $100 (county budgets), plus town rates in Montgomery's two towns.
  - Massachusetts: the town's fiscal 2026 residential rate per $1,000 (Division of Local Services). A residential
    exemption (Boston, Cambridge, Somerville...) is a flat amount, so it does not change the tax on an extra dollar.
Sources are kept in tax_sources/. Run: python make_tax_rates.py
"""
import csv
import json
import re
from pathlib import Path

import openpyxl

HERE = Path(__file__).parent
SRC = HERE / "tax_sources"


def key(name):
    return re.sub(r"\s+", " ", str(name or "")).strip().lower()


def connecticut(town):
    latest = {}
    for r in csv.DictReader(open(SRC / "ct-mill-rates.csv")):
        if r["Town Code"] != r["Service District Code"]:
            continue  # fire and service districts within a town
        mill = r["Mill Rate - Real & Personal Property"] or r["Mill Rate"]
        if not mill:
            continue
        fy = int(r["Fiscal Year End June 30"])
        t = key(r["Municipality/District"])
        if fy >= 2026 and (t not in latest or fy > latest[t][0]):
            latest[t] = (fy, float(mill))
    town["connecticut-ct"] = {t: round(m * 0.7 / 1000, 5) for t, (fy, m) in sorted(latest.items())}


NC_COUNTIES = ["alamance", "carteret", "cumberland", "haywood", "henderson", "iredell", "mecklenburg", "moore",
               "onslow", "pitt", "wake"]
# Counties whose file names the town a home is taxed by (city limits or tax district). The others (Carteret, Henderson,
# Onslow, Haywood) give the post office name, which reaches well past town limits, so only the county rate is used there.
# Mecklenburg names unincorporated homes by post office too; they are few.
NC_TOWN_TAX = {"alamance", "cumberland", "iredell", "mecklenburg", "moore", "pitt", "wake"}
NC_ALIAS = {"foxfire village": "foxfire"}


def north_carolina(county, town):
    wb = openpyxl.load_workbook(SRC / "nc-2026-27-county-rates.xlsx", read_only=True, data_only=True)
    crate = {}
    for row in wb.worksheets[0].iter_rows(min_row=3, values_only=True):
        if row[0] and isinstance(row[1], (int, float)):
            crate[key(row[0])] = row[1] / 100
    wb = openpyxl.load_workbook(SRC / "nc-2025-26-rates.xlsx", read_only=True, data_only=True)
    muni = {}
    for row in wb.worksheets[0].iter_rows(min_row=3, values_only=True):
        cty, m, appr, mrate = key(row[0]), key(row[1]), key(row[2]), row[6]
        if m != "county only" and appr == cty and isinstance(mrate, (int, float)):
            muni.setdefault(cty, {})[m] = mrate / 100
    for c in NC_COUNTIES:
        slug = f"{c}-nc"
        county[slug] = round(crate[c], 5)
        if c in NC_TOWN_TAX:
            town[slug] = {NC_ALIAS.get(m, m): round(crate[c] + r, 5) for m, r in sorted(muni.get(c, {}).items())}


# Virginia, per $100. Postal town names (Vienna, Herndon in Fairfax) are wider than the towns, so town taxes are only
# added where the county's file names the town itself (Montgomery's jurisdiction field).
VA_COUNTY = {
    "albemarle-va": 0.894,     # calendar 2026, Board of Supervisors resolution
    "bedford-va": 0.41,        # 2025 (Cooper Center local tax rates); 2027 reassessment rate not set yet
    "chesterfield-va": 0.89,   # 2026
    "fairfax-va": 1.12,        # FY2027 adopted
    "fauquier-va": 0.97,       # 2025
    "james-city-va": 0.83,     # 2025
    "montgomery-va": 0.81,     # FY2027 adopted (May 2026)
    "york-va": 0.78,           # 2025
}
VA_TOWN = {"montgomery-va": {"blacksburg": 0.26, "christiansburg": 0.14}}  # town rates per $100


def virginia(county, town):
    for slug, r in VA_COUNTY.items():
        county[slug] = round(r / 100, 5)
    for slug, towns in VA_TOWN.items():
        town[slug] = {t: round((VA_COUNTY[slug] + r) / 100, 5) for t, r in towns.items()}


# Ohio counties whose files carry no tax bills. Ohio's own table of Class I (residential) net millage by county,
# times 0.2665: the median ratio, across the 30 Ohio counties on the site that do publish bills, of each county's
# typical bill per dollar of value to that millage (spread about +/-12%). Fairfield and Summit use their current rate
# sheets instead: Fairfield's tax year 2025 Class I effective rates (median ~42 mills x 35% x 0.9 rollback = 1.32%);
# Summit's tax year 2025 district rates (median 1.99% of value before the 10% rollback, then lower again after the
# 2026 reappraisal raised values), so 1.7%.
OH_NET_MILLS = {"ashtabula": 48.75, "athens": 51.85, "clark": 57.16, "clermont": 52.66, "fulton": 50.74,
                "hardin": 40.99, "jackson": 40.97, "licking": 48.28, "richland": 50.02, "wood": 53.69}
OH_FIXED = {"fairfield": 0.0132, "summit": 0.017}


def ohio(county):
    for c, mills in OH_NET_MILLS.items():
        county[f"{c}-oh"] = round(mills / 1000 * 0.2665, 5)
    for c, r in OH_FIXED.items():
        county[f"{c}-oh"] = r


def massachusetts(town):
    rates = {}
    for line in open(SRC / "ma-fy2026-residential-rates.txt"):
        if "|" in line and not line.startswith("#"):
            t, r = line.strip().split("|")
            rates[key(t)] = round(float(r) / 1000, 5)
    index = json.loads((HERE / "site" / "data" / "index.json").read_text())
    for c in index["counties"]:
        if c["slug"].endswith("-ma"):
            names = {key(re.sub(r"\s*\([^)]*\)\s*$", "", t["name"])) for t in c["cities"]}
            missing = names - rates.keys()
            if missing:
                print("no Massachusetts rate for", c["slug"], sorted(missing))
            town[c["slug"]] = {t: rates[t] for t in sorted(names & rates.keys())}


# Minnesota counties whose files carry no bills: the typical bill per dollar of value in their neighbours on the site
# (Goodhue: Dakota and Wabasha 1.15%; Isanti: Anoka 1.06%; Steele: none nearby, the middle of the state's 12 others).
MN_NEIGHBOUR = {"goodhue": 0.0115, "isanti": 0.0106, "steele": 0.0115}


def main():
    county, town = {}, {}
    connecticut(town)
    north_carolina(county, town)
    virginia(county, town)
    massachusetts(town)
    ohio(county)
    county.update(MN_NEIGHBOUR)
    out = {"note": "Built by make_tax_rates.py; rate per dollar of the value the site shows.",
           "county": dict(sorted(county.items())), "town": dict(sorted(town.items()))}
    (HERE / "tax_rates.json").write_text(json.dumps(out, indent=1) + "\n")
    print(len(county), "county rates,", sum(len(t) for t in town.values()), "town rates")


if __name__ == "__main__":
    main()
