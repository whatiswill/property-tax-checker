import json, collections, sys
sys.path.insert(0, ".")
import build_data
from pathlib import Path
idx = json.load(open("site/data/index.json"))
c = next((c for c in idx["counties"] if c["slug"] == "goodhue"), None)
print("INDEX", json.dumps({k: v for k, v in (c or {}).items() if k != "cities"}), sum(x["homes"] for x in (c or {}).get("cities", [])), "homes")
print("CITIES", [(x["name"], x["homes"]) for x in (c or {}).get("cities", [])])
print("TOTAL", sum(x["homes"] for k in idx["counties"] for x in k["cities"]))
raw = [json.loads(l) for l in open("raw/goodhue.jsonl")]
print("RAW", len(raw), "with pt", sum(1 for r in raw if r["LAT"]), collections.Counter(r["USECLASS1"] for r in raw).most_common(8))
homes = build_data.read_jsonl(Path("raw/goodhue.jsonl"))
pp = sorted(h["emv"] / h["sqft"] for h in homes if build_data.sized(h))
print("PPSF p10/p50/p90", [round(pp[int(len(pp) * q)]) for q in (0.1, 0.5, 0.9)], collections.Counter(h["type"] for h in homes).most_common(8))
for h in homes[:3] + homes[5000:5003]: print("HOME", h)
