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


STREET = re.compile(r"\b\d{1,6} +[A-Z0-9][A-Z0-9 .]{1,30}? (ST|AVE|RD|DR|LN|WAY|CT|BLVD|PL|CIR|TRL|HWY)\b")


def text(fh, name):
    t = io.TextIOWrapper(fh, encoding="latin-1", newline="")
    first = t.readline()
    counts = {d: first.count(d) for d in ("\t", "|", "~", ",")}
    delim = max(counts, key=counts.get)
    if counts[delim] == 0:   # fixed width: never print raw lines (names sit inside them); counts only
        lens, street, n = {}, 0, 0
        for line in [first, *t]:
            n += 1
            lens[len(line.rstrip("\r\n"))] = lens.get(len(line.rstrip("\r\n")), 0) + 1
            street += bool(STREET.search(line.upper()))
        print(f"  fixed-width text: {n} lines, commonest lengths {sorted(lens.items(), key=lambda kv: -kv[1])[:3]}, "
              f"{street} lines ({street / max(n, 1):.0%}) hold a street address pattern")
        return
    rows = [next(csv.reader([first], delimiter=delim))]
    rd = csv.reader(t, delimiter=delim)
    for _ in range(3):
        rows.append(next(rd, []))
    show(rows[0], rows[1:])
    header, filled, n = rows[0], [0] * len(rows[0]), 0
    for r in [*rows[1:], *rd]:
        n += 1
        for i, v in enumerate(r[:len(header)]):
            filled[i] += bool(v.strip())
    print(f"  rows: {n}; filled share per column: " + ", ".join(
        f"{h}={f / max(n, 1):.0%}" for h, f in zip(header, filled)))


