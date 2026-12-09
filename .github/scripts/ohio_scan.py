"""Survey of free public Ohio parcel sources: which have home size, value and address."""
import json, re, sys, time, urllib.parse, urllib.request

UA = {"User-Agent": "property-tax-checker data robot"}
COUNTIES = """Adams Allen Ashland Ashtabula Athens Auglaize Belmont Brown Butler Carroll Champaign Clark Clermont Clinton
Columbiana Coshocton Crawford Cuyahoga Darke Defiance Delaware Erie Fairfield Fayette Franklin Fulton Gallia Geauga Greene
Guernsey Hamilton Hancock Hardin Harrison Henry Highland Hocking Holmes Huron Jackson Jefferson Knox Lake Lawrence Licking
Logan Lorain Lucas Madison Mahoning Marion Medina Meigs Mercer Miami Monroe Montgomery Morgan Morrow Muskingum Noble Ottawa
Paulding Perry Pickaway Pike Portage Preble Putnam Richland Ross Sandusky Scioto Seneca Shelby Stark Summit Trumbull
Tuscarawas Union Van_Wert Vinton Warren Washington Wayne Williams Wood Wyandot""".split()
SIZE = re.compile(r"liv|sfla|fin.*(sq|area)|(sq|sf).*(liv|fin|res)|heated|bldg.?(sq|area|sf)|res.?(area|sf|sq)|floor.?area|gla|tla|sqft|sq_ft|squarefe", re.I)
VALUE = re.compile(r"appr|mkt|market|tot.*val|val.*tot|certified|assess", re.I)
YEAR = re.compile(r"yr.?b|year.?b|yrblt|built", re.I)


def get(url, params=None, timeout=60):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for i in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return json.load(r)
        except Exception as e:
            err = e
            time.sleep(2)
    return {"error": str(err)[:120]}


def look(layer_url, label=""):
    meta = get(layer_url, {"f": "json"})
    fields = [f["name"] for f in meta.get("fields") or []]
    if not fields:
        return False
    size = [f for f in fields if SIZE.search(f)]
    val = [f for f in fields if VALUE.search(f)]
    yr = [f for f in fields if YEAR.search(f)]
    if not size:
        return False
    n = get(layer_url + "/query", {"where": "1=1", "returnCountOnly": "true", "f": "json"}).get("count")
    filled = {}
    for f in size[:6]:
        filled[f] = get(layer_url + "/query", {"where": f"{f} > 0", "returnCountOnly": "true", "f": "json"}).get("count")
    print(f"  HIT {label} {layer_url}\n     name={meta.get('name')} rows={n} size={filled} value={val[:8]} year={yr[:4]}")
    if "--fields" in sys.argv or n and max([v or 0 for v in filled.values()] or [0]) > 2000:
        print("     fields:", ", ".join(fields)[:1500])
        s = get(layer_url + "/query", {"where": f"{max(filled, key=lambda k: filled[k] or 0)} > 0", "outFields": "*",
                                         "returnGeometry": "false", "resultRecordCount": 1, "f": "json"})
        feats = s.get("features") or []
        if feats:
            a = feats[0]["attributes"]
            for k in list(a):
                if re.search(r"own|grant|mail|name|buyer|seller|payer|from$|to$|contact|attention|careof|deeded|lender|legal|sub", k, re.I):
                    a[k] = "(hidden)"
            print("     sample:", json.dumps(a)[:1800])
    sys.stdout.flush()
    return True


def service_layers(url):
    meta = get(url, {"f": "json"})
    return [f"{url}/{l['id']}" for l in (meta.get("layers") or []) + (meta.get("tables") or [])][:25]


print("== Statewide item")
item = get("https://www.arcgis.com/sharing/rest/content/items/26ab5fad8d5d4258a7492a14de83bc0e", {"f": "json"})
print(item.get("title"), item.get("url"), item.get("modified"))
if item.get("url"):
    for l in service_layers(item["url"]) or [item["url"]]:
        m = get(l, {"f": "json"})
        print(" layer", l, m.get("name"), [f["name"] for f in m.get("fields") or []][:80])
        look(l, "statewide")

print("== Known services")
for u in ["https://gis.cuyahogacounty.gov/server/rest/services/Open_Data_Parcels/MapServer",
          "https://gis.cuyahogacounty.gov/server/rest/services/Combined_Parcels/MapServer",
          "https://services.arcgis.com/VyRjdyMziYNF5Bwe/ArcGIS/rest/services/ParcelWebpublish/FeatureServer",
          "https://gis.ohiodnr.gov/arcgis/rest/services/OIT_Services/odnr_landbase_v2/MapServer"]:
    print(u)
    for l in service_layers(u):
        m = get(l, {"f": "json"})
        print("  ", l, m.get("name"), len(m.get("fields") or []))
        look(l)

print("== ArcGIS Online search per county")
seen = set()
for c in COUNTIES:
    name = c.replace("_", " ")
    print(f"-- {name}")
    hits = 0
    for q in (f'"{name} County" Ohio parcels', f'"{name} County" Ohio auditor CAMA'):
        res = get("https://www.arcgis.com/sharing/rest/search",
                  {"q": f'{q} (type:"Feature Service" OR type:"Map Service")', "num": 25, "f": "json"})
        for it in res.get("results") or []:
            url = it.get("url")
            if not url or url in seen:
                continue
            seen.add(url)
            layers = [url] if re.search(r"/\d+$", url) else service_layers(url)
            for l in layers[:12]:
                try:
                    if look(l, f"[{it.get('title')} by {it.get('owner')}]"):
                        hits += 1
                except Exception as e:
                    print("   err", l, str(e)[:80])
    print(f"   {hits} layers with a size-like field")
    sys.stdout.flush()
