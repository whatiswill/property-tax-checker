import json, collections, sys, glob
sys.path.insert(0, ".")
import build_data
idx = json.load(open("site/data/index.json"))
c = next(c for c in idx["counties"] if c["slug"] == "stearns")
print("INDEX", json.dumps({k: v for k, v in c.items() if k != "cities"}), len(c["cities"]), "cities", sum(x["homes"] for x in c["cities"]), "homes")
print("TOTAL", sum(x["homes"] for k in idx["counties"] for x in k["cities"]))
extra = {build_data.pin_key(json.loads(l)["PIN"]): json.loads(l) for l in open("raw/extra/stearns.jsonl")}
print("EXTRA with sale", sum(1 for e in extra.values() if e["SALE_VALUE"]))
own, old = collections.Counter(), collections.Counter()
for f in glob.glob("site/data/stearns/*.json"):
    for h in json.load(open(f)):
        e = extra.get(build_data.pin_key(h[0]))
        (own if e and e["EMV_TOTAL"] else old)[f.split("/")[-1][:-5]] += 1
print("CITY county-value/state-value", sorted([(k, own[k], old[k]) for k in set(own) | set(old)], key=lambda x: -x[2])[:30])
print("MIXED cities", [(k, own[k], old[k]) for k in set(own) | set(old) if min(own[k], old[k]) > 0.1 * (own[k] + old[k])])
