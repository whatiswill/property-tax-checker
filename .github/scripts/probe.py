import json, re, sys, urllib.parse, urllib.request
BAD = re.compile(r"OWN|TAXPAY|MAIL|TAX_ADD|NAME|BUYER|SELLER|GRANT", re.I)
def get(url, **p):
    p["f"] = "json"
    u = url + "?" + urllib.parse.urlencode(p)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=120) as r:
            return json.load(r)
    except Exception as e:
        return {"error": str(e)}
def layer(url, n=1000, where="1=1"):
    print("\n=====", url)
    meta = get(url)
    if "error" in meta: print("ERR", meta["error"]); return
    fields = [f["name"] for f in meta.get("fields") or []]
    print(meta.get("name"), "| maxRecordCount", meta.get("maxRecordCount"))
    print("FIELDS", fields)
    print("COUNT", get(url + "/query", where=where, returnCountOnly="true"))
    safe = [f for f in fields if not BAD.search(f)]
    d = get(url + "/query", where=where, outFields=",".join(safe), returnGeometry="false", resultRecordCount=n)
    rows = [f["attributes"] for f in d.get("features", [])]
    if not rows: print("NO ROWS", str(d)[:400]); return
    fill = {f: sum(1 for r in rows if r.get(f) not in (None, "", 0, " ", "0")) for f in safe}
    print("FILL of", len(rows), fill)
    for r in rows[:3] + rows[len(rows)//2:len(rows)//2+3]: print(json.dumps(r)[:1500])
def folder(url):
    print("\n#####", url)
    d = get(url)
    print(json.dumps(d)[:3000])
C = "https://map.claycountymn.gov/arcgis/rest/services/"
S = "https://gis.stearnscountymn.gov/arcgis/rest/services/"
H = "https://gis.chisagocountymn.gov/arcgis/rest/services/"
layer(C + "CLAY_PINHISTORY/MapServer/0")
layer(C + "CLAY_PINHISTORY/MapServer/0", where="RESFLRAREA > 0")
layer(C + "ParcelSales/ParcelSales/FeatureServer/0")
layer(C + "Administrative/Tax_Parcels/FeatureServer/1")
folder(S + "DataFi/DataFi_Tables/MapServer")
layer(S + "DataFi/DataFi_Tables/MapServer/31")
layer(S + "DataFi/DataFi_Tables/MapServer/17")
layer(S + "DataFi/DataFi_Tables/MapServer/8")
folder(S + "Assessor")
folder(H + "DynamicData/MapServer")
folder(H + "AssessmentInformation")
