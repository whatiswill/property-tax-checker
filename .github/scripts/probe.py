import json, statistics, collections
idx = json.load(open("site/data/index.json"))
c = next((c for c in idx["counties"] if c["slug"] == "stearns"), None)
print("INDEX", json.dumps({k: v for k, v in (c or {}).items() if k != "cities"}))
print("CITIES", [(x["name"], x["homes"]) for x in (c or {}).get("cities", [])])
print("SKIPPED", [s for s in idx["skipped"] if s["name"] == "Stearns"])
print("REPORT", json.load(open("data_report.json")).get("stearns"))
extra = [json.loads(l) for l in open("raw/extra/stearns.jsonl")]
print("EXTRA rows", len(extra), "with value", sum(1 for e in extra if e["EMV_TOTAL"]), "with addr", sum(1 for e in extra if e["ADDR"]), "with sale", sum(1 for e in extra if e["SALE_VALUE"]))
by = collections.defaultdict(list)
for e in extra:
    if e["EMV_TOTAL"]: by[e["DWELL_TYPE"]].append(e["EMV_TOTAL"] / e["FIN_SQ_FT"])
for k, v in sorted(by.items(), key=lambda kv: -len(kv[1]))[:12]: print("STORY", k, len(v), round(statistics.median(v)))
raw = [json.loads(l) for l in open("raw/stearns.jsonl")]
print("STATE rows", len(raw), "sample pins", [r.get("COUNTY_PIN") for r in raw[:5]], "use", collections.Counter(r.get("USECLASS1") for r in raw).most_common(8))
import glob
for f in sorted(glob.glob("site/data/stearns/*.json"))[:40:8]:
    for h in json.load(open(f))[:3]: print("HOME", f.split("/")[-1], h)
