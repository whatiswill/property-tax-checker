"""Column names and a few rows of each public file listed (one URL per line). Owner-like columns are hidden."""
import csv, io, json, re, sys, tempfile, urllib.request, zipfile

UA = {"User-Agent": "property-tax-checker data robot"}
HIDE = re.compile(r"own|grant|mail|name|buyer|seller|payer|from$|to$|contact|attention|careof|deeded|lender|legal|sub", re.I)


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
        for info in z.infolist()[:40]:
            print(" in zip:", info.filename, info.file_size)
            if info.filename.lower().endswith((".csv", ".txt", ".xlsx")) and info.file_size < 600e6:
                with z.open(info) as inner:
                    one(info.filename, io.BytesIO(inner.read()) if info.filename.lower().endswith(".xlsx") else inner)
            elif info.filename.lower().endswith(".dbf"):
                import shapefile
                r = shapefile.Reader(dbf=io.BytesIO(z.read(info)))
                names = [f[0] for f in r.fields[1:]]
                print("  rows:", len(r))
                show(names, [list(r.record(i)) for i in range(min(3, len(r)))])
    else:
        body = fh.read(3000)
        print("  first bytes:", body[:1500])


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


for url in open(sys.argv[1]).read().split():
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
            one(url.split("?")[0], tmp)
    except Exception as e:
        print(" FAILED", repr(e)[:300])
    sys.stdout.flush()