def one(name, fh):
    low = name.lower()
    if low.endswith(".xlsx") and "layout" in low:
        import openpyxl
        for ws in openpyxl.load_workbook(fh, read_only=True).worksheets:
            print(" sheet", ws.title)
            for row in ws.iter_rows(values_only=True):
                if any(c is not None for c in row):
                    print("  |", " | ".join("" if c is None else str(c) for c in row)[:300])
    elif low.endswith(".xlsx"):
        xlsx(fh)
    elif low.endswith(".xls"):
        import xlrd
        data = fh.read()
        try:
            wb = xlrd.open_workbook(file_contents=data)
            for ws in wb.sheets()[:3]:
                print(" sheet", ws.name, ws.nrows, "rows")
                for i in range(min(ws.nrows, 12)):
                    print("  r%d:" % i, " | ".join(str(v) for v in ws.row_values(i))[:1500])
        except Exception as e:  # some ".xls" files are HTML or text tables
            print(" xls FAILED", repr(e)[:200], "first bytes", data[:600])
    elif low.endswith((".csv", ".txt", ".tab")):
        text(fh, name)
    elif low.endswith(".zip"):
        z = zipfile.ZipFile(fh)
        for info in z.infolist()[:40]:
            print(" in zip:", info.filename, info.file_size)
            if info.filename.lower().endswith(".zip") and info.file_size < 300e6:  # a zip inside the zip
                one(info.filename, io.BytesIO(z.read(info)))
            elif info.filename.lower().endswith((".csv", ".txt", ".tab", ".xlsx")) and info.file_size < 600e6:
                with z.open(info) as inner:
                    one(info.filename, io.BytesIO(inner.read()) if info.filename.lower().endswith(".xlsx") else inner)
            elif info.filename.lower().endswith((".accdb", ".mdb")) and info.file_size < 4e9:
                import subprocess
                with tempfile.TemporaryDirectory() as d:
                    path = z.extract(info, d)
                    tables = subprocess.run(["mdb-tables", "-1", path], capture_output=True, text=True).stdout.split("\n")
                    for t in [t for t in tables if t.strip()][:30]:
                        print(" table:", t)
                        out = subprocess.run(["mdb-export", path, t], capture_output=True).stdout
                        text(io.BytesIO(out), t)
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
                print("  xml tags:", " | ".join(tags)[:3000])
            elif info.filename.lower().endswith(".dbf"):
                import shapefile
                r = shapefile.Reader(dbf=io.BytesIO(z.read(info)))
                names = [f[0] for f in r.fields[1:]]
                print("  rows:", len(r))
                show(names, [list(r.record(i)) for i in range(min(3, len(r)))])
    elif low.endswith(".pdf"):
        from pypdf import PdfReader
        for page in PdfReader(io.BytesIO(fh.read())).pages[:80]:
            print(page.extract_text())
            print("  ---- page break")
    else:
        body = fh.read(3_000_000)
        if body.startswith(b"<?xml") and b"<feed" in body[:500]:  # a SharePoint folder listing
            for name, size in re.findall(rb"<d:Name>([^<]*)</d:Name>.*?(?:<d:Length[^>]*>(\d+)<|</m:properties>)", body, re.S):
                print("  entry:", name.decode("latin-1"), size.decode() if size else "")
            for u in re.findall(rb"<d:ServerRelativeUrl>([^<]*)<", body)[:400]:
                print("  path:", u.decode("latin-1"))
        elif body[:1] == b"{" and b'"url"' in body[:200000] and b'"typeKeywords"' in body:  # an ArcGIS item
            d = json.loads(body)
            print("  item:", d.get("title"), "|", d.get("type"), "|", d.get("url"), "| modified", d.get("modified"))
            print("  about:", re.sub(r"<[^>]+>", " ", str(d.get("description") or ""))[:1500])
        elif b"<a " in body.lower() or b"<html" in body[:2000].lower():
            page = body.decode("latin-1")
            title = re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
            print("  page:", " ".join(title.group(1).split())[:150] if title else "")
            seen = set()
            for href, label in re.findall(r"<a\b[^>]*?href=[\"']([^\"'#]+)[\"'][^>]*>(.*?)</a>", page, re.I | re.S):
                if href not in seen and len(seen) < 250:
                    seen.add(href)
                    print("  link:", href[:200], "|", " ".join(re.sub(r"<[^>]+>", " ", label).split())[:80])
        else:
            print("  first bytes:", body[:6000])
            try:  # an ArcGIS services directory: list the services and layers a parcel search would want
                d = json.loads(body)
                print("  parcel-like services:", [f"{x.get('name')}/{x.get('type')}" for x in d.get("services", [])
                                                 if re.search(r"parcel|tax|assess|open|cama|property", x.get("name", ""), re.I)])
                print("  layers:", [(x.get("id"), x.get("name")) for x in d.get("layers", []) + d.get("tables", [])])
            except ValueError:
                pass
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
    print("  fields:", " | ".join(names))
    print(" rows:", get(url + "/query", {"where": "1=1", "returnCountOnly": "true", "f": "json"}).get("count"))
    feats = get(url + "/query", {"where": "1=1", "outFields": "*", "returnGeometry": "false",
                                 "resultRecordCount": 2, "f": "json"}).get("features") or []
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
            for ln in lines[1:3] or lines[:1]:
                show([c for c, _, _ in cols], [[ln[a - 1:a - 1 + n].strip() for _, a, n in cols]])
        except Exception as e:
            print("  FAILED", repr(e)[:200])


def xlsx_dump(url):
    """Every row of every sheet of each spreadsheet in a zip (file layouts), pipe-joined."""
    import openpyxl
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    for n in z.namelist():
        if n.lower().endswith(".xlsx"):
            wb = openpyxl.load_workbook(io.BytesIO(z.read(n)), read_only=True)
            for ws in wb.worksheets:
                print(" sheet", ws.title)
                for row in ws.iter_rows(values_only=True):
                    if any(c is not None for c in row):
                        print("  |", " | ".join("" if c is None else str(c) for c in row)[:300])


