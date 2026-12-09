import json, re, urllib.parse, urllib.request
BAD = re.compile(r"OWN|TAXPAY|MAIL|TAX_?ADD|NAME|BUYER|SELLER|GRANT|TP_|CONTACT|PHONE|EMAIL|RECIP|TXADR|OWADR|HMADDR|HM2|ALTERNATE", re.I)
def post(url, **p):
    p["f"] = "json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=urllib.parse.urlencode(p).encode(), headers={"User-Agent": "Mozilla/5.0"}), timeout=90) as r:
            return json.load(r)
    except Exception as e:
        return {"_err": str(e)[:100]}
def layer(url, where="1=1", n=300):
    print("\n=====", url, where)
    meta = post(url)
    fields = [f["name"] for f in meta.get("fields") or []]
    print(meta.get("name"), "| max", meta.get("maxRecordCount"), "| geom", meta.get("geometryType"), "| err", meta.get("_err"), "| edit", meta.get("editingInfo"))
    print("FIELDS", fields)
    print("COUNT", post(url + "/query", where=where, returnCountOnly="true").get("count"))
    safe = [f for f in fields if not BAD.search(f) and "SHAPE" not in f.upper() and not re.search(r"LEGAL|DOCINFO|URL", f, re.I)]
    d = post(url + "/query", where=where, outFields=",".join(safe), returnGeometry="false", resultRecordCount=n)
    rows = [f["attributes"] for f in d.get("features", [])]
    if not rows: print("NO ROWS", str(d)[:300]); return
    print("FILL of", len(rows), {f: c for f in safe if (c := sum(1 for r in rows if r.get(f) not in (None, "", 0, " ", "0")))})
    for r in rows[:2] + rows[len(rows)//2:len(rows)//2+2]: print(json.dumps({k: v for k, v in r.items() if v not in (None, "", " ", 0)})[:1500])
def folder(url):
    d = post(url); print("\n#####", url, json.dumps({k: d.get(k) for k in ("folders", "services", "layers", "tables", "_err")})[:2500])
G = "https://maps.co.goodhue.mn.us/server/rest/services/CountyDataGC/"
folder(G + "ParcelsAGOL/MapServer"); layer(G + "ParcelsAGOL/MapServer/0")
folder(G + "BaseMapTPV/MapServer")
layer("https://wfs.schneidercorp.com/arcgis/rest/services/LeSueurCountyMN_WFS/MapServer/1")
M = "https://enterprise.gisdata.mn.gov/aghost/rest/services/us_mn_state_mngeo"
d = post(M); print("MNGEO", [s["name"] for s in d.get("services", []) if re.search(r"parcel|prism", s["name"], re.I)])
for s in d.get("services", []):
    if re.search(r"prism", s["name"], re.I):
        u = f"https://enterprise.gisdata.mn.gov/aghost/rest/services/{s['name']}/{s['type']}"
        folder(u)
        m = post(u)
        for l in (m.get("layers") or [])[:3]:
            lm = post(f"{u}/{l['id']}")
            cf = next((f["name"] for f in lm.get("fields", []) if re.search(r"^CO_?NAME|COUNTY_?NAME|^COUNTY$", f["name"], re.I)), None)
            print("county field", cf)
            for co in ("Goodhue", "Le Sueur", "Olmsted"):
                layer(f"{u}/{l['id']}", where=f"{cf}='{co}'" if cf else "1=1", n=200)
A = "https://services8.arcgis.com/81iGvYZfKpMfrgYJ/arcgis/rest/services/Soft_Parcels_City_of_RedWing_WFL1/FeatureServer"
folder(A)
F = "APPRCL,TPYEAR,TAXINFOYEAR,ASMT_YR,PHYSADDR,PHYSCITY,ESTTOTVAL,TPLAND,TPBLDG,TPRTMV,R_MKT_VAL,TOT_TAX,ORIG_TAX,STORIES,LIVE_SQ_FT,YR_BUILT,LADRNO,LADRADD,LADRDIR,LADRSTR,LADRSUF,LADRSUF2,UNIT"
d = post(A + "/14/query", where="LIVE_SQ_FT > 0 AND PHYSCITY = 'ZUMBROTA'", outFields=F, returnGeometry="false", resultRecordCount=6)
for f in d.get("features", []): print("RW", json.dumps(f["attributes"]))
print("RW dup pins", post(A + "/14/query", where="LIVE_SQ_FT > 0", returnCountOnly="true", returnDistinctValues="true", outFields="APPRCL"))
