"""Value counts of condition / grade / remodel / neighbourhood-like columns in public county files (one URL per line).
Prints column names and the most common values only: never owner columns, never whole rows."""
import collections, csv, io, re, sqlite3, sys, tempfile, urllib.parse, urllib.request, zipfile

UA = {"User-Agent": "property-tax-checker data robot"}
WANT = re.compile(r"cond|grade|cdu|remod|eff|nbhd|neigh|qual|yr_?rem|view|water", re.I)
HIDE = re.compile(r"own|name|mail|addr|grant|buyer|seller|legal", re.I)


def show(name, header, rows):
    cols = [h for h in header if WANT.search(str(h)) and not HIDE.search(str(h))]
    print(f" table {name}: {len(header)} columns; matched {cols}")
    counts = {c: collections.Counter() for c in cols}
    n = 0
    for r in rows:
        n += 1
        for c in cols:
            counts[c][str(r.get(c, "")).strip()[:20]] += 1
        if n >= 600000:
            break
    print(f"  rows read {n}")
    for c in cols:
        print(f"  {c}: {len(counts[c])} values; top {counts[c].most_common(25)}")


def table_from(name, data):
    low = name.lower()
    if low.endswith(".dbf"):
        import shapefile
        r = shapefile.Reader(dbf=io.BytesIO(data))
        names = [f[0] for f in r.fields[1:]]
        want = [x for x in names if WANT.search(x) and not HIDE.search(x)]
        show(name, names, (rec.as_dict() for rec in r.iterRecords(fields=want)))
    elif low.endswith((".csv", ".txt", ".dat")) or "." not in low.rsplit("/", 1)[-1]:
        t = io.TextIOWrapper(io.BytesIO(data), encoding="latin-1", newline="")
        first = t.readline()
        delim = "\t" if first.count("\t") > first.count(",") else "|" if first.count("|") > first.count(",") else ","
        header = next(csv.reader([first], delimiter=delim))
        show(name, header, csv.DictReader(t, fieldnames=header, delimiter=delim))
    elif low.endswith(".xlsx"):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True)
        ws = wb.worksheets[0]
        it = ws.iter_rows(values_only=True)
        header = [str(h) for h in next(it)]
        show(name, header, (dict(zip(header, row)) for row in it))
    elif low.endswith(".xml"):
        import xml.etree.ElementTree as ET
        rows, header = [], []
        for ev, el in ET.iterparse(io.BytesIO(data)):
            if el.attrib and not len(el):
                d = dict(el.attrib)
            elif len(el) and all(not len(c) for c in el):
                d = {c.tag: (c.text or "") for c in el}
            else:
                continue
            if True:
                if not header:
                    header = list(d)
                rows.append(d)
                if len(el):
                    el.clear()
                if len(rows) >= 600000:
                    break
        show(name, header, rows)
    elif low.endswith((".db", ".sqlite", ".sqlite3")):
        with tempfile.NamedTemporaryFile(suffix=".db") as f:
            f.write(data); f.flush()
            con = sqlite3.connect(f.name)
            for (tb,) in con.execute("select name from sqlite_master where type='table'"):
                if not re.search(r"dwell|resid|build", tb, re.I):
                    continue
                cur = con.execute(f'select * from "{tb}" limit 600000')
                header = [c[0] for c in cur.description]
                show(tb, header, (dict(zip(header, r)) for r in cur))


def walk(name, data, only):
    if zipfile.is_zipfile(io.BytesIO(data)) and not name.lower().endswith(".xlsx"):
        z = zipfile.ZipFile(io.BytesIO(data))
        for info in z.infolist():
            if only and not re.search(only, info.filename, re.I):
                continue
            if info.is_dir() or info.file_size > 2.5e9:
                print(" skipped", info.filename, info.file_size)
                continue
            walk(info.filename, z.read(info), "")
    else:
        try:
            table_from(name, data)
        except Exception as e:
            print(f" {name}: FAILED {e!r}"[:300])


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=3600) as r:
        return r.read()


for line in open(sys.argv[1]):
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    mode, _, rest = line.partition(" ")
    if mode in ("LIST", "ZIP", "SQL"):
        print("=====", line[:200])
        try:
            if mode == "LIST":  # links on a page (folder listings)
                page = fetch(rest).decode("latin-1")
                links = [urllib.parse.urljoin(rest, h) for h in re.findall(r'href="([^"]+)"', page, re.I)]
                for h in links[-40:]:
                    print(" ", urllib.parse.unquote(h))
                folders = sorted(u for u in links if "Appraisal" in urllib.parse.unquote(u))
                if folders:  # Franklin: the newest appraisal folder, and the members of its tab-delimited zip
                    inner = [urllib.parse.urljoin(folders[-1], h) for h in
                             re.findall(r'href="([^"]+)"', fetch(folders[-1]).decode("latin-1"), re.I)]
                    print(" newest folder:", [urllib.parse.unquote(u) for u in inner[-15:]])
                    tab = [u for u in inner if u.lower().endswith("tab-delimited.zip")]
                    if tab:
                        for i in zipfile.ZipFile(io.BytesIO(fetch(tab[0]))).infolist()[:80]:
                            print("   ", i.filename, i.file_size)
            elif mode == "ZIP":  # member names and sizes
                z = zipfile.ZipFile(io.BytesIO(fetch(rest)))
                for i in z.infolist()[:80]:
                    print(" ", i.filename, i.file_size)
            else:  # SQL <zip url> <query>: a zipped SQLite database
                url, _, query = rest.partition(" ")
                with tempfile.TemporaryDirectory() as d:
                    zp = d + "/x.zip"
                    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=3600) as r, open(zp, "wb") as f:
                        while chunk := r.read(1 << 20):
                            f.write(chunk)
                    z = zipfile.ZipFile(zp)
                    path = z.extract(next(n for n in z.namelist() if n.lower().endswith(".db")), d)
                    con = sqlite3.connect(path)
                    for q in query.split(";"):
                        if q.strip():
                            print(" ", q.strip()[:120])
                            for row in con.execute(q).fetchmany(40):
                                print("   ", row)
        except Exception as e:
            print(" FAILED", repr(e)[:300])
        sys.stdout.flush()
        continue
    url, _, only = line.partition(" ")
    print("=====", url, only)
    try:
        if url.endswith("/"):  # a folder listing: take the newest link whose name matches the pattern
            page = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read().decode("latin-1")
            links = sorted(re.findall(r'HREF="([^"]*' + only.split("|")[0] + ')"', page, re.I))
            url, only = urllib.parse.urljoin(url, links[-1]), ""
            print(" newest:", url)
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=1800) as r:
            data = r.read()
        walk(url.split("?")[0], data, only)
    except Exception as e:
        print(" FAILED", repr(e)[:300])
    sys.stdout.flush()
