"""Column names and a few rows of each public file listed (one URL per line). Owner-like columns are hidden."""
import csv, io, json, re, sys, tempfile, urllib.request, zipfile

UA = {"User-Agent": "property-tax-checker data robot"}
HIDE = re.compile(r"own|grant|mail|maddr|addressline|name|buyer|seller|payer|from$|to$|contact|attention|careof|deeded|lender|legal|sub", re.I)


def show(header, rows):
    print("  columns:", " | ".join(str(h) for h in header))
    for r in rows:
        print("  row:", json.dumps({str(h): ("(hidden)" if HIDE.search(str(h)) else v) for h, v in zip(header, r)}, default=str)[:2500])


def xlsx(fh):
    import openpyxl
    wb = openpyxl.load_workbook(fh, read_only=True)
    for ws in wb.worksheets[:3]:
        print(" sheet", ws.title, ws.max_row, "rows")
        it = ws.iter_rows(values_only=True)
        header = next(it, None)
        if header:
            show(header, [next(it, ()) for _ in range(3)])


def text(fh, name):
    t = io.TextIOWrapper(fh, encoding="latin-1", newline="")
    first = t.readline()
    delim = "\t" if first.count("\t") > first.count(",") else "|" if first.count("|") > first.count(",") else ","
    rows = [next(csv.reader([first], delimiter=delim))]
    rd = csv.reader(t, delimiter=delim)
    for _ in range(3):
        rows.append(next(rd, []))
    show(rows[0], rows[1:])
    print("  more rows:", sum(1 for _ in t))


def one(name, fh):
    low = name.lower()
    if low.endswith(".xlsx"):
        xlsx(fh)
    elif low.endswith((".csv", ".txt", ".tab")):
        text(fh, name)
    elif low.endswith(".zip"):
        z = zipfile.ZipFile(fh)
        for info in z.infolist()[:6]:
            print(" in zip:", info.filename, info.file_size)
            if info.filename.lower().endswith((".csv", ".txt", ".xlsx")) and info.file_size < 600e6:
                with z.open(info) as inner:
                    one(info.filename, io.BytesIO(inner.read()) if info.filename.lower().endswith(".xlsx") else inner)
            elif info.filename.lower().endswith((".sqlite", ".db", ".sqlite3")) and info.file_size < 9e9:
                import os, sqlite3
                with tempfile.TemporaryDirectory() as d:
                    path = z.extract(info, d)
                    con = sqlite3.connect(path)
                    for (table,) in con.execute("select name from sqlite_master where type='table' order by name").fetchall()[:120]:
                        cur = con.execute(f'select * from "{table}" limit 1')
                        names = [c[0] for c in cur.description]
                        print("  table:", table, "|", " | ".join(names)[:1500])
                        if re.search(r"dwell|sale|parcel$|address|value", table, re.I):
                            show(names, cur.fetchall())
                    con.close()
            elif info.filename.lower().endswith(".xml"):
                with z.open(info) as inner:
                    head = inner.read(200000).decode("utf-8", "replace")
                tags = []
                for t in re.findall(r"<([A-Za-z_][\w.-]*)", head):
                    if t not in tags:
                        tags.append(t)
                if "Manufactured" in info.filename or "OilGas" in info.filename:
                    continue
                print("  xml tags:", " | ".join(tags)[:3000])
                if re.search(r"^Parcel( Dwelling| Location| Value| Appraisal| Characteristic)?\.xml$|district|subdivision|township|school", info.filename, re.I) and len(tags) > 1:
                    import xml.etree.ElementTree as ET
                    n = 0
                    with z.open(info) as inner:
                        for _, el in ET.iterparse(inner, events=("end",)):
                            if el.tag.split("}")[-1] != tags[1] or (not len(el) and not el.attrib):
                                continue
                            n += 1
                            if n in (1, 2, 3, 3001, 3002, 3003):
                                got = dict(el.attrib)
                                got.update({c.tag.split("}")[-1]: c.text for c in el})
                                show(list(got), [list(got.values())])
                            el.clear()
                            if n > 3003:
                                break
            elif info.filename.lower().endswith(".dbf"):
                import shapefile
                r = shapefile.Reader(dbf=io.BytesIO(z.read(info)))
                names = [f[0] for f in r.fields[1:]]
                print("  rows:", len(r))
                show(names, [list(r.record(i)) for i in range(min(3, len(r)))])
    elif low.endswith(".pdf"):
        from pypdf import PdfReader
        for page in PdfReader(io.BytesIO(fh.read())).pages[:12]:
            print(page.extract_text())
            print("  ---- page break")
    else:
        body = fh.read(3_000_000)
        if b"<a " in body.lower() or b"<html" in body[:2000].lower():
            page = body.decode("latin-1")
            title = re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
            print("  page:", " ".join(title.group(1).split())[:150] if title else "")
            for hit in sorted(set(re.findall(r"[\w:/.?=%&-]*(?:\.zip|api/Document|api/Media\?p=Documents)[\w:/.?=%&-]*", page)))[:40]:
                print("  file mention:", hit[:300])
            for src in sorted(set(re.findall(r"<script[^>]+src=[\"']([^\"']+)", page)))[:30]:
                print("  script:", src[:200])
            for m in re.finditer(r"Public Records|GIS \(Excel|XML\)", page):
                print("  around:", " ".join(page[max(0, m.start() - 500):m.start() + 300].split())[:900])
            seen = set()
            for href, label in re.findall(r"<a\b[^>]*?href=[\"']([^\"'#]+)[\"'][^>]*>(.*?)</a>", page, re.I | re.S):
                if href not in seen and len(seen) < 250:
                    seen.add(href)
                    print("  link:", href[:200], "|", " ".join(re.sub(r"<[^>]+>", " ", label).split())[:80])
        else:
            print("  first bytes:", body[:1500])
            found = sorted(set(re.findall(rb"https?://[^\"'\\ <>]+(?:FeatureServer|MapServer)(?:/\d+)?", body)))
            for u in found[:80]:
                print("  service:", u.decode("latin-1"))
            for i in sorted(set(re.findall(rb'"itemId"\s*:\s*"([0-9a-f]{32})"', body)))[:60]:
                print("  item:", i.decode())


