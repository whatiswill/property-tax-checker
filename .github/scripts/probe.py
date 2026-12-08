import json, collections, sys, urllib.parse, urllib.request
sys.path.insert(0, ".")
import build_data
from pathlib import Path
idx = json.load(open("site/data/index.json"))
for slug in ("isanti", "steele"):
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
def post(url, **p):
    p["f"] = "json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=urllib.parse.urlencode(p).encode(), headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
            return json.load(r)
    except Exception as e:
        return {"_err": str(e)[:100]}
F = "APPRCL,ASMT_YR,PHYSADDR,PHYSCITY,PHYSZIP,TPCLS1_DSC,ESTTOTVAL,TOT_TAX,STORIES,STYLE,STRUC_TYP,LIVE_SQ_FT,TOT_SQ_FT,YR_BUILT,TDTDNM,TXDT_DSC"
for u in ["https://services8.arcgis.com/81iGvYZfKpMfrgYJ/arcgis/rest/services/Soft_Parcels_City_of_RedWing_WFL1/FeatureServer/14",
          "https://services2.arcgis.com/ZkOsbg84o8DsPPaP/arcgis/rest/services/Zoning_by_Parcel_Le_Sueur_County/FeatureServer/0"]:
    print("\n=====", u)
    d = post(u + "/query", where="LIVE_SQ_FT > 0", outFields=F, returnGeometry="false", resultRecordCount=300)
    rows = [f["attributes"] for f in d.get("features", [])]
    print(len(rows), str(d)[:200] if not rows else "")
    for r in rows[:3] + rows[150:153]: print(json.dumps(r))
    for g in ("PHYSCITY", "ASMT_YR", "TPCLS1_DSC"):
        s = post(u + "/query", where="LIVE_SQ_FT > 0", groupByFieldsForStatistics=g, outStatistics=json.dumps([{"statisticType": "count", "onStatisticField": "LIVE_SQ_FT", "outStatisticFieldName": "n"}]))
        print(g, sorted([(f["attributes"][g], f["attributes"]["n"]) for f in s.get("features", [])], key=lambda x: -x[1])[:40], s.get("_err"))
    m = post(u); print("EDIT", m.get("editingInfo"), m.get("description", "")[:200])