def montgomery_sample():
    """Headerless tables in Montgomery's monthly zip: field counts and a few rows of the non-owner tables."""
    with tempfile.TemporaryFile() as tmp:
        with urllib.request.urlopen(urllib.request.Request("https://go.mcohio.org/applications/treasurer/search/data/Cama/Cama_Files_20261130.zip", headers=UA), timeout=900) as r:
            while chunk := r.read(1 << 20):
                tmp.write(chunk)
        tmp.seek(0)
        z = zipfile.ZipFile(tmp)
        for want in ("pardat", "aprval", "dwell", "sales", "legdat"):
            name = next(n for n in z.namelist() if n.lower().replace("\\", "/").rsplit("/", 1)[-1] == want + ".csv")
            with z.open(name) as f:
                t = io.TextIOWrapper(f, encoding="latin-1", newline="")
                lines = [t.readline() for _ in range(4000)]
            print(" table", want, "first line repr:", repr(lines[0][:60]))
            from collections import Counter
            for sep in (",", "|", "\t"):
                print("  sep", repr(sep), Counter(len(next(csv.reader([ln], delimiter=sep))) for ln in lines if ln).most_common(3))
            sep = max(",|\t", key=lines[0].count)
            rows = [next(csv.reader([ln], delimiter=sep)) for ln in lines if ln.strip()]
            if want == "dwell":
                pick = [r for r in rows if len(r) > 100 and r[30] != r[48]][:8]
                for r in pick:
                    print("  dwell:", json.dumps({i: v for i, v in enumerate(r) if v.strip() and (i < 60 or 90 <= i <= 112)}))
            elif want == "aprval":
                for r in [r for r in rows if len(r) > 8 and r[7].strip() not in ("", "0")][:6]:
                    print("  aprval:", json.dumps(dict(enumerate(r[:12]))))
                from collections import Counter as C
                print("  aprval years:", C(r[2] for r in rows if len(r) > 2).most_common(5))
            elif want == "sales":
                for r in [r for r in rows if len(r) > 23 and r[13].strip().isdigit() and int(r[13]) > 1000][:8]:
                    print("  sales:", json.dumps({i: r[i] for i in (0, 12, 13, 14, 15, 17, 19, 21, 22, 23)}))
            elif want == "pardat":
                from collections import Counter as C
                print("  pardat years:", C(r[2] for r in rows if len(r) > 2).most_common(5), "luc", C(r[23] for r in rows if len(r) > 23).most_common(8))
                for r in rows[1000:1003]:
                    print("  pardat:", json.dumps({i: r[i] for i in (0, 2, 9, 10, 11, 12, 13, 15, 19, 22, 23)}))

for url in open(sys.argv[1]).read().split():
    if url == "montgomery-sample":
        montgomery_sample()
        continue
    if url.startswith("xlsxdump:"):
        xlsx_dump(url[9:])
        continue
    if url == "richland-layout":
        richland_layout()
        continue
    if url == "ohio-auditor-contacts":
        auditor_contacts()
        continue
    if url == "value-years":
        import subprocess
        sys.stdout.flush()
        subprocess.run([sys.executable, ".github/scripts/value_years.py", *[a for a in open(sys.argv[1]).read().split() if a.startswith("only:")]])
        continue
    if url == "ct-survey":
        import subprocess
        sys.stdout.flush()
        subprocess.run([sys.executable, ".github/scripts/ct_survey.py"])
        continue
    if url == "ohio-county-sites":
        county_sites()
        continue
    if not url.startswith("http"):
        continue
    print("\n=====", url)
    if "sharing/rest/search" in url:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                for it in json.load(r).get("results", []):
                    print(" ", it.get("title"), "|", it.get("type"), "|", it.get("url"), "|", it.get("owner"))
        except Exception as e:
            print(" FAILED", repr(e)[:300])
        continue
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
