import json, collections, sys
sys.path.insert(0, ".")
import build_data, fetch_parcels as fp
from pathlib import Path
S = fp.STEARNS
st = lambda t, f, w="1=1": fp.get_json(S + t + "/query", {"where": w, "groupByFieldsForStatistics": f, "f": "json",
    "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "n"}])})
print("VAL YEARS", [(f["attributes"]) for f in st("20", "TaxYear")["features"]])
print("SALES MKT", [(f["attributes"]) for f in st("17", "MKTVALID,QU")["features"]])
print("STY", sorted([(f["attributes"]["BL_STY"], f["attributes"]["n"]) for f in st("31", "BL_STY")["features"]], key=lambda x: -x[1])[:15])
homes = build_data.read_jsonl(Path("raw/stearns.jsonl"))
tot, good = collections.Counter(), collections.Counter()
for h in homes:
    tot[h["city"]] += 1; good[h["city"]] += build_data.sized(h)
print("CITY sized/total", sorted([(c, good[c], tot[c]) for c in tot], key=lambda x: -x[2])[:45])
raw = {build_data.pin_key(json.loads(l)["COUNTY_PIN"]): json.loads(l) for l in open("raw/stearns.jsonl")}
vals = collections.defaultdict(dict)
for r in fp.table_rows(S + "20", ["Pin", "TaxYear", "TotalEmv"], "TaxYear >= 2025"):
    vals[build_data.pin_key(r["Pin"])][r["TaxYear"]] = fp.dollars(r["TotalEmv"])
eq = collections.Counter(); n = 0
extra = [json.loads(l) for l in open("raw/extra/stearns.jsonl")]
have = collections.Counter()
for e in extra:
    k = build_data.pin_key(e["PIN"]); v = vals.get(k, {})
    have[tuple(sorted(y for y in v if v[y] > 0))] += 1
    s = build_data.to_int((raw.get(k) or {}).get("EMV_TOTAL"))
    if s:
        n += 1
        for y, x in v.items():
            if x == s: eq[y] += 1
print("HOUSE years with value", have.most_common(8))
print("STATE value equals county year", n, dict(eq))
sz = [h for h in homes if build_data.sized(h)]
print("PPSF outliers <60", sum(1 for h in sz if h["emv"] / h["sqft"] < 60), ">600", sum(1 for h in sz if h["emv"] / h["sqft"] > 600), "of", len(sz))
print("USE of sized", collections.Counter(h["type"] for h in sz).most_common(8))
