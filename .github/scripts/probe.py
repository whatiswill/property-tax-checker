import json, re, sys, urllib.parse, urllib.request, concurrent.futures as cf
SIZE = re.compile(r"SQFT|SQ_FT|SQUAREF|LIVING|LIV_?AREA|FINISH|FIN_|FLR_?AREA|FLOORAREA|FIRSTFL|(^|_)GLA|HEATED|ABOVEGR|BLDG_?AREA|BLDG_?SF|(^|_)TLA|MAINFL|GROSS_?AREA|RESAREA|HOUSE_?SF", re.I)
NOT = re.compile(r"LOT|LAND|ACRE|PARCEL|SHAPE|GARAGE|BSMT|BASEMENT|DECK|PORCH|SITE|ZON", re.I)
COUNTIES = "Aitkin,Becker,Beltrami,Benton,Big Stone,Blue Earth,Brown,Carlton,Cass,Chippewa,Chisago,Clay,Clearwater,Cook,Cottonwood,Crow Wing,Dodge,Douglas,Faribault,Fillmore,Freeborn,Goodhue,Grant,Hennepin,Houston,Hubbard,Isanti,Itasca,Jackson,Kanabec,Kandiyohi,Kittson,Koochiching,Lac qui Parle,Lake,Lake of the Woods,Le Sueur,Lincoln,Lyon,McLeod,Mahnomen,Marshall,Martin,Meeker,Mille Lacs,Morrison,Mower,Murray,Nicollet,Nobles,Norman,Olmsted,Otter Tail,Pennington,Pine,Pipestone,Polk,Pope,Red Lake,Redwood,Renville,Rice,Rock,Roseau,Sherburne,Sibley,Steele,Stevens,Swift,Todd,Traverse,Wadena,Waseca,Watonwan,Wilkin,Winona,Wright,Yellow Medicine".split(",")
CITIES = "Bloomington,Brooklyn Park,Plymouth,Maple Grove,Eden Prairie,Edina,Minnetonka,St. Louis Park,Richfield,Rochester,St. Cloud,Mankato,Brooklyn Center,Golden Valley,Hopkins,Crystal,New Hope,Champlin,Rogers,Elk River,Owatonna,Winona,Faribault,Northfield,Willmar,Austin,Albert Lea,Bemidji,Brainerd,Fergus Falls,Alexandria,Red Wing,Hutchinson,Marshall,Buffalo,Monticello,Otsego,St. Michael,Big Lake,New Ulm,Worthington,Fairmont,North Mankato,Hibbing,Grand Rapids,Baxter,Dayton,Corcoran,Medina,Orono,Minnetrista,Mound,Robbinsdale,Wayzata,Shorewood,Dilworth,Thief River Falls,Crookston,East Grand Forks,Waseca,Little Falls,Cloquet,Detroit Lakes,Sauk Rapids,Cambridge,North Branch,Wyoming,Zimmerman,Princeton,Byron,Kasson,Stewartville,Albertville,Delano,Rockford,Waconia".split(",")
def get(url, **p):
    p["f"] = "json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url + "?" + urllib.parse.urlencode(p), headers={"User-Agent": "Mozilla/5.0"}), timeout=25) as r:
            return json.load(r)
    except Exception as e:
        return {"_err": str(e)[:80]}
def in_mn(it):
    e = it.get("extent") or []
    if len(e) != 2: return True
    (x0, y0), (x1, y1) = e
    return -97.6 < (x0 + x1) / 2 < -89.2 and 43.2 < (y0 + y1) / 2 < 49.5 and (x1 - x0) < 6
def search(name, kind):
    q = f'"{name}" (parcel OR parcels OR assessor OR assessing OR CAMA OR property OR "tax parcel") (Minnesota OR MN OR {kind}) (type:"Feature Service" OR type:"Map Service")'
    d = get("https://www.arcgis.com/sharing/rest/search", q=q, num=25)
    return [(name, it["title"], it["url"], it.get("owner")) for it in d.get("results", []) if it.get("url") and in_mn(it)]
def layers(url):
    out = []
    if re.search(r"/\d+$", url): return [url]
    d = get(url)
    for l in (d.get("layers") or []) + (d.get("tables") or []):
        if not l.get("subLayerIds"): out.append(f"{url}/{l['id']}")
    return out[:40]
def check(lurl):
    d = get(lurl)
    names = [f["name"] for f in d.get("fields") or []]
    hits = [n for n in names if SIZE.search(n) and not NOT.search(n)]
    if not hits: return None
    cnt = {}
    for h in hits[:4]:
        cnt[h] = get(lurl + "/query", where=f"{h} > 0", returnCountOnly="true").get("count")
    tot = get(lurl + "/query", where="1=1", returnCountOnly="true").get("count")
    return (lurl, d.get("name"), tot, cnt, [n for n in names if re.search(r"ADDR|PIN|PID|PARCEL|YEAR|YR|VALUE|EMV|STOR", n, re.I)][:25])
items = {}
with cf.ThreadPoolExecutor(8) as ex:
    for res in ex.map(lambda a: search(*a), [(c, "County") for c in COUNTIES] + [(c, "City") for c in CITIES]):
        for name, title, url, owner in res:
            items.setdefault(url, (name, title, owner))
print("ITEMS", len(items))
roots = sorted({re.sub(r"/rest/services/.*", "/rest/services", u) for u in items if "arcgis.com" not in u})
print("SERVERS", roots)
def crawl(root):
    urls = []
    d = get(root)
    for s in d.get("services", []):
        if s["type"] in ("MapServer", "FeatureServer"): urls.append(f"{root}/{s['name']}/{s['type']}")
    for f in (d.get("folders") or [])[:40]:
        for s in get(f"{root}/{f}").get("services", []):
            if s["type"] in ("MapServer", "FeatureServer"): urls.append(f"{root}/{s['name']}/{s['type']}")
    return urls[:150]
svc = set(items)
with cf.ThreadPoolExecutor(8) as ex:
    for us in ex.map(crawl, roots): svc.update(us)
print("SERVICES", len(svc))
lay = set()
with cf.ThreadPoolExecutor(16) as ex:
    for ls in ex.map(layers, sorted(svc)): lay.update(ls)
print("LAYERS", len(lay))
with cf.ThreadPoolExecutor(16) as ex:
    for r in ex.map(check, sorted(lay)):
        if r and any((v or 0) >= 300 for v in r[3].values()):
            print("HIT", json.dumps(r))
