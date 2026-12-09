import json, collections, sys, urllib.parse, urllib.request
sys.path.insert(0, ".")
import build_data
from pathlib import Path
idx = json.load(open("site/data/index.json"))
for slug in ("isanti",):
    c = next((c for c in idx["counties"] if c["slug"] == slug), None)
    print("INDEX", slug, json.dumps({k: v for k, v in (c or {}).items() if k != "cities"}), sum(x["homes"] for x in (c or {}).get("cities", [])), "homes")
    print("CITIES", [(x["name"], x["homes"]) for x in (c or {}).get("cities", [])])
    print("SKIPPED", [s for s in idx["skipped"] if s["name"].lower() == slug])
    extra = [json.loads(l) for l in open(f"raw/extra/{slug}.jsonl")]
    raw = [json.loads(l) for l in open(f"raw/{slug}.jsonl")]
    pins = {build_data.pin_key(r.get("COUNTY_PIN")) for r in raw}
    print("EXTRA", len(extra), "pin matches", sum(1 for e in extra if build_data.pin_key(e["PIN"]) in pins), "state sample", [r.get("COUNTY_PIN") for r in raw[:3]], "extra sample", [e["PIN"] for e in extra[:3]])
    print("STATE dwell", collections.Counter(r.get("DWELL_TYPE") for r in raw).most_common(5), "emv filled", sum(1 for r in raw if r.get("EMV_TOTAL")), "of", len(raw))
    homes = build_data.read_jsonl(Path(f"raw/{slug}.jsonl"))
    tot, good = collections.Counter(), collections.Counter()
    for h in homes: tot[h["city"]] += 1; good[h["city"]] += build_data.sized(h)
    print("CITY sized/total", sorted([(c_, good[c_], tot[c_]) for c_ in tot], key=lambda x: -x[2])[:30])
    sz = [h for h in homes if build_data.sized(h)]
    pp = sorted(h["emv"] / h["sqft"] for h in sz)
    print("PPSF p10/p50/p90", [round(pp[int(len(pp) * q)]) for q in (0.1, 0.5, 0.9)] if pp else None, "sample", sz[:3])