def layer(url):
    """A public ArcGIS layer: every field name, the row count, and two rows with owner-like fields hidden."""
    import urllib.parse

    def get(u, params):
        with urllib.request.urlopen(urllib.request.Request(u + "?" + urllib.parse.urlencode(params), headers=UA), timeout=120) as r:
            return json.load(r)
    meta = get(url, {"f": "json"})
    names = [f["name"] for f in meta.get("fields") or []]
    print(" name:", meta.get("name"), "| max rows per page:", meta.get("maxRecordCount"))
    print(" rows:", get(url + "/query", {"where": "1=1", "returnCountOnly": "true", "f": "json"}).get("count"))
    feats = get(url + "/query", {"where": "1=1", "outFields": "*", "returnGeometry": "false",
                                 "resultRecordCount": 2, "resultOffset": 5000, "f": "json"}).get("features") or []
    show(names, [[f["attributes"].get(n) for n in names] for f in feats])


STATE = "https://services2.arcgis.com/MlJ0G8iWUyC7jAmu/arcgis/rest/services/OhioStatewidePacels_full_view/FeatureServer/0/query"


def county_sites():
    """For every Ohio county in the state parcel layer: its auditor's site, and whether that site posts the
    standard full-data downloads some auditor sites share (same file layout in each county)."""
    import urllib.parse

    def get(params):
        with urllib.request.urlopen(urllib.request.Request(STATE + "?" + urllib.parse.urlencode(params), headers=UA), timeout=180) as r:
            return json.load(r)
    names = [f["attributes"]["County"] for f in get({"where": "1=1", "outFields": "County", "returnDistinctValues": "true",
                                                     "returnGeometry": "false", "f": "json"}).get("features", [])]
    for name in sorted(n for n in names if n):
        try:
            n = get({"where": f"County = '{name}'", "returnCountOnly": "true", "f": "json"}).get("count")
            f = get({"where": f"County = '{name}' AND CAMADataSite IS NOT NULL", "outFields": "CAMADataSite",
                     "returnGeometry": "false", "resultRecordCount": 1, "f": "json"}).get("features") or []
            site = f[0]["attributes"]["CAMADataSite"] if f else ""
            host = urllib.parse.urlsplit(site).netloc
            found = ""
            if host:
                try:
                    req = urllib.request.Request(f"https://{host}/api/Document/GISExtract.zip", headers={**UA, "Range": "bytes=0-3"})
                    with urllib.request.urlopen(req, timeout=40) as r:
                        found = f"downloads {r.status} {r.headers.get('content-type')} {r.read(4)[:2]!r}"
                except Exception as e:
                    found = "no downloads: " + repr(e)[:60]
            print(f" {name} | parcels {n} | {host} | {found}")
        except Exception as e:
            print(f" {name} | FAILED {repr(e)[:120]}")
        sys.stdout.flush()


