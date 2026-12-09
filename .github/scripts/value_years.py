"""Which tax year are each county's live values? Prints every year-like column of each source and how many
rows carry each year, so the site can label values honestly. No owner columns are read.
Run in GitHub Actions (county servers refuse cloud sessions): peek token "value-years"."""
import csv, io, json, re, sys, urllib.parse
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import fetch_parcels as fp  # noqa: E402

YEARISH = re.compile(r"yr|year|tax|date|val|cert|roll|asmt|assess|reapp|mkt|appr", re.I)
HIDE = re.compile(r"own|grant|mail|maddr|addressline|name|buyer|seller|payer|contact|careof|deeded|lender|legal", re.I)


def say(*a):
    print(*a)
    sys.stdout.flush()


def stats(url, field, where="1=1"):
    """Row count per distinct value of one field, from a public ArcGIS layer."""
    q = {"where": where, "groupByFieldsForStatistics": field, "f": "json", "returnGeometry": "false",
         "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": field, "outStatisticFieldName": "n"}])}
    try:
        feats = fp.get_json(url + "/query", q, tries=2).get("features", [])
        return sorted(((f["attributes"].get(field), f["attributes"].get("n")) for f in feats), key=lambda t: -(t[1] or 0))[:12]
    except Exception as e:
        return f"FAILED {repr(e)[:120]}"


def layer(name, url, where="1=1"):
    say(f"\n===== {name}: {url}")
    try:
        meta = fp.get_json(url, {"f": "json"})
    except Exception as e:
        say(" FAILED", repr(e)[:200])
        return
    fields = [f["name"] for f in meta.get("fields") or []]
    say(" layer:", meta.get("name"), "| edited:", (meta.get("editingInfo") or {}).get("lastEditDate"))
    say(" description:", " ".join(re.sub(r"<[^>]+>", " ", str(meta.get("description") or "")).split())[:400])
    for f in fields:
        if YEARISH.search(f) and not HIDE.search(f) and not re.search(r"date", f, re.I):
            say(f"  {f}:", stats(url, f, where))
    say(" all fields:", " | ".join(fields)[:3000])


def csv_years(name, z, member, top=8):
    say(f"\n----- {name}: {member}")
    real = next(n for n in z.namelist() if n.lower() == member.lower())
    with z.open(real) as raw:
        rd = csv.reader(io.TextIOWrapper(raw, encoding="latin-1", newline=""))
        header = [h.strip() for h in next(rd)]
        say(" columns:", " | ".join(header)[:3000])
        cols = [(i, h) for i, h in enumerate(header) if YEARISH.search(h) and not HIDE.search(h)
                and re.search(r"yr|year|roll|cert|reapp", h, re.I)]
        counts = {h: Counter() for _, h in cols}
        for row in rd:
            for i, h in cols:
                counts[h][row[i].strip() if i < len(row) else ""] += 1
        for h, c in counts.items():
            say(f"  {h}:", c.most_common(top))


def summit_dates():
    """When did each Summit value last change? If none changed after the 2026 reappraisal was certified,
    the file's tax year 2027 rows still hold the tax year 2026 values."""
    say("\n===== Summit OH value change dates")
    z = fp.open_zip(fp.SUMMIT_OH + "SC704_APRVAL_7.zip")
    real = next(n for n in z.namelist() if n.lower() == "sc704_aprval.csv")
    with z.open(real) as raw:
        rd = csv.reader(io.TextIOWrapper(raw, encoding="latin-1", newline=""))
        header = [h.strip() for h in next(rd)]
        say(" columns:", " | ".join(header))
        rows = list(rd)
    say(" first row:", dict(zip(header, rows[0])))
    for i, h in enumerate(header):
        if re.search(r"date|dt|chg|reas|why|flag|mkt|cert|yr", h, re.I) and not HIDE.search(h):
            c = Counter()
            for r in rows:
                v = r[i].strip() if i < len(r) else ""
                m = re.match(r"(\d{1,2})-([A-Z]{3})-(\d{2,4})$", v.upper())
                c[f"{m.group(3)}-{m.group(2)}" if m else v[:12]] += 1
            say(f"  {h}:", c.most_common(25))


