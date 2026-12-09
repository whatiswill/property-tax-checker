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
P = "https://enterprise.gisdata.mn.gov/aghost/rest/services/us_mn_state_mngeo/plan_prism_minnesota/MapServer/0"
m = post(P)
print("PRISM FIELDS", [(f["name"], f["type"][13:]) for f in m.get("fields", [])])
cf = next((f["name"] for f in m.get("fields", []) if re.search(r"^CO_?NAME|COUNTY_?NAME|^COUNTY$", f["name"], re.I)), None)
print("county field", cf)
layer(P, where=f"{cf}='Goodhue'" if cf else "1=1", n=300)
A = "https://services8.arcgis.com/81iGvYZfKpMfrgYJ/arcgis/rest/services/Soft_Parcels_City_of_RedWing_WFL1/FeatureServer"
for pin in (380010201, 380010501, 250010101):
    print("PIN", pin)