def auditor_contacts():
    """The public directory of Ohio county auditors: each office's listed email, phone and site (from its contact card)."""
    def get(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
            return r.read().decode("utf-8", "replace")
    slugs = []
    for pg in range(1, 8):
        try:
            page = get(f"https://caao.org/auditors-directory/pg/{pg}/")
        except Exception as e:
            print(" page", pg, "FAILED", repr(e)[:80])
            continue
        for sl in re.findall(r"auditors-directory/name/([a-z-]+)/", page):
            if sl not in slugs:
                slugs.append(sl)
    for sl in slugs:
        try:
            card = get(f"https://caao.org/auditors-directory/name/{sl}/vcard/").replace("\n ", "")
            keep = [ln.strip() for ln in card.splitlines() if re.match(r"(EMAIL|TEL|URL|TITLE|ORG)", ln)]
            print(f" {sl} | " + " | ".join(keep)[:500])
        except Exception as e:
            print(f" {sl} | FAILED {repr(e)[:80]}")
        sys.stdout.flush()


def richland_layout():
    """Richland County posts fixed-width files with a layout sheet: print the columns of the tables a home needs,
    and the size of each data file (first line only, owner-like columns hidden)."""
    def get(u, n=None):
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r:
            return r.read(n) if n else r.read()
    rows = list(csv.reader(io.StringIO(get("https://docs.google.com/spreadsheets/d/1SRP64yOHPq3Eq6Pg0LzjigazAn_SiiUAIByx08ksfAQ/export?format=csv").decode("utf-8", "replace"))))
    layout = {}
    for r in rows:
        if len(r) > 4 and r[1] and r[3].strip().isdigit() and r[4].strip().isdigit():
            layout.setdefault(r[1].strip(), []).append((r[2].strip(), int(r[3]), int(r[4])))
    print(" tables:", " ".join(sorted(layout)))
    files = {"PARDAT": "1bXKT_R_P2PaifswzoEvzJoq3SJeTFhcA", "DWELL": "1Sgfn0gK6mojFoa-TQOD9f75N7LkqvSgb",
             "APRVAL": "1r2UzzleAj-tLKTWkoGm6dDCoEzMkoJyF", "SALES": "1-XTyNZKYd9C9c2Yj2dzMrkJqhOwZcF95",
             "ASMT": "19zORww066KPH0jETYQQRbxzS-nzPjgSn"}
    for table, fid in files.items():
        cols = layout.get(table, [])
        print(" table", table, ":", " | ".join(f"{c}@{a}+{n}" for c, a, n in cols)[:4000])
        try:
            body = get(f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t", 20000)
            lines = body.decode("latin-1").splitlines()[:3]
            print("  first bytes kind:", repr(body[:15]), "line lengths:", [len(x) for x in lines])
            if table in ("PARDAT", "DWELL"):
                cols = layout.get("DWELDAT" if table == "DWELL" else table, [])
                print("  columns:", " | ".join(f"{c}@{a}+{n}" for c, a, n in cols)[:6000])
                for ln in lines[:3]:
                    print("  raw:", repr(ln[0:40] + " ... " + ln[60:340]) if table == "PARDAT" else repr(ln[:900]))
            for ln in lines[1:3] or lines[:1]:
                show([c for c, _, _ in cols], [[ln[a - 1:a - 1 + n].strip() for _, a, n in cols]])
        except Exception as e:
            print("  FAILED", repr(e)[:200])


for url in open(sys.argv[1]).read().split():
    if url == "richland-layout":
        richland_layout()
        continue
    if url == "ohio-auditor-contacts":
        auditor_contacts()
        continue
    if url == "ohio-county-sites":
        county_sites()
        continue
    if not url.startswith("http"):
        continue
    print("\n=====", url)
    if re.search(r"/(FeatureServer|MapServer)/\d+$", url):
        try:
            layer(url)
        except Exception as e:
            print(" FAILED", repr(e)[:300])
        continue
    try:
        with tempfile.TemporaryFile() as tmp:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=900) as r:
                print(" status", r.status, r.headers.get("content-type"), r.headers.get("content-length"))
                while chunk := r.read(1 << 20):
                    tmp.write(chunk)
            tmp.seek(0)
            one(url if url.lower().endswith((".zip", ".xlsx", ".csv", ".pdf")) else url.split("?")[0], tmp)
    except Exception as e:
        print(" FAILED", repr(e)[:300])
    sys.stdout.flush()