def summit():
    say("\n===== Summit OH (downloads)")
    z = fp.open_zip(fp.SUMMIT_OH + "SC704_APRVAL_7.zip")
    rows = list(fp.zip_csv(z, "SC704_APRVAL.CSV", ["PARCEL", "TAXYR", "SEQ", "APRLAND", "APRBLDG"]))
    say(" APRVAL TAXYR:", Counter(r["TAXYR"] for r in rows).most_common(10))
    by = {}
    for r in rows:
        y = fp.dollars(r["TAXYR"])
        rank = (fp.dollars(r["SEQ"]),)
        v = fp.dollars(r["APRLAND"]) + fp.dollars(r["APRBLDG"])
        cur = by.setdefault(r["PARCEL"], {})
        if y not in cur or rank >= cur[y][0]:
            cur[y] = (rank, v)
    years = sorted({y for d in by.values() for y in d})
    for a, b in zip(years, years[1:]):
        both = [(d[a][1], d[b][1]) for d in by.values() if a in d and b in d and d[a][1] > 0]
        same = sum(1 for x, y in both if x == y)
        ratios = sorted(y / x for x, y in both)
        mid = ratios[len(ratios) // 2] if ratios else None
        say(f"  {a}->{b}: parcels with both {len(both)}, unchanged {same}, median ratio {mid}")
    for m in ("SC705_PARDAT_7.zip",):
        try:
            csv_years("Summit", fp.open_zip(fp.SUMMIT_OH + m), m.replace("_7.zip", ".CSV"))
        except Exception as e:
            say(" FAILED", m, repr(e)[:200])


def stark():
    say("\n===== Stark OH (download)")
    z = fp.open_zip(fp.STARK_OH)
    say(" files:", [(i.filename, i.date_time) for i in z.infolist()][:30])
    csv_years("Stark", z, "SC_EXP_BASE.csv")


def franklin():
    import shapefile
    import tempfile
    import urllib.request
    import zipfile
    say("\n===== Franklin OH (nightly shapefile)")
    html = urllib.request.urlopen(urllib.request.Request(fp.FRANKLIN_OH, headers=fp.UA), timeout=120).read().decode("utf8", "replace")
    name = sorted(re.findall(r'HREF="[^"]*/(\d{8}_Parcel_Polygons\.zip)"', html, re.I))[-1]
    say(" file:", name)
    for other in sorted(set(re.findall(r'HREF="[^"]*/([^"/]+\.(?:zip|xlsx|csv|txt|pdf))"', html, re.I)))[:40]:
        say("  listed:", other)
    with tempfile.TemporaryFile() as tmp:
        with urllib.request.urlopen(urllib.request.Request(fp.FRANKLIN_OH + name, headers=fp.UA), timeout=1800) as r:
            while chunk := r.read(1 << 20):
                tmp.write(chunk)
        tmp.seek(0)
        z = zipfile.ZipFile(tmp)
        dbf = next(n for n in z.namelist() if n.lower().endswith(".dbf"))
        rd = shapefile.Reader(dbf=io.BytesIO(z.read(dbf)))
        names = [f[0] for f in rd.fields[1:]]
        say(" fields:", " | ".join(names))
        look = [n for n in names if YEARISH.search(n) and not HIDE.search(n) and not re.search(r"date", n, re.I)]
        counts = {n: Counter() for n in look}
        homes = 0
        for rec in rd.iterRecords(fields=look + ["CLASSCD"]):
            d = rec.as_dict()
            if str(d.get("CLASSCD") or "").strip() not in ("510", "511", "512", "550"):
                continue
            homes += 1
            for n in look:
                v = d.get(n)
                counts[n][v if not isinstance(v, (int, float)) or abs(v) < 3000 else "(number)"] += 1
        say(" homes:", homes)
        for n, c in counts.items():
            say(f"  {n}:", c.most_common(8))


def minnesota():
    """Per county in the state's open parcel file: how many parcels carry each assessment year (mkt_year) and each
    pay year (tax_year), and the newest edit date. Also the regional metro parcel file, which may be fresher."""
    url = fp.SERVICE
    say("\n===== Minnesota state parcels:", url)
    meta = fp.get_json(url, {"f": "json"})
    names = {x["name"].upper(): x["name"] for x in meta.get("fields", [])}
    co = names["CO_NAME"]
    for county in fp.counties(url, co):
        where = f"{co} = '{county}' AND {names['EMV_TOTAL']} > 0"
        say(f"  {county}: mkt_year {stats(url, names['MKT_YEAR'], where)} | tax_year {stats(url, names['TAX_YEAR'], where)}")
        for d in ("EDIT_DATE", "EXP_DATE"):
            if d in names:
                q = {"where": where, "f": "json", "returnGeometry": "false", "outStatistics": json.dumps(
                    [{"statisticType": "max", "onStatisticField": names[d], "outStatisticFieldName": "m"}])}
                try:
                    say(f"    newest {d}:", fp.get_json(url + "/query", q, tries=2)["features"][0]["attributes"])
                except Exception as e:
                    say(f"    {d} FAILED", repr(e)[:100])
    base = "https://enterprise.gisdata.mn.gov/aghost/rest/services"
    for other in (base + "/us_mn_state_metrogis/plan_regional_parcels/MapServer", base + "/us_mn_state_metrogis", base):
        say("\n-----", other)
        try:
            d = fp.get_json(other, {"f": "json"})
            say("  folders:", d.get("folders"), "| services:", [x.get("name") for x in d.get("services", []) if "parcel" in x.get("name", "").lower()],
                "| layers:", [(x.get("id"), x.get("name")) for x in d.get("layers", [])])
            for lay in d.get("layers", [])[:3]:
                lu = other + "/" + str(lay["id"])
                m2 = fp.get_json(lu, {"f": "json"})
                n2 = {x["name"].upper(): x["name"] for x in m2.get("fields", [])}
                say("   fields:", " | ".join(n2.values())[:1500])
                if "MKT_YEAR" in n2 and "CO_NAME" in n2:
                    for county in ("Anoka", "Ramsey", "Dakota", "Hennepin", "Carver", "Scott", "Washington"):
                        w = f"{n2['CO_NAME']} = '{county}'"
                        say(f"   {county}: mkt_year {stats(lu, n2['MKT_YEAR'], w)} | tax_year {stats(lu, n2['TAX_YEAR'], w)}")
        except Exception as e:
            say("  FAILED", repr(e)[:200])


JOBS = [
    ("Summit dates", summit_dates),
    ("Franklin OH", franklin),
    ("Cuyahoga OH", lambda: layer("Cuyahoga OH", fp.OHIO_LAYERS["Cuyahoga OH"][1][0][0], "total_res_liv_area > 0")),
    ("Summit OH", summit),
    ("Stark OH", stark),
    ("Union OH", lambda: layer("Union OH", fp.OHIO_LAYERS["Union OH"][1][0][0], "LivingArea > 0")),
] + [(n, (lambda n=n: [layer(n, s[0]) for s in fp.OHIO_LAYERS[n][1]])) for n in ("Licking OH", "Greene OH", "Fairfield OH", "Clermont OH", "Delaware OH")] + [
    ("Minnesota", minnesota),
]

if __name__ == "__main__":
    only = {a[5:].replace("_", " ") for a in sys.argv[1:]}
    for name, job in JOBS:
        if only and name not in only:
            continue
        try:
            job()
        except Exception as e:
            say(f"\n{name} FAILED", repr(e)[:300])
