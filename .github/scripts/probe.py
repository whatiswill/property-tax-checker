import json, re, urllib.parse, urllib.request, concurrent.futures as cf
BAD = re.compile(r"OWN|TAXPAY|MAIL|TAX_?ADD|NAME|BUYER|SELLER|GRANT|TP_|CONTACT|PHONE|EMAIL", re.I)
SIZE = re.compile(r"SQFT|SQ_FT|SQUAREF|LIVING|LIV_?AREA|FINISH|FIN_|FLR_?AREA|FLOORAREA|FIRSTFL|(^|_)GLA|HEATED|HEAT|ABOVEGR|BLDG_?AREA|BLDG_?SF|(^|_)TLA|MAINFL|GROSS_?AREA|RESAREA", re.I)
def get(url, **p):
    p["f"] = "json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url + "?" + urllib.parse.urlencode(p), headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
            return json.load(r)
    except Exception as e:
        return {"_err": str(e)[:80]}
def layer(url, n=400):
    print("\n=====", url)
    meta = get(url)
    fields = [f["name"] for f in meta.get("fields") or []]
    print(meta.get("name"), "| max", meta.get("maxRecordCount"), "| err", meta.get("_err"))
    print("FIELDS", fields)
    print("COUNT", get(url + "/query", where="1=1", returnCountOnly="true").get("count"))
    safe = [f for f in fields if not BAD.search(f) and "SHAPE" not in f.upper()]
    d = get(url + "/query", where="1=1", outFields=",".join(safe), returnGeometry="false", resultRecordCount=n)
    rows = [f["attributes"] for f in d.get("features", [])]
    if not rows: print("NO ROWS", str(d)[:300]); return
    print("FILL of", len(rows), {f: c for f in safe if (c := sum(1 for r in rows if r.get(f) not in (None, "", 0, " ", "0")))})
    for r in rows[:2] + rows[len(rows)//2:len(rows)//2+2]: print(json.dumps({k: v for k, v in r.items() if v not in (None, "", " ")})[:1400])
W = "https://wfs.schneidercorp.com/arcgis/rest/services"
d = get(W)
mn = [s for s in d.get("services", []) if re.search(r"MN", s["name"])]
print("SCHNEIDER MN", [s["name"] for s in mn], "of", len(d.get("services", [])), "folders", d.get("folders"))
def scan(s):
    url = f"{W}/{s['name']}/{s['type']}"
    out = []
    m = get(url)
    for l in (m.get("layers") or []) + (m.get("tables") or []):
        if l.get("subLayerIds"): continue
        lm = get(f"{url}/{l['id']}")
        names = [f["name"] for f in lm.get("fields") or []]
        hits = [x for x in names if SIZE.search(x) and not re.search(r"LOT|LAND|ACRE|SHAPE|GAR|BUS_", x, re.I)]
        tot = get(f"{url}/{l['id']}/query", where="1=1", returnCountOnly="true").get("count")
        cnt = {h: get(f"{url}/{l['id']}/query", where=f"{h} > 0", returnCountOnly="true").get("count") for h in hits[:3]}
        out.append((s["name"], l["id"], l["name"], tot, cnt, len(names)))
    return out
with cf.ThreadPoolExecutor(6) as ex:
    for res in ex.map(scan, mn):
        for r in res:
            if r[4] or re.search(r"parcel", r[2], re.I): print("SCH", r)
A = "https://services%s.arcgis.com/%s/arcgis/rest/services/%s"
for u in ["https://gis.steele.mn/server/rest/services/Tax_Parcel_Sales/MapServer/0",
          W + "/IsantiCountyMN_WFS/MapServer/0",
          "https://maps.co.goodhue.mn.us/server/rest/services/CountyDataGC/Comparative_Layer/MapServer/0",
          A % ("8", "81iGvYZfKpMfrgYJ", "Soft_Parcels_City_of_RedWing_WFL1/FeatureServer/14"),
          A % ("8", "81iGvYZfKpMfrgYJ", "Soft_Parcels_City_of_RedWing_WFL1/FeatureServer/12"),
          A % ("2", "ZkOsbg84o8DsPPaP", "Zoning_by_Parcel_Le_Sueur_County/FeatureServer/0"),
          A % ("5", "kiNZ3LIqp5hnKGsi", "Basemap_LSL_view/FeatureServer/5"),
          A % ("2", "yoz1ZtATTCokO9nU", "City_of_Rochester_Tax_Parcel_Records_Snapshot_2012/FeatureServer/0"),
          A % ("2", "F0eFMri3OWS05kGc", "PineCityMN_ParkInventoryBase/FeatureServer/1"),
          A % ("", "8df8p0NlLFEShl0r", "8501_Parcels_Merged_Classified/FeatureServer/2")]:
    layer(u)
for root in ["https://gis.steele.mn/server/rest/services", "https://maps.co.goodhue.mn.us/server/rest/services", "https://maps.co.goodhue.mn.us/server/rest/services/CountyDataGC"]:
    print("\n#####", root, json.dumps(get(root))[:2500])
