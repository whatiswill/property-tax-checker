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
  - Texas: Comptroller 2025 rate reports (county, city, school district, all units): see texas().
  - Florida: Department of Revenue 2025 County Profiles (taxes levied / taxable value): see florida().
  - Cook County, Illinois: the Clerk's 2024 average composite rate per municipality: see cook().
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


# Ohio counties whose files carry no tax bills: Ohio's tax year 2024 Class I (residential) effective rate for the county
# (Department of Taxation annual report 2025, table 45; tax_sources/oh-ty2024-class1-effective-mills.json), times
# 0.2856: the median ratio, across the 30 Ohio counties on the site that do publish bills, of each county's typical bill
# per dollar of value to that rate (35% assessment less the state credits; spread about +/-9%).
OH_NO_BILLS = ["ashtabula", "athens", "clark", "clermont", "fairfield", "fulton", "hardin", "jackson", "licking",
               "richland", "summit", "wood"]
OH_FACTOR = 0.2856


def ohio(county):
    mills = json.loads((SRC / "oh-ty2024-class1-effective-mills.json").read_text())
    for c in OH_NO_BILLS:
        county[f"{c}-oh"] = round(mills[c] / 1000 * OH_FACTOR, 5)


def tx_rows(name):
    ws = openpyxl.load_workbook(SRC / name, read_only=True, data_only=True)["Detail"]
    it = ws.iter_rows(min_row=3, values_only=True)
    head = next(it)
    return [dict(zip(head, r)) for r in it if r[0]]


def texas(county, town):
    """County + school district (weighted by taxable value across the county's districts) + hospital district + the
    middle college district rate, plus the city's own rate where the home's address names a city in the county.
    Left out: utility, water, emergency-services and improvement districts (MUDs etc.), which only some streets pay."""
    import collections
    cty = {key(r["COUNTY NAME"]): (r["COUNTY ID"], r["TOTAL COUNTY TAX RATE"]) for r in tx_rows("tx-2025-county-rates.xlsx")}
    isd = collections.defaultdict(lambda: [0.0, 0.0])
    for r in tx_rows("tx-2025-school-rates.xlsx"):
        v = r["TAXABLE VALUE M&O"] or 0
        isd[key(r["COUNTY NAME"])][0] += v * (r["TOTAL TAX RATE"] or 0)
        isd[key(r["COUNTY NAME"])][1] += v
    city = collections.defaultdict(dict)
    for r in tx_rows("tx-2025-city-rates.xlsx"):
        city[key(r["COUNTY NAME"])][key(r["TAXING UNIT NAME"])] = r["TOTAL TAX RATE"] or 0
    ws = openpyxl.load_workbook(SRC / "tx-2025-total-rates.xlsx", read_only=True, data_only=True).worksheets[0]
    hosp, college = collections.defaultdict(list), collections.defaultdict(list)
    for name, uid, rate in ws.iter_rows(min_row=4, values_only=True):
        if uid and rate:
            cid, _, kind = str(uid).split("-")
            if kind == "11":  # hospital district
                hosp[cid].append(rate)
            elif kind == "15":  # junior college district
                college[cid].append(rate)
    index = json.loads((HERE / "site" / "data" / "index.json").read_text())
    for c in index["counties"]:
        if c.get("state") != "TX":
            continue
        n = key(c["slug"][:-3].replace("-", " "))
        cid, crate = cty[n]
        extra = max(hosp.get(cid, [0])) + sorted(college.get(cid, [0]))[len(college.get(cid, [0])) // 2]
        base = crate + isd[n][0] / isd[n][1] + extra
        county[c["slug"]] = round(base / 100, 5)
        town[c["slug"]] = {t: round((base + r) / 100, 5) for t, r in sorted(city[n].items()) if r}


def florida(county):
    """Each county's 2025 property taxes over its taxable value: county + school + other districts + city taxes
    spread over the whole county (city homes pay a little more, others less). A Save Our Homes cap can make the real
    saving smaller; the site says so beside the figure."""
    data = json.loads((SRC / "fl-2025-county-taxes.json").read_text())["counties"]
    index = json.loads((HERE / "site" / "data" / "index.json").read_text())
    by_key = {re.sub(r"[^a-z]", "", n.lower().replace("saint", "st")): v for n, v in data.items()}
    for c in index["counties"]:
        if c.get("state") == "FL":
            v = by_key[re.sub(r"[^a-z]", "", c["slug"][:-3].replace("saint", "st"))]
            rate = (v["county_tax"] + v["municipal_tax"] + v["other_tax"]) / v["county_taxable"] \
                + v["school_tax"] / v["school_taxable"]
            county[c["slug"]] = round(rate, 5)


COOK_ALIAS = {"chgo": "chicago", "chicagohts": "chicagoheights", "elkgrovevl": "elkgrovevillage",
              "mountprospect": "mtprospect", "orlandpk": "orlandpark"}


def cook(county, town):
    """Cook: market value x 10% assessment x the state equalizer x the municipality's average composite rate. The
    homeowner exemption is a flat EAV cut, so it does not change the tax on an extra dollar of value. Places the report
    has no page for (unincorporated areas, towns mostly in other counties) get the middle suburban rate."""
    data = json.loads((SRC / "cook-2024-composite-rates.json").read_text())
    per = 0.10 * data["equalizer"] / 100
    rates = {re.sub(r"[^a-z]", "", k.lower()): v * per for k, v in data["composite"].items()}
    suburbs = sorted(v for k, v in rates.items() if k != "chicago")
    county["cook-il"] = round(suburbs[len(suburbs) // 2], 5)
    index = json.loads((HERE / "site" / "data" / "index.json").read_text())
    c = next(c for c in index["counties"] if c["slug"] == "cook-il")
    town["cook-il"] = {}
    for t in c["cities"]:
        name = key(re.sub(r"\s*\([^)]*\)\s*$", "", t["name"]))
        k = re.sub(r"[^a-z]", "", name)
        r = rates.get(COOK_ALIAS.get(k, k))
        if r:
            town["cook-il"][name] = round(r, 5)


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
    texas(county, town)
    florida(county)
    cook(county, town)
    county.update(MN_NEIGHBOUR)
    out = {"note": "Built by make_tax_rates.py; rate per dollar of the value the site shows.",
           "county": dict(sorted(county.items())), "town": dict(sorted(town.items()))}
    (HERE / "tax_rates.json").write_text(json.dumps(out, indent=1) + "\n")
    print(len(county), "county rates,", sum(len(t) for t in town.values()), "town rates")


if __name__ == "__main__":
    main()
