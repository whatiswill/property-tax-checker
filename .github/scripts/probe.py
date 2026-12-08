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
for t in (29, 20, 7, 15, 30, 10):
    layer(S + "DataFi/DataFi_Tables/MapServer/%d" % t)
layer(S + "DataFi/DataFi_Tables/MapServer/31", where="BL_STY > 1")
layer(S + "DataFi/DataFi_Tables/MapServer/17", where="MKTVALID IS NOT NULL")
print(get(S + "DataFi/DataFi_Tables/MapServer/31/query", where="1=1", groupByFieldsForStatistics="BLDGTYPE", outStatistics=json.dumps([{"statisticType":"count","onStatisticField":"OBJECTID","outStatisticFieldName":"n"}])))
print(get(S + "DataFi/DataFi_Tables/MapServer/31/query", where="1=1", groupByFieldsForStatistics="TAXYR,BLSEQNO", outStatistics=json.dumps([{"statisticType":"count","onStatisticField":"OBJECTID","outStatisticFieldName":"n"}])))
folder(H + "AssessmentInformation/TaxParcels/MapServer")
for t in (0, 1, 2):
    layer(H + "AssessmentInformation/TaxParcels/MapServer/%d" % t)
