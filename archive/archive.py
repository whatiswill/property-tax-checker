"""Full-record property archive: keep everything each public source publishes, not just what the checker needs.

The checker's importers in fetch_parcels.py read only about ten columns of houses and condos. This script runs
the same importers with a recorder switched on, so every file they download is kept whole, and every map layer
they query is downloaded again with ALL columns, ALL property types and the parcel outline. The results go to a
private Cloudflare R2 bucket, never to the git repo or the website:

    raw/<sha256>.<ext>                         each downloaded file, stored once however often it is seen
    tables/<source>/<hash>.parquet             each map layer / open-data table, stored again only when it changed
    manifests/<YYYY-MM-DD>/<group>.json        what each run saw: source URL, rows, columns, bytes, storage key

The records can include owner names. That is allowed for this private archive only (Will, Dec 11 2026). This
repo is public, so this script never prints a record's contents: logs show counts, column names and sizes only.

    python archive/archive.py --list                      # the groups a full run is split into
    python archive/archive.py --group "Franklin OH" --work /tmp/arch [--upload]
"""
from __future__ import annotations

import argparse
import contextlib
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fetch_parcels as fp  # noqa: E402

_real_urlopen = urllib.request.urlopen

# Statewide layers are far too big to download once per county, so each gets its own jobs, split by object id.
# Every per-county importer that queries one of them is skipped by the recorder. (Florida's statewide layer is left
# out: it times out under full downloads, and each Florida county's own tax-roll and parcel-map files, which the
# importers download whole, hold the same records and outlines.)
BIG_LAYERS = {
    fp.SERVICE: ("MN", 6),
    fp.OHIO_PARCELS: ("OH", 8),
    # Whole-US goal (Will, Dec 11): statewide parcel layers for states the checker does not cover yet.
    "https://services3.arcgis.com/n6uYoouQZW75n5WI/arcgis/rest/services/Wisconsin_Statewide_Parcels_DB/FeatureServer/0": ("WI", 8),
    "https://mdgeodata.md.gov/imap/rest/services/PlanningCadastre/MD_PropertyData/MapServer/0": ("MD", 6),  # 2,395,737 parcels (probe Dec 11)
    "https://services6.arcgis.com/EbVsqZ18sv1kVJ3k/arcgis/rest/services/NYS_Tax_Parcels_Public/FeatureServer/1": ("NY", 9),  # 3,827,530 parcels (probe Dec 11)
    "https://services1.arcgis.com/CNPdEkvnGl65jCX8/arcgis/rest/services/Public_Idaho_Parcels_/FeatureServer/0": ("ID", 1),  # 380,988 parcels (probe Dec 11)
    "https://gisdata.in.gov/server/rest/services/Hosted/Parcel_Boundaries_of_Indiana_Current/FeatureServer/0": ("IN", 8),  # 3,682,675 (probe Dec 12)
    "https://gisservice.mt.gov/ArcGIS/rest/services/msdi_cadastral_map_v1/MapServer/1": ("MT", 2),  # 921,301 with values
    "https://giscat.ne.gov/enterprise/rest/services/StatewideParcelsExternal/MapServer/0": ("NE", 3),  # 1,154,898, sales
    "https://services3.arcgis.com/kd9gaiUExYqUbnoq/ArcGIS/rest/services/Iowa_Parcels_2017/FeatureServer/0": ("IA", 6),  # 2,450,589 outlines (2017)
    "https://services.nconemap.gov/secure/rest/services/NC1Map_Parcels/FeatureServer/1": ("NC", 14),  # 5,940,474 parcels (probe Dec 11)
    "https://services.wvgis.wvu.edu/arcgis/rest/services/Planning_Cadastre/WV_Parcels/MapServer/0": ("WV", 4),  # 1,394,081 parcels (probe Dec 11)
    "https://services.arcgis.com/jsIt88o09Q0r1j8h/arcgis/rest/services/Current_Parcels/FeatureServer/0": ("WA", 8),  # 3,321,859 parcels (probe Dec 11)
    "https://services2.arcgis.com/XVOqAjTOJ5P6ngMu/arcgis/rest/services/Parcels_Composite_NJ_WM/FeatureServer/0": ("NJ", 8),  # 3,481,240 parcels (probe Dec 11)
    "https://services1.arcgis.com/BkFxaEFNwHqX3tAw/arcgis/rest/services/FS_VCGI_VTPARCELS_WM_NOCACHE_v2/FeatureServer/0": ("VT", 1),  # 46,907 parcels (probe Dec 11)
    "https://enterprise.firstmap.delaware.gov/arcgis/rest/services/PlanningCadastre/DE_StateParcels/MapServer/0": ("DE", 2),  # 455,804 parcels (probe Dec 11)
    "https://gis.arkansas.gov/arcgis/rest/services/FEATURESERVICES/Planning_Cadastre/FeatureServer/6": ("AR", 5),  # 2,149,446 parcels (probe Dec 11)
    "https://geodata.hawaii.gov/arcgis/rest/services/ParcelsZoning/MapServer/25": ("HI", 1),  # 384,035 parcels (probe Dec 11)
    "https://services1.arcgis.com/GOcSXpzwBHyk2nog/arcgis/rest/services/NDGISHUB_Parcels/FeatureServer/0": ("ND", 2),  # 720,644 parcels (probe Dec 11)
    "https://services1.arcgis.com/99lidPhWCzftIe9K/ArcGIS/rest/services/UtahStatewideParcels/FeatureServer/0": ("UT", 4),  # 1,602,275 parcels (probe Dec 11)
    "https://nhgeodata.unh.edu/nhgeodata/rest/services/CAD/ParcelMosaic/MapServer/1": ("NH", 2),  # 617,124 parcels (probe Dec 11)
    "https://gis.colorado.gov/public/rest/services/Address_and_Parcel/Colorado_Public_Parcels/FeatureServer/0": ("CO", 6),  # 2,599,954 parcels (probe Dec 11)
    "https://vginmaps.vdem.virginia.gov/arcgis/rest/services/VA_Base_Layers/VA_Parcels/FeatureServer/0": ("VA", 10),  # 4,174,364 parcels (probe Dec 11)
}
# Layers never downloaded whole (see above): the importers' own file downloads already hold the same records.
IGNORE_LAYERS = {getattr(fp, "FL_LAYER", "")}
# Reference layers that are not property records (census place outlines used to name towns).
SKIP_HOSTS = {"tigerweb.geo.census.gov"}
SMALL = 1 << 20  # text responses under 1 MB (folder listings, web pages) are not worth keeping


def state_of(group: str) -> str:
    m = re.search(r"\b([A-Z]{2})$", group)
    if group.startswith("socrata "):
        host = group.split()[1]
        return next((st for h, st in SOCRATA_HOST_STATE.items() if h in host), "US")
    return m.group(1) if m else "US" if group in ("extras", "appeal rules", "ratio ranking") or re.match(r"(permits|sales|licence terms) \d", group) else "MN"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:80]


def layer_base(url: str) -> str | None:
    """The layer URL behind an ArcGIS request (…/MapServer/3/query?… -> …/MapServer/3), else None."""
    path = url.split("?", 1)[0]
    m = re.match(r"(.*/(?:MapServer|FeatureServer)/\d+)(?:/query)?/?$", path, re.I)
    return m.group(1) if m else None


def socrata_id(url: str) -> tuple[str, str] | None:
    u = urllib.parse.urlparse(url)
    m = re.match(r"/resource/([a-z0-9]{4}-[a-z0-9]{4})(\.json|\.csv)?$", u.path)
    return (u.netloc, m.group(1)) if m else None


class Recorder:
    """Stands in for urllib.request.urlopen while an importer runs. Map layer and open-data queries pass through
    and are noted; any other download is streamed to disk, kept, and handed back to the importer as a file."""

    def __init__(self, folder: Path):
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)
        self.layers: dict[str, None] = {}
        self.socrata: dict[tuple[str, str], None] = {}
        self.files: list[dict] = []

    def __call__(self, req, *args, **kwargs):
        url = req.full_url if isinstance(req, urllib.request.Request) else str(req)
        host = urllib.parse.urlparse(url).netloc
        base = layer_base(url)
        if base or host in SKIP_HOSTS:
            if base and host not in SKIP_HOSTS and base not in BIG_LAYERS and base not in IGNORE_LAYERS:
                self.layers.setdefault(base)
            return _real_urlopen(req, *args, **kwargs)
        if socrata_id(url):
            if socrata_id(url) not in SOCRATA_ALONE:
                self.socrata.setdefault(socrata_id(url))
            return _real_urlopen(req, *args, **kwargs)
        r = _real_urlopen(req, *args, **kwargs)
        kind = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        name = Path(urllib.parse.urlparse(url).path).name or "download"
        dest = self.folder / f"{len(self.files):04d}-{slug(name)[:60] or 'file'}{Path(name).suffix.lower()[:8]}"
        with r, open(dest, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        size = dest.stat().st_size
        if size >= SMALL or not (kind.startswith("text/") or kind in ("application/json", "application/xml")):
            self.files.append({"url": url, "path": str(dest), "bytes": size, "type": kind})
        return open(dest, "rb")


# ---- downloading a whole map layer -------------------------------------------------------------------------

def layer_windows(url: str, oid: str, page: int, where: str = "1=1") -> list[tuple[int, int]]:
    """Object-id ranges of about `page` records each that together cover the whole layer. Uses the exact id list
    when the server returns all of it; some servers cap that list (Florida's stops at 1,000,000), so then the id
    span from the layer's lowest to highest id is cut into equal windows instead."""
    count = fp.get_json(url + "/query", {"where": where, "returnCountOnly": "true", "f": "json"}).get("count") or 0
    try:
        ids = sorted(fp.get_json(url + "/query", {"where": where, "returnIdsOnly": "true", "f": "json"}).get("objectIds") or [])
    except Exception:  # noqa: BLE001 - some servers refuse a very long id list
        ids = []
    if ids and len(ids) >= count:
        return [(ids[i], ids[min(i + page, len(ids)) - 1]) for i in range(0, len(ids), page)]
    stats = fp.get_json(url + "/query", {"where": where, "f": "json", "outStatistics": json.dumps([
        {"statisticType": "min", "onStatisticField": oid, "outStatisticFieldName": "lo"},
        {"statisticType": "max", "onStatisticField": oid, "outStatisticFieldName": "hi"}])})
    a = stats["features"][0]["attributes"]
    lo, hi = int(a.get("lo") or a.get("LO")), int(a.get("hi") or a.get("HI"))
    return [(x, min(x + page - 1, hi)) for x in range(lo, hi + 1, page)]


def dump_layer(url: str, dest: Path, part: int = 0, parts: int = 1, where: str = "1=1") -> dict:
    """Every column of every record (one slice of `parts` if split), with the outline in lon/lat, as gzipped
    JSON lines. Returns a summary without any record contents."""
    meta = fp.get_json(url, {"f": "json"})
    oid = meta.get("objectIdField") or next(
        (f["name"] for f in meta.get("fields", []) if f.get("type") == "esriFieldTypeOID"), "OBJECTID")
    has_geom = bool(meta.get("geometryType"))
    page = max(100, min(1000, meta.get("maxRecordCount") or 1000))
    windows = layer_windows(url, oid, page, where)
    if parts > 1:
        size = -(-len(windows) // parts)
        windows = windows[part * size:(part + 1) * size]
    n = skipped = fails = 0
    columns: dict[str, None] = {}
    todo = list(reversed(windows))
    with gzip.open(dest, "wt", compresslevel=6) as fh:
        while todo:
            lo, hi = todo.pop()
            params = {"where": f"({where}) AND {oid} >= {lo} AND {oid} <= {hi}", "outFields": "*",
                      "returnGeometry": "true" if has_geom else "false", "f": "json"}
            if has_geom:
                params.update({"outSR": 4326, "geometryPrecision": 6, "maxAllowableOffset": 0.00001})  # ~1 m
            try:
                # two tries, then split: a window that times out twice is usually just too heavy
                data = fp.get_json(url + "/query", params, tries=2 if hi - lo >= 20 else 4)
                if data.get("exceededTransferLimit") and hi - lo >= 20:
                    raise OverflowError
            except Exception as e:  # noqa: BLE001
                fails += 1
                if n == 0 and fails >= 12:   # the server refuses every query on this layer: give up on it
                    raise RuntimeError(f"layer refuses queries: {e}") from e
                if hi - lo >= 20:   # too much at once (big outlines, server limit): split the window and retry
                    mid = (lo + hi) // 2
                    todo += [(mid + 1, hi), (lo, mid)]
                    continue
                skipped += hi - lo + 1   # a handful of ids the server will not serve: note it and carry on
                print(f"    skipped ids {lo}-{hi}: {type(e).__name__}")
                continue
            for f in data.get("features", []):
                rec = dict(f.get("attributes") or {})
                columns.update(dict.fromkeys(rec))
                g = f.get("geometry")
                if g:
                    pt = fp.center(g)
                    if pt:
                        rec["_lon"], rec["_lat"] = pt
                    rec["_geometry"] = json.dumps(g, separators=(",", ":"))
                fh.write(json.dumps(rec, separators=(",", ":"), default=str) + "\n")
                n += 1
    return {"rows": n, "columns": list(columns), "layer_name": meta.get("name"),
            "copyright": (meta.get("copyrightText") or "")[:500], "windows": len(windows),
            "skipped_id_span": skipped}


NOT_KEPT = re.compile(r"(phone|e_?mail|fax)", re.I)   # person-level contact details are not approved for the archive


def dump_socrata(host: str, dataset: str, dest: Path, page: int = 100_000, max_seconds: float | None = None) -> dict:
    """Whole dataset as one CSV, fetched in pages (big full exports drop mid-stream). Pages key on the row id
    when the site allows selecting it, otherwise on an offset in row-id order. With max_seconds, gives up
    (TimeoutError) once that much time has passed, so one huge table can't eat a whole catalog job."""
    import csv
    import io
    import time
    base = f"https://{host}/resource/{dataset}.csv"
    stop = time.monotonic() + max_seconds if max_seconds else None

    def get(q: dict) -> list:
        url = base + "?" + urllib.parse.urlencode(q)
        for i in range(6):
            if stop and time.monotonic() > stop:
                raise TimeoutError(f"{host}/{dataset} longer than {max_seconds / 60:.0f} min: give it its own group")
            try:
                with _real_urlopen(urllib.request.Request(url, headers=fp.UA), timeout=900) as r:
                    return list(csv.reader(io.StringIO(r.read().decode("utf-8"))))
            except urllib.error.HTTPError as e:
                if e.code == 400 or i == 5:
                    raise
            except Exception:  # noqa: BLE001
                if i == 5:
                    raise
            time.sleep(20 * (i + 1))
        return []

    keyed = True
    try:
        get({"$select": ":*,*", "$order": ":id", "$limit": 1})
    except urllib.error.HTTPError:
        keyed = False
    last, offset, pages, header = None, 0, 0, None
    with open(dest, "w", newline="") as f:
        out = csv.writer(f)
        while True:
            q = {"$order": ":id", "$limit": page}
            if keyed:
                q["$select"] = ":*,*"
                if last is not None:
                    q["$where"] = f":id > '{last}'"
            else:
                q["$offset"] = offset
            rows = get(q)
            if len(rows) < 2:
                break
            if header is None:
                header = rows[0]
                keep = [i for i, c in enumerate(header) if not NOT_KEPT.search(c)]   # no phone/email columns
                out.writerow([header[i] for i in keep])
            body = rows[1:]
            out.writerows([[r[i] if i < len(r) else "" for i in keep] for r in body])
            if keyed and ":id" not in rows[0]:
                keyed = False   # offset paging from here on (same row-id order, same columns)
            if keyed:
                last = body[-1][rows[0].index(":id")]
            offset += len(body)
            pages += 1
            if len(body) < page:
                break
    return {"url": f"https://{host}/api/views/{dataset}", "pages": pages, "keyed": keyed}


# ---- tables -----------------------------------------------------------------------------------------------

def to_parquet(src: Path, dest: Path, kind: str) -> dict | None:
    """Turn JSON lines or a CSV into a compressed Parquet table (a format any database or spreadsheet tool opens)."""
    import duckdb
    reader = {"json": "read_json('{p}', format='newline_delimited', sample_size=-1, union_by_name=true{x})",
              "csv": "read_csv('{p}', sample_size=-1, ignore_errors=true{x})"}[kind]
    p = str(src).replace("'", "''")
    tilde = ""
    if kind == "csv":   # some assessors (San Bernardino CA) ship tilde-separated text, which DuckDB doesn't sniff
        with open(src, "rb") as fh:
            first = fh.readline(65536)
        if first.count(b"~") > max(first.count(b","), first.count(b"\t"), first.count(b"|")):
            tilde = ", delim='~', quote=''"
    for extra in (tilde, tilde + ", all_varchar=true") if kind == "csv" else ("", ", maximum_depth=1"):
        try:
            con = duckdb.connect()
            con.execute("SET memory_limit='5GB'; SET threads=1")   # one thread: same input gives the same bytes
            con.execute(f"COPY (SELECT * FROM {reader.format(p=p, x=extra)}) TO '{dest}' (FORMAT parquet, COMPRESSION zstd)")
            rows = con.execute(f"SELECT count(*) FROM '{dest}'").fetchone()[0]
            cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM '{dest}'").fetchall()]
            con.close()
            return {"rows": rows, "columns": cols, "bytes": dest.stat().st_size}
        except Exception as e:  # noqa: BLE001 - try the looser reading, then give up on the table (raw file is kept)
            print(f"    table conversion ({extra or 'typed'}) failed: {type(e).__name__}")
    return None


def zip_tables(path: Path, work: Path) -> list[tuple[str, Path]]:
    """CSV / delimited text members of a downloaded zip, extracted for conversion."""
    import zipfile
    out = []
    try:
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                if re.search(r"\.(csv|txt)$", info.filename, re.I) and info.file_size > 10_000:
                    target = work / f"{path.stem}-{slug(info.filename)}.csv"
                    with z.open(info) as s, open(target, "wb") as d:
                        shutil.copyfileobj(s, d, 1 << 20)
                    out.append((info.filename, target))
                elif (re.search(r"(\.dat|/[^./]+|^[^./]+)$", info.filename, re.I) and info.file_size > 10_000
                      and not info.is_dir()):
                    # CAMA tables shipped without an extension (e.g. Clark/Ashtabula "DWELL"): keep if delimited text
                    target = work / f"{path.stem}-{slug(info.filename)}.csv"
                    with z.open(info) as s, open(target, "wb") as d:
                        shutil.copyfileobj(s, d, 1 << 20)
                    head = target.open("rb").read(4096)
                    if b"\0" not in head and any(c in head for c in (b",", b"\t", b"|", b"~")):
                        out.append((info.filename, target))
                    else:
                        target.unlink(missing_ok=True)
                elif re.search(r"\.(sqlite|sqlite3|db)$", info.filename, re.I) and info.file_size > 10_000:
                    raw = work / f"{path.stem}-{slug(info.filename)}.sqlite"
                    with z.open(info) as s, open(raw, "wb") as d:
                        shutil.copyfileobj(s, d, 1 << 20)
                    out += [(f"{info.filename}#{n}", t) for n, t in sqlite_tables(raw, work)]
                    raw.unlink(missing_ok=True)
                elif re.search(r"\.(xml|xlsx)$", info.filename, re.I) and info.file_size > 10_000:
                    # county exports (e.g. Ohio "Parcel Dwelling.xml") hold condition, grade and remodel tables
                    raw = work / f"{path.stem}-{slug(info.filename)}{Path(info.filename).suffix.lower()}"
                    with z.open(info) as s, open(raw, "wb") as d:
                        shutil.copyfileobj(s, d, 1 << 20)
                    if raw.suffix == ".xml":
                        target = xml_to_csv(raw, Path(info.filename).stem.replace(" ", "_"))
                        if target:
                            out.append((info.filename, target))
                    else:
                        out += [(f"{info.filename}#{n}", t) for n, t in sheet_tables(raw, work)]
                    raw.unlink(missing_ok=True)
    except zipfile.BadZipFile:
        pass
    except NotImplementedError:   # Deflate64 and other methods Python can't read: use the unzip tool
        folder = work / f"{path.stem}-unzipped"
        folder.mkdir(exist_ok=True)
        subprocess.run(["unzip", "-o", "-q", str(path), "-d", str(folder)], check=False)
        for f in sorted(folder.rglob("*")):
            if f.is_file() and re.search(r"\.(csv|txt)$", f.name, re.I) and f.stat().st_size > 10_000:
                out.append((str(f.relative_to(folder)), f))
    return out



def xml_to_csv(src: Path, row_tag: str) -> Path | None:
    """Flat XML table (one element per row, values as attributes or child elements) to CSV. If no element is named
    row_tag, the most common element that has children is taken as the row."""
    import csv
    import xml.etree.ElementTree as ET
    from collections import Counter

    def rows(tag):
        for _, el in ET.iterparse(src, events=("end",)):
            if el.tag.split("}")[-1] == tag:
                got = dict(el.attrib)
                for child in el:
                    if len(child) == 0:
                        got[child.tag.split("}")[-1]] = (child.text or "").strip()
                yield got
                el.clear()
    try:
        tags, depth = Counter(), 0
        for i, (ev, el) in enumerate(ET.iterparse(src, events=("start", "end"))):
            if ev == "start":
                depth += 1
                if depth == 2:          # the root's children are the rows
                    tags[el.tag.split("}")[-1]] += 1
            else:
                depth -= 1
            if i > 400_000:
                break
        tag = row_tag if row_tag in tags else (tags.most_common(1)[0][0] if tags else None)
        if not tag:
            return None
        if tag != row_tag:
            print(f"    {src.name}: rows are <{tag}>")
        cols: dict[str, None] = {}
        for r in rows(tag):
            cols.update(dict.fromkeys(r))
        dest = src.with_suffix(".csv")
        with open(dest, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(cols))
            w.writeheader()
            for r in rows(tag):
                w.writerow(r)
        return dest
    except ET.ParseError:
        return None


def sniff_kind(path: Path) -> str:
    """zip / xlsx / csv / sqlite by suffix, or by the first bytes when the download has no useful name."""
    suf = path.suffix.lower()
    if suf in (".zip", ".csv", ".xlsx"):
        return suf[1:]
    if suf in (".sqlite", ".sqlite3", ".db"):
        return "sqlite"
    try:
        head = path.open("rb").read(16)
    except OSError:
        return ""
    if head.startswith(b"SQLite format 3"):
        return "sqlite"
    if head.startswith(b"PK"):
        import zipfile
        try:
            names = zipfile.ZipFile(path).namelist()
        except zipfile.BadZipFile:
            return ""
        return "xlsx" if "[Content_Types].xml" in names and any(n.startswith("xl/") for n in names) else "zip"
    return ""


def sqlite_tables(path: Path, work: Path) -> list[tuple[str, Path]]:
    """Each table of a SQLite database as a CSV (e.g. Lorain County's public records database)."""
    import csv
    import sqlite3
    out = []
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        names = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
        for name in names:
            dest = work / f"{path.stem}-{slug(name)}.csv"
            cur = con.execute(f'select * from "{name}"')
            with open(dest, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow([d[0] for d in cur.description])
                for row in iter(lambda: cur.fetchmany(50_000), []):
                    w.writerows(row)
            out.append((name, dest))
        con.close()
    except sqlite3.DatabaseError as e:
        print(f"  {path.name}: not readable as SQLite ({type(e).__name__})")
    return out

def sheet_tables(path: Path, work: Path) -> list[tuple[str, Path]]:
    """Each sheet of a spreadsheet as a CSV, for conversion (the spreadsheet itself is kept whole too)."""
    import csv
    try:
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception:  # noqa: BLE001
        return []
    out = []
    for ws in wb.worksheets:
        target = work / f"{path.stem}-{slug(ws.title)}.csv"
        with open(target, "w", newline="") as fh:
            w = csv.writer(fh)
            for row in ws.iter_rows(values_only=True):
                w.writerow(["" if v is None else v for v in row])
        if target.stat().st_size > 200:
            out.append((ws.title, target))
        else:
            target.unlink()
    return out


# ---- storage ----------------------------------------------------------------------------------------------

class Store:
    """Cloudflare R2 through its S3-compatible API (the aws command line tool). Without keys it only measures."""

    def __init__(self, upload: bool):
        self.bucket = os.environ.get("R2_BUCKET") or "property-archive"
        account = os.environ.get("R2_ACCOUNT_ID", "")
        self.endpoint = f"https://{account}.r2.cloudflarestorage.com"
        self.live = upload and account and os.environ.get("AWS_ACCESS_KEY_ID")
        self.bytes = 0

    def _aws(self, *args, check=True):
        return subprocess.run(["aws", "--endpoint-url", self.endpoint, "--region", "auto", *args],
                              capture_output=True, text=True, check=check)

    def has(self, key: str) -> bool:
        return self.live and self._aws("s3api", "head-object", "--bucket", self.bucket, "--key", key, check=False).returncode == 0

    def put(self, path: Path, key: str) -> None:
        self.bytes += path.stat().st_size
        if self.live:
            for i in range(4):
                if self._aws("s3", "cp", "--only-show-errors", str(path), f"s3://{self.bucket}/{key}", check=False).returncode == 0:
                    return
                time.sleep(10 * (i + 1))
            raise RuntimeError(f"upload failed: {key}")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()



# ---- reference layers: public facts about the area around each address -----------------------------------
# Census block groups (about 600-3,000 people each) with American Community Survey figures, plus school
# district outlines. A parcel's _lon/_lat falls inside exactly one block group and one district, so these join to
# every record later (DuckDB spatial or any GIS tool). Area-level statistics only, nothing about any one person.
STATE_FIPS = {"MN": "27", "OH": "39", "MA": "25", "CT": "09", "IL": "17", "TX": "48", "FL": "12", "WI": "55", "NC": "37",
              "WV": "54", "WA": "53", "NJ": "34", "VT": "50", "DE": "10", "AR": "05", "HI": "15", "ND": "38", "UT": "49",
              "NH": "33", "CO": "08", "VA": "51", "MD": "24", "NY": "36", "ID": "16",
              "AL": "01", "AZ": "04", "CA": "06", "GA": "13", "IA": "19", "IN": "18", "KS": "20", "KY": "21", "LA": "22", "ME": "23", "MI": "26", "MO": "29", "MS": "28", "MT": "30", "NE": "31", "NM": "35", "NV": "32", "OK": "40", "OR": "41", "PA": "42", "SC": "45", "SD": "46", "TN": "47", "WY": "56"}
ACS_VARS = {
    "B01003_001E": "population", "B01002_001E": "median_age", "B11001_001E": "households",
    "B25010_001E": "avg_household_size", "B19013_001E": "median_household_income",
    "B19301_001E": "per_capita_income", "B17021_001E": "poverty_universe", "B17021_002E": "below_poverty",
    "B23025_003E": "civilian_labor_force", "B23025_005E": "unemployed",
    "B15003_001E": "adults_25_plus", "B15003_022E": "bachelors", "B15003_023E": "masters",
    "B15003_024E": "professional_degree", "B15003_025E": "doctorate",
    "B25001_001E": "housing_units", "B25002_003E": "vacant_units", "B25003_002E": "owner_occupied",
    "B25003_003E": "renter_occupied", "B25077_001E": "median_home_value", "B25064_001E": "median_gross_rent",
    "B25071_001E": "median_rent_pct_income", "B25088_002E": "median_owner_cost_with_mortgage",
    "B25088_003E": "median_owner_cost_no_mortgage", "B25035_001E": "median_year_built",
    "B25018_001E": "median_rooms", "B25024_002E": "units_1_detached", "B25024_003E": "units_1_attached",
    "B25024_004E": "units_2", "B25024_005E": "units_3_4", "B25024_006E": "units_5_9", "B25024_007E": "units_10_19",
    "B25024_008E": "units_20_49", "B25024_009E": "units_50_plus", "B25024_010E": "units_mobile_home",
    "B25038_001E": "occupied_units_by_move_in", "B07003_004E": "same_house_1yr_ago",
    "B08303_001E": "workers_commuting", "B08303_013E": "commute_90_plus_min", "B25044_003E": "owner_no_vehicle",
}
TIGER = "https://www2.census.gov/geo/tiger/TIGER{year}/{layer}/tl_{year}_{fips}_{suffix}.zip"
TIGER_LAYERS = [("BG", "bg"), ("UNSD", "unsd"), ("ELSD", "elsd"), ("SCSD", "scsd"), ("TRACT", "tract")]


def census_get(year: int, params: dict) -> list:
    if os.environ.get("CENSUS_API_KEY"):
        params = {**params, "key": os.environ["CENSUS_API_KEY"]}
    url = f"https://api.census.gov/data/{year}/acs/acs5?" + urllib.parse.urlencode(params, safe=":*,")
    with _real_urlopen(urllib.request.Request(url, headers=fp.UA), timeout=300) as r:
        text = r.read().decode("utf8", "replace")
    try:
        return json.loads(text)
    except ValueError:
        raise RuntimeError("not JSON: " + re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))[:300]) from None


def acs_block_groups(st: str, dest: Path) -> dict:
    """ACS 5-year figures for every block group in a state, newest year the Census API has."""
    import csv
    fips = STATE_FIPS[st]
    for year in (date.today().year - 1, date.today().year - 2, date.today().year - 3):
        try:
            counties = [r[-1] for r in census_get(year, {"get": "NAME", "for": "county:*", "in": f"state:{fips}"})[1:]]
            break
        except Exception as e:  # noqa: BLE001 - that year not released yet
            body = e.read()[:300].decode("utf8", "replace") if hasattr(e, "read") else ""
            print(f"  ACS {year}: {type(e).__name__} {str(e)[:200]} {body}")
            continue
    else:
        raise RuntimeError("no ACS year answered")
    names = list(ACS_VARS)
    n = 0
    with open(dest, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["geoid", "acs_year", "county_fips", *ACS_VARS.values()])
        for co in counties:
            rows = census_get(year, {"get": ",".join(names), "for": "block group:*",
                                     "in": f"state:{fips} county:{co} tract:*"})
            head = rows[0]
            for r in rows[1:]:
                d = dict(zip(head, r))
                geoid = d["state"] + d["county"] + d["tract"] + d["block group"]
                # the Census marks missing medians with large negative codes; blank them
                w.writerow([geoid, year, d["county"], *[("" if (d[v] or "").startswith("-") else d[v]) for v in names]])
                n += 1
    return {"rows": n, "acs_year": year, "counties": len(counties)}


def reference_group(st: str, work: Path, store: Store, entries: list, table) -> None:
    for layer, suffix in TIGER_LAYERS:
        for year in (date.today().year, date.today().year - 1):
            url = TIGER.format(year=year, layer=layer, fips=STATE_FIPS[st], suffix=suffix)
            dest = work / f"tl_{year}_{st}_{suffix}.zip"
            try:
                with _real_urlopen(urllib.request.Request(url, headers=fp.UA), timeout=600) as r, open(dest, "wb") as f:
                    shutil.copyfileobj(r, f, 1 << 20)
            except Exception:  # noqa: BLE001 - not every state has every district type, or the year is not out
                dest.unlink(missing_ok=True)
                continue
            digest = sha256(dest)
            key = f"raw/{digest}.zip"
            fresh = not store.has(key)
            if fresh:
                store.put(dest, key)
            entries.append({"source": f"Census TIGER {layer} {year} {st}", "url": url, "kind": "file", "key": key,
                            "bytes": dest.stat().st_size, "sha256": digest, "new": fresh})
            print(f"  TIGER {layer} {year}: {dest.stat().st_size / 1e6:.1f} MB")
            dest.unlink()
            break
    dest = work / f"acs-bg-{st}.csv"
    try:
        info = acs_block_groups(st, dest)
        table(f"Census ACS block groups {st}", "https://api.census.gov/data/acs/acs5", dest, "csv", info)
    except Exception as e:  # noqa: BLE001 - keep the outlines even if the statistics fail
        print(f"  ACS FAILED: {type(e).__name__} {str(e)[:200]}")
    dest.unlink(missing_ok=True)


# ---- FEMA flood zones ------------------------------------------------------------------------------------
# The National Flood Hazard Layer's flood zone areas (zone A/AE/X..., base flood elevation), one state at a time
# (DFIRM_ID starts with the state's FIPS code). A parcel's _lon/_lat falls in one zone. Public domain (FEMA).
NFHL_ZONES = "https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer/28"


# ---- extras: the checker's own results and national price indexes ----------------------------------------
# The checker's per-home files (value per sq ft vs. 25 similar homes) are this project's own data; a monthly copy
# keeps their history. FHFA house price indexes (public domain) give area price trends.
FHFA = ["https://www.fhfa.gov/hpi/download/monthly/hpi_master.csv", "https://www.fhfa.gov/HPI_master.csv",
        "https://www.fhfa.gov/hpi/download/annual/hpi_at_bdl_tract.csv", "https://www.fhfa.gov/hpi/download/annual/hpi_at_bdl_zip5.csv"]


# Places whose data is on hold (no new copies) until Will decides: Waseca MN's attorney asked on Dec 30 2026 that the
# Dec 16 file be deleted as non-public. Nothing already stored is deleted here; new copies just leave it out.
ON_HOLD = ("waseca",)


def extras_group(work: Path, store: Store, entries: list, table) -> None:
    import tarfile
    site = Path(__file__).resolve().parent.parent / "site" / "data"
    if ON_HOLD:   # held places' homes sit inside shared site files (search index, boxes), so skip the whole copy
        print(f"  checker site data: skipped while on hold ({', '.join(ON_HOLD)})")
    elif site.exists():
        dest = work / "checker-site-data.tar.gz"
        with tarfile.open(dest, "w:gz") as tar:
            tar.add(site, arcname="site-data")
        digest = sha256(dest)
        key = f"raw/{digest}.tar.gz"
        fresh = not store.has(key)
        if fresh:
            store.put(dest, key)
        entries.append({"source": "checker site data (own results)", "url": "repo:site/data", "kind": "file",
                        "key": key, "bytes": dest.stat().st_size, "sha256": digest, "new": fresh})
        print(f"  checker site data: {dest.stat().st_size / 1e6:.1f} MB{'' if fresh else ' (unchanged)'}")
        dest.unlink()
    for url in FHFA:
        dest = work / Path(url).name
        try:
            with _real_urlopen(urllib.request.Request(url, headers=fp.UA), timeout=600) as r, open(dest, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            table(f"FHFA {Path(url).stem}", url, dest, "csv", {})
        except Exception as e:  # noqa: BLE001
            print(f"  FHFA {Path(url).name}: FAILED {type(e).__name__}")
        dest.unlink(missing_ok=True)


def county_layers() -> dict[str, dict]:
    folder = Path(__file__).resolve().parent / "county_layers"
    return {p.stem: json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))} if folder.exists() else {}


# ---- groups -----------------------------------------------------------------------------------------------

MN_LOCAL_PREFIX = "MN local "


def mn_local_jobs(sink: Path) -> dict:
    """Minnesota's county and city sources outside the state service, one archive job each (together they ran
    past the 6-hour job limit)."""
    jobs = {"Ramsey": lambda: fp.STANDALONE["Ramsey"](sink), "Goodhue": lambda: fp.STANDALONE["Goodhue"](sink),
            "Becker": lambda: fp.fetch_becker(open(sink, "w")), "Stearns": lambda: fp.fetch_stearns(open(sink, "w"))}
    for srcs in fp.EXTRAS.values():
        for src in srcs:
            jobs[src["city"]] = lambda src=src: fp.fetch_extra(src, open(sink, "w"))
    for county, args in fp.COUNTY_LAYERS.items():
        jobs[county] = lambda args=args: fp.fetch_layer(open(sink, "w"), *args)
    return jobs


# Big open-data tables get their own jobs; the importer groups that query them skip them.
# Building permits from open-data sites (property-level records: address, work, value, dates).
PERMITS = {("data.cityofchicago.org", "ydr8-5enu"), ("data.austintexas.gov", "3syk-w9eu"),
           ("data.seattle.gov", "76t5-zqzr"), ("data.sfgov.org", "i98e-djp9"),
           ("data.cityofnewyork.us", "ipu4-2q9a"),
           ("data.lacity.org", "pi9x-tg5x"), ("data.lacity.org", "dyxf-7hc4"), ("data.lacity.org", "e67z-kt2n"),
           ("data.montgomerycountymd.gov", "m88u-pqki"), ("data.montgomerycountymd.gov", "q2rb-en4r"),
           ("data.nola.gov", "72f9-bi28")}
SOCRATA_HOST_STATE = {"cookcounty": "IL", "chicago": "IL", "wcad": "TX", "austintexas": "TX", "seattle": "WA",
                      "sfgov": "CA", "newyork": "NY", "lacity": "CA", "montgomerycountymd": "MD", "nola": "LA"}
def appeal_rows(records: list, st: str) -> list[dict]:
    """One row per fact: state, jurisdiction, level, step order/name, field, value, official source, date checked."""
    rows = []
    for r in records:
        base = {"state": st, "jurisdiction": r.get("jurisdiction"), "level": r.get("level")}
        for i, step in enumerate(r.get("steps", []), 1):
            for field in ("deadline", "how_to_file", "form", "fee"):
                fact = step.get(field) or {"value": "not published"}
                rows.append({**base, "step": i, "step_name": step.get("name"), "field": field,
                             "value": fact.get("value"), "source": fact.get("source"), "checked": fact.get("checked")})
        for field in ("representation", "notice_mailing", "contact", "notes"):
            fact = r.get(field)
            if fact:
                rows.append({**base, "step": None, "step_name": None, "field": field,
                             "value": fact.get("value"), "source": fact.get("source"), "checked": fact.get("checked")})
    return rows


PERMIT_PARTS = 8
PERMIT_SKIP = re.compile(r"(parking|film|event|right[- ]of[- ]way|street|sidewalk|sign|special|alcohol|liquor|"
                         r"vendor|food|taxi|tree|dumpster|block party|fireworks|noise|summary|count|map)", re.I)


def catalog_datasets(queries, must: str, skip: re.Pattern) -> dict[tuple[str, str], str]:
    """(host, id) -> name for every public dataset on US Socrata open-data sites matching a catalog search."""
    found = {}
    for q in queries:
        for offset in (0, 100, 200, 300):
            try:
                r = fp.get_json("https://api.us.socrata.com/api/catalog/v1",
                                {"q": q, "only": "dataset", "limit": 100, "offset": offset}, tries=3)
            except Exception:  # noqa: BLE001
                break
            for x in r.get("results", []):
                res, meta = x.get("resource", {}), x.get("metadata", {})
                name, host, ds = res.get("name", ""), meta.get("domain", ""), res.get("id", "")
                if host and ds and re.search(must, name, re.I) and not skip.search(name):
                    found[(host, ds)] = name
            if len(r.get("results", [])) < 100:
                break
    return found


def permit_datasets() -> list[tuple[str, str, str]]:
    """Every public building-permit dataset on US Socrata open-data sites (catalog search), minus the hand-listed
    PERMITS, which have their own groups."""
    found = catalog_datasets(("building permits", "construction permits", "residential permits", "permits issued"),
                             r"permit", PERMIT_SKIP)
    return sorted((h, d, n) for (h, d), n in found.items() if (h, d) not in PERMITS)


# ---- verified sales (Will's brief, dataset 3): real prices with the government's own arm's-length / validity flag
# Official files only. Each is kept whole (raw/) plus a table per CSV inside. NJ: Treasury SR1A deed sales (with the
# usable/non-usable code) and MOD IV assessment lists. FL: Department of Revenue sale data files (SDF, qualification
# codes). Open-data sales tables (CT OPM real estate sales with non-use codes, NYC Finance, county sites) come from a
# catalog search like permits.
NJ_STAT = "https://www.nj.gov/treasury/taxation/lpt/statdata/"
# SR1A deed file: fixed-width, 663 bytes a record (layout: nj.gov/treasury/taxation/pdf/lpt/SR1Afilelayout.pdf)
SR1A_LAYOUT = [("county_code", 1, 2), ("district_code", 3, 2), ("total_assessment", 5, 12), ("last_update_date", 20, 6),
               ("u_n_type", 34, 1), ("sr_nu_code", 35, 3), ("reported_sales_price", 38, 9), ("verified_sales_price", 47, 9),
               ("land_value", 56, 9), ("bldg_value", 65, 9), ("total_value", 74, 9), ("sales_ratio", 83, 5),
               ("realty_transfer_fee", 88, 9), ("rtf_exempt_code", 98, 1), ("serial_number", 99, 7),
               ("grantor_name", 110, 35), ("grantor_street", 145, 25), ("grantor_city_state", 170, 25), ("grantor_zip", 195, 9),
               ("grantee_name", 204, 35), ("grantee_street", 239, 25), ("grantee_city_state", 264, 25), ("grantee_zip", 289, 9),
               ("property_location", 298, 25), ("deed_book", 329, 5), ("deed_page", 334, 5), ("deed_date", 339, 6),
               ("date_recorded", 345, 6), ("block", 351, 5), ("block_suffix", 356, 4), ("lot", 360, 5), ("lot_suffix", 365, 4),
               ("addl_lots_flag", 369, 1), ("qualification_codes", 620, 5), ("assess_year", 625, 2), ("property_class", 627, 3),
               ("class_4_type", 630, 3), ("assessor_nu_code", 639, 3), ("year_built", 653, 4), ("living_space", 657, 7)]


# NJ MOD IV assessment roll, 700-byte records (nj.gov/treasury/taxation/pdf/lpt/MODIVLayoutandDescrip.pdf).
# Social security numbers, bank code and mortgage account number are never kept (left out of the layout).
MODIV_LAYOUT = [(n.lower().replace("-", "_"), a, b - a + 1) for n, a, b in [
    ("COUNTY-DISTRICT", 1, 4), ("BLOCK", 5, 13), ("LOT", 14, 22), ("QUALIFIER", 23, 33), ("RECORD-ID", 34, 35),
    ("TRANSACTION-DATE-MMDDYY", 38, 43), ("TRANSACTION-UPDATE-NO", 44, 47), ("TAX-ACCOUNT-NUMBER", 48, 55),
    ("PROPERTY-CLASS", 56, 58), ("PROPERTY-LOCATION", 59, 83), ("BUILDING-DESCRIPTION", 84, 98),
    ("LAND-DESCRIPTION", 99, 118), ("CALCULATED-ACREAGE", 119, 127), ("ADDITION-LOTS1", 128, 147),
    ("ADDITION-LOTS2", 148, 167), ("ZONING", 168, 171), ("TAX-MAP-PAGE-NUMBER", 172, 175), ("OWNER-NAME", 176, 210),
    ("STREET-ADDRESS", 211, 235), ("CITY-STATE", 236, 260), ("ZIP-CODE", 261, 269), ("NUMBER-OF-OWNERS", 270, 273),
    ("DEDUCTION-AMOUNT", 274, 279), ("DEED-BOOK", 296, 300), ("DEED-PAGE", 301, 305), ("SALES-PRICE-CODE", 306, 306),
    ("DEED-DATE-MMDDYY", 307, 312), ("SALE-PRICE", 313, 321), ("SALE-ASSESSMENT", 322, 330), ("SALE-SR1A-UN-CODE", 331, 332),
    ("NO-OF-DWELLINGS", 351, 352), ("NO-OF-COMMERCIAL-DW", 353, 354), ("MULTIPLE-OCCUPANCY", 355, 355),
    ("PERCENT-OWNED-CODE", 356, 356), ("REBATE-CODE", 357, 358), ("DELINQUENT-CODE", 359, 359),
    ("EPL-OWN", 360, 361), ("EPL-USE", 362, 363), ("EPL-DESC", 364, 366), ("INITIAL-DATE-MMDDYY", 367, 372),
    ("FURTHER-DATE-MMDDYY", 373, 378), ("STATUTE-NUMBER", 379, 390), ("FACILITY-NAME", 391, 410),
    ("BUILDING-CLASS-CODE", 411, 415), ("YEAR-CONSTRUCTED", 416, 419), ("ASSESSMENT-CODE", 420, 420),
    ("LAND-VALUE", 421, 429), ("IMPROVEMENT-VALUE", 430, 438), ("NET-VALUE", 439, 447),
    ("SPECIAL-TAX-CODE1", 448, 450), ("SPECIAL-TAX-CODE2", 451, 453), ("SPECIAL-TAX-CODE3", 454, 456),
    ("SPECIAL-TAX-CODE4", 457, 459), ("EXEMPTION-CODE1", 460, 460), ("EXEMPTION-AMT1", 461, 468),
    ("EXEMPTION-CODE2", 469, 469), ("EXEMPTION-AMT2", 470, 477), ("EXEMPTION-CODE3", 478, 478),
    ("EXEMPTION-AMT3", 479, 486), ("EXEMPTION-CODE4", 487, 487), ("EXEMPTION-AMT4", 488, 495),
    ("SENIOR-CITIZENS-CNT", 496, 499), ("VETERANS-CNT", 500, 503), ("WIDOWS-CNT", 504, 507),
    ("SURV-SPOUSE-CNT", 508, 510), ("DISABLED-CNT", 511, 513), ("OLD-PROPERTY-ID", 522, 550),
    ("CENSUS-TRACT", 551, 555), ("CENSUS-BLOCK", 556, 559), ("PROPERTY-USE-CODE", 560, 562),
    ("PROPERTY-FLAGS", 563, 572), ("LAST-YEAR-TAX", 601, 609), ("CURRENT-YEAR-TAX", 610, 618),
    ("BILL-STATUS-FLAG", 673, 673), ("PRIOR-YR-NET-VALUE", 683, 691)]]


def fixed_to_csv(src: Path, layout, dest: Path) -> Path:
    import csv
    with open(src, encoding="latin-1") as fh, open(dest, "w", newline="") as out:
        w = csv.writer(out)
        w.writerow([n for n, _, _ in layout])
        for line in fh:
            if line.strip():
                w.writerow([line[a - 1:a - 1 + n].strip() for _, a, n in layout])
    return dest
SALES_FILES = {
    "NJ": [NJ_STAT + f"Sales{y}.zip" for y in range(2020, 2027)] + [NJ_STAT + "YTDSR1A2027.zip"]
          + [f"https://www.nj.gov/treasury/taxation/pdf/lpt/modiv-{y}.zip" for y in range(2021, 2027)],
}
SALES_PARTS = 4
CATALOG_MAX_SECONDS = 75 * 60    # one table in a catalog group; longer ones get their own "socrata <host> <id>" group
GROUP_MAX_SECONDS = 300 * 60     # stop starting new tables after this, so the job ends before GitHub's 350-minute cut
LICENCE_PARTS = 4
SALES_MUST = r"(sale|transfer|deed|conveyance)"
SALES_SKIP = re.compile(r"(sales? tax|use tax|liquor|alcohol|cannabis|tobacco|vehicle|retail|food|vendor|ticket|"
                        r"lottery|gasoline|fuel|cigarette|business|revenue|permit|license|surplus|auction|"
                        r"equipment|meals|hotel|electric|water)", re.I)


# ---- assessment quality studies (dataset 4): states' own sales ratio studies (median ratio, COD, PRD) ----------
# Kept whole as published (many are PDF); spreadsheets also become tables. Parsed into one ranking table later.
TXC = "https://comptroller.texas.gov/taxes/property-tax/docs/"
RATIO_FILES = {
    "TX": [TXC + f"cad-summary-worksheet-{y}.xlsx" for y in range(2021, 2026)] + [TXC + f"96-1930-{y}.pdf" for y in (21, 22, 23, 24)]
          + [TXC + f"2025-final-{n}.xlsx" for n in ("confidence-interval-detail-export", "isd-self-report-export-detail",
                                                     "isd-self-report-export-summary", "isd-worksheet-export-detail",
                                                     "isd-worksheet-export-summary")],
    "KS": [f"https://www.ksrevenue.gov/pdf/{y}FinalRatioStudy.pdf" for y in range(15, 26)],
    "NC": [f"https://www.ncdor.gov/{y}salesratiobookpdf/open" for y in (2023, 2024, 2025)],
    "WV": ["https://tax.wv.gov/Documents/PropertyTax/2025/AssessmentRatioStudy.Tax-Year.2025.pdf",
           "https://tax.wv.gov/Documents/PropertyTax/2024/AssessmentRatioStudy.Tax-Year-2024.pdf",
           "https://tax.wv.gov/Documents/PropertyTax/2022/AssessmentRatioStudyTaxYear2022.pdf"],
    "AR": ["https://www.dfa.arkansas.gov/wp-content/uploads/2025_RatioStudySummaryReport.pdf"],
    "TN": ["https://www.comptroller.tn.gov/content/dam/cot/pa/documents/manualsandreports/real-estate-appraisal-ratio-reports/2025AppraisalRatioStudyReport.pdf"],
    "MD": ["https://dat.maryland.gov/SiteAssets/Pages/Ratio-Report/2025%20Ratio%20Report%20-%20Final%20signed.pdf"],
    "WA": ["https://dor.wa.gov/sites/default/files/2025-01/2024RatioReport.pdf",
           "https://dor.wa.gov/sites/default/files/2025-01/2024-ratios-2025%20taxes.pdf",
           "https://www.dor.wa.gov/sites/default/files/2024-01/2023-ratios-for-2024-taxes.pdf"],
    "ID": ["https://tax.idaho.gov/wp-content/uploads/pubs/EPB00660/EPB00660_07-20-2026.pdf"],
}
# Indiana DLGF posts each county's ratio study as a PDF (plus an approval letter); names are upper case, hyphen-joined.
IN_COUNTIES = ("ADAMS ALLEN BARTHOLOMEW BENTON BLACKFORD BOONE BROWN CARROLL CASS CLARK CLAY CLINTON CRAWFORD DAVIESS "
               "DEARBORN DECATUR DEKALB DELAWARE DUBOIS ELKHART FAYETTE FLOYD FOUNTAIN FRANKLIN FULTON GIBSON GRANT GREENE "
               "HAMILTON HANCOCK HARRISON HENDRICKS HENRY HOWARD HUNTINGTON JACKSON JASPER JAY JEFFERSON JENNINGS JOHNSON "
               "KNOX KOSCIUSKO LAGRANGE LAKE LAPORTE LAWRENCE MADISON MARION MARSHALL MARTIN MIAMI MONROE MONTGOMERY MORGAN "
               "NEWTON NOBLE OHIO ORANGE OWEN PARKE PERRY PIKE PORTER POSEY PULASKI PUTNAM RANDOLPH RIPLEY RUSH ST-JOSEPH "
               "SCOTT SHELBY SPENCER STARKE STEUBEN SULLIVAN SWITZERLAND TIPPECANOE TIPTON UNION VANDERBURGH VERMILLION VIGO "
               "WABASH WARREN WARRICK WASHINGTON WAYNE WELLS WHITE WHITLEY").split()
SLOW_HOSTS = {"IN": 8}   # seconds between downloads (in.gov refuses rapid requests)
RATIO_FILES["IN"] = [f"https://www.in.gov/dlgf/files/{y + 1}-reports/{y}-ratio-studies/{c}-{y}-RATIO-STUDY.pdf"
                     for y in (2025, 2026) for c in IN_COUNTIES]
# Big counties post the study in parts under hashed /dA/ links (e.g. LAKE-2025-RATIO-STUDY2.pdf), so read
# their DLGF county pages for the links instead of guessing names.
IN_PAGE_COUNTIES = ("hamilton", "lake", "marion", "st-joseph")


def in_ratio_page_files() -> list[str]:
    out = []
    for c in IN_PAGE_COUNTIES:
        try:
            out += [u for u in _links(f"https://www.in.gov/dlgf/county-specific-information/{c}/")
                    if "RATIO-STUDY" in u.upper() and u not in out]
        except Exception as e:  # noqa: BLE001
            print(f"  {c} county page: {type(e).__name__}")
    return out


RATIO_SOCRATA = [("data.ny.gov", "4sut-q3dt")]   # NY ORPTS assessment equity statistics (COD/PRD) by municipality


# ---- source licence terms (dataset 6): what each publisher itself says about reuse -------------------------
# Read from the source's own metadata (ArcGIS item licence / access constraints / copyright; Socrata licence and
# attribution), never guessed. A field the publisher does not fill in says "not published". Sources flagged
# "restricted" mention non-commercial use, no resale or similar limits: read them before any commercial use.
OPEN_LICENCES = re.compile(r"(public domain|cc0|creative commons|cc[- ]by|odbl|open data commons|open government|"
                           r"pddl|odc[- ]by|us government works)", re.I)
RESTRICT = re.compile(r"(non[- ]?commercial|not for (commercial|resale|sale)|may not be (sold|resold|redistributed|used for commercial)|"
                      r"resale (is )?(prohibited|not permitted)|prohibited from (selling|reselling)|"
                      r"commercial (use|purposes) (is |are )?(prohibited|not (permitted|allowed))|"
                      r"written (permission|consent)|license agreement|licensing agreement|subscription)", re.I)
ATTRIB = re.compile(r"(attribution|credit|acknowledg|cite|courtesy of)", re.I)


def licence_row(url: str, host: str, publisher, licence, link, text: str) -> dict:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    open_lic = bool(licence and OPEN_LICENCES.search(licence))
    restricted = bool(RESTRICT.search(text) or (licence and RESTRICT.search(licence)))
    if restricted:
        commercial = "restricted: read terms"
    elif open_lic:
        commercial = f"allowed under {licence}"
    else:
        commercial = "not published"
    if licence and re.search(r"(public domain|cc0|pddl)", licence, re.I):
        attribution = "not required (" + licence + ")"
    elif licence and re.search(r"(cc[- ]by|creative commons attribution|odbl|odc[- ]by)", licence, re.I):
        attribution = "required (" + licence + ")"
    elif ATTRIB.search(text):
        attribution = "requested in publisher's text"
    else:
        attribution = "not published"
    return {"source_url": url, "host": host, "publisher": publisher or "not published", "licence": licence or "not published",
            "terms_link": link or "not published", "terms_text": text[:4000] or "not published",
            "commercial_use": commercial, "attribution": attribution, "restricted": restricted,
            "checked": date.today().isoformat()}


def arcgis_terms(url: str) -> dict:
    service = re.sub(r"/\d+/?$", "", url)
    host = urllib.parse.urlparse(url).netloc
    texts, licence, publisher = [], None, None
    for target in (service + "/info/iteminfo", url):
        try:
            info = fp.get_json(target, {"f": "json"}, tries=2, timeout=60)
        except Exception:  # noqa: BLE001
            continue
        for k in ("licenseInfo", "accessInformation", "copyrightText", "description"):
            if info.get(k) and (k != "description" or RESTRICT.search(str(info[k]))):
                texts.append(str(info[k]))
        licence = licence or (info.get("licenseInfo") and re.sub(r"<[^>]+>", " ", info["licenseInfo"])[:200].strip())
        publisher = publisher or info.get("accessInformation") or info.get("owner")
    return licence_row(url, host, publisher and re.sub(r"<[^>]+>", " ", str(publisher))[:200], licence, None, " ".join(texts))


def socrata_terms(host: str, ds: str) -> dict:
    url = f"https://{host}/api/views/{ds}.json"
    try:
        v = fp.get_json(url, tries=2, timeout=60)
    except Exception:  # noqa: BLE001
        return licence_row(f"https://{host}/d/{ds}", host, None, None, None, "")
    lic = v.get("license") or {}
    text = " ".join(str(x) for x in (v.get("attribution"), (v.get("metadata") or {}).get("custom_fields"),
                                      v.get("description")) if x and (x is not v.get("description") or RESTRICT.search(str(x))))
    return licence_row(f"https://{host}/d/{ds}", host, v.get("attribution"), lic.get("name") or v.get("licenseId"),
                       lic.get("termsLink") or v.get("attributionLink"), text)


def licence_sources() -> tuple[list[str], list[tuple[str, str]]]:
    arc = set(BIG_LAYERS)
    for layers in county_layers().values():
        arc |= {v["url"] for v in layers.values()}
    text = Path(fp.__file__).read_text()
    arc |= {m for m in re.findall(r"https?://[^\s\"'<>)]+/(?:FeatureServer|MapServer)/\d+", text)}
    soc = set(SOCRATA_ALONE | PERMITS) | set(RATIO_SOCRATA)
    try:
        soc |= {(h, d) for h, d, _ in permit_datasets() + sales_datasets()}
    except Exception:  # noqa: BLE001
        pass
    return sorted(arc), sorted(soc)


# ---- combined ratio table + ranking: states whose studies are machine-readable ---------------------------
# relative_level = the study's median assessment/sale ratio divided by the level the law targets (1.0 in Texas; the
# town's stated uniform percentage in New York). Above 1 means homes are assessed higher than the target level.
# Rankings compare counties within one state only: states measure differently.
def _num(v):
    try:
        return float(str(v).replace(",", "").replace("%", "").strip())
    except ValueError:
        return None


def tx_ratio_rows(path: Path, year: int) -> list[dict]:
    import openpyxl
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    hi = next(i for i, r in enumerate(rows) if any(str(c or "").strip().upper() == "PVS YR" for c in r))
    head = [str(c or "").strip().upper() for c in rows[hi]]
    print(f"  TX {year} columns: {head}")
    def col(*pats):
        return next((i for p in pats for i, h in enumerate(head) if re.search(p, h)), None)
    c_cad, c_cat = col(r"SHRT NM", r"CAD NAME", r"COUNTY", r"^CAD$"), col(r"^CATEGORY$", r"^CAT")
    c_med, c_cod = col(r"MED_QY", r"MEDIAN", r"MED"), col(r"COEF", r"\bCOD\b", r"DISPERSION")
    c_prd = col(r"PRDF", r"\bPRD\b", r"PRICE.RELATED")
    out = []
    for r in rows[hi + 1:]:
        if c_med is None or c_cad is None or not r[c_cad]:
            continue
        med = _num(r[c_med])
        if med is None:
            continue
        med = med / 100 if med > 3 else med
        out.append({"state": "TX", "county": str(r[c_cad]).strip(), "jurisdiction": str(r[c_cad]).strip(),
                    "year": year, "property_type": str(r[c_cat]).strip() if c_cat is not None else None,
                    "median_ratio": med, "cod": _num(r[c_cod]) if c_cod is not None else None,
                    "prd": _num(r[c_prd]) if c_prd is not None else None, "target_level": 1.0,
                    "relative_level": med, "source": TXC + f"cad-summary-worksheet-{year}.xlsx"})
    return out


def ny_ratio_rows(path: Path) -> list[dict]:
    import csv
    out = []
    with open(path, newline="") as fh:
        for raw in csv.DictReader(fh):
            norm = {re.sub(r"[^a-z0-9]+", "_", k.lower()).strip("_"): v for k, v in raw.items() if k}
            def g(*words):
                return next((v for k, v in norm.items() if all(w in k for w in words)), None)
            r = {"Residential Market Value Ratio": g("residential", "market", "ratio"),
                 "Municipality Stated Uniform Percentage": g("uniform", "percent"),
                 "County": g("county"), "Municipality": next((v for k, v in norm.items() if k.startswith("municipality") and "uniform" not in k and "plan" not in k and "have" not in k), None),
                 "Survey Year": g("survey", "year"), "Residential Coefficient of Dispersion": g("residential", "dispersion"),
                 "Residential Price Related Differential": g("residential", "price", "related")}
            rar, target = _num(r.get("Residential Market Value Ratio")), _num(r.get("Municipality Stated Uniform Percentage"))
            if rar is None:
                continue
            out.append({"state": "NY", "county": r.get("County"), "jurisdiction": r.get("Municipality"),
                        "year": int(_num(r.get("Survey Year")) or 0), "property_type": "residential",
                        "median_ratio": rar / 100, "cod": _num(r.get("Residential Coefficient of Dispersion")),
                        "prd": _num(r.get("Residential Price Related Differential")),
                        "target_level": target / 100 if target else None,
                        "relative_level": rar / target if target else None,
                        "source": "https://data.ny.gov/d/4sut-q3dt"})
    return out


def ratio_ranking(rows: list[dict]) -> list[dict]:
    """Per state, the latest year: one row per county, ranked by how far above the target level homes sit."""
    from statistics import median
    out = []
    for st in sorted({r["state"] for r in rows}):
        sr = [r for r in rows if r["state"] == st and r["relative_level"] is not None]
        if st == "TX":   # single-family homes only (state category A)
            sr = [r for r in sr if re.match(r"^\s*A\b", r["property_type"] or "")] or sr
        if not sr:
            continue
        latest = max(r["year"] for r in sr)
        by = {}
        for r in sr:
            if r["year"] == latest:
                by.setdefault(r["county"], []).append(r)
        ranked = sorted(((c, median(x["relative_level"] for x in v), v) for c, v in by.items()), key=lambda t: -t[1])
        for rank, (c, lvl, v) in enumerate(ranked, 1):
            cods = [x["cod"] for x in v if x["cod"] is not None]
            out.append({"state": st, "county": c, "year": latest, "rank_in_state": rank, "counties_in_state": len(ranked),
                        "relative_level": round(lvl, 4), "median_cod": median(cods) if cods else None,
                        "jurisdictions": len(v), "note": "within-state ranking; above 1 = assessed above target level"})
    return out


def sales_datasets() -> list[tuple[str, str, str]]:
    found = catalog_datasets(("property sales", "real estate sales", "real property sales", "property transfers",
                              "deed transfers", "sales ratio", "assessor sales", "rolling sales"), SALES_MUST, SALES_SKIP)
    return sorted((h, d, n) for (h, d), n in found.items()
                  if (h, d) not in PERMITS and (h, d) not in SOCRATA_ALONE and (h, d) not in SALES_LEFT_OUT)


# Too big for a 350-minute job and not real sales: Cook's archived experimental "comparables" (94M model pairs).
SALES_LEFT_OUT = {("datacatalog.cookcountyil.gov", "nkgs-v4fc")}


def sales_files(st: str) -> list[str]:
    if st == "FL":
        year = date.today().year if date.today().month >= 11 else date.today().year - 1
        for folder in (f"Tax Roll Data Files/SDF/{year}F", f"Tax Roll Data Files/SDF/{year}P",
                       f"Tax Roll Data Files/SDF/{year - 1}F"):
            try:
                files = fp.fl_folder(folder)
            except Exception:  # noqa: BLE001
                continue
            if files:
                print(f"  FL sale files: {len(files)} in {folder}")
                return [fp.FL_PORTAL + urllib.parse.quote(p) for p in sorted(files.values())]
        raise RuntimeError("no FL sale data file folder answered")
    return SALES_FILES[st]


SOCRATA_ALONE = {(urllib.parse.urlparse(base).netloc, ds) for base, ids in (
    (getattr(fp, "COOK", ""), ["uzyt-m557", "x54s-btds", "3r7i-mrz4", "3723-97qp", "nj4t-kc8j", "wvhk-k5uv"]),
    (getattr(fp, "WCAD", ""), ["ij43-xknu", "4kxj-e8c3"])) if base for ds in ids}
SOCRATA_ALONE |= {("data.sf.gov", "wv5m-vpq2")}   # San Francisco assessor historical secured rolls (private archive only)


# ---- condition, quality, remodel and permit files (county assessor exports) ---------------------------------
CONDITION_STATES = ("OH", "CA")
# Files uploaded to the bucket by hand, with the terms they came with. PRIVATE ONLY: never the site, checker or repo.
UPLOADED = {"CobbCLT.csv": ("Cobb County GA parcels",
                            "Emailed by Cobb County Tax Assessor Dec 2026: no redistribution, no derivative works, "
                            "no use in a commercial product or service. Private archive only (Will, Dec 18 2026).")}
# City building permit layers published on ArcGIS Online (item id, layer); the service URL is read from the item.
PERMIT_ITEMS = [("Columbus OH", "f7a785b863454d96a0fe3f5aa5368e7d", 0),   # Building & Zoning Services, 2010-, nightly
                ("Cleveland OH", "c08ddeaf2d1e41679a03103ff4e9fe17", 0)]  # Building & Housing, issued since 2015, weekly
SB_ARC = "https://arc.sbcounty.gov/wp-content/uploads/sites/70/arcforms/"
# San Bernardino CA assessor's free files (no fee, login or agreement on arc.sbcounty.gov/property-information):
# property characteristics (quality class, size, year), annual secured roll, monthly secured roll. Situs addresses
# are blanked in every row (Gov. Code 7928.205; checked Dec 18 2026), so they join to the parcel layer by number.
CONDITION_FILES = {"CA": [SB_ARC + "PIMSPropertyCharacteristics_20260617_7928_205.zip",
                          SB_ARC + "npp.cdrom_.publicuc.sec_.a.zip", SB_ARC + "Secured-Roll.zip"]}
CONDITION_HOSTS = {"franklincountyauditor.com": "Franklin", "sbcounty.gov": "San Bernardino"}
FRANKLIN_OUT = "https://apps.franklincountyauditor.com/Outside_User_Files/"


def _links(url: str) -> list[str]:
    with _real_urlopen(urllib.request.Request(url, headers=fp.UA), timeout=120) as r:
        html = r.read().decode("utf-8", "replace")
    return [urllib.parse.urljoin(url, h) for h in re.findall(r'href="([^"]+)"', html, re.I)]


def franklin_appraisal_urls() -> list[str]:
    """Franklin County auditor's newest monthly appraisal export: dwelling (condition, grade, remodel year),
    building, improvement, land, parcel, permit and sales tables, as one tab-delimited zip."""
    for year in (date.today().year, date.today().year - 1):
        try:
            folders = sorted(u for u in _links(f"{FRANKLIN_OUT}{year}/") if "Appraisal" in urllib.parse.unquote(u))
        except Exception:  # noqa: BLE001
            continue
        if folders:
            files = _links(folders[-1])
            tab = [u for u in files if u.lower().endswith("tab-delimited.zip")]
            return tab or [u for u in files if u.lower().endswith(".xlsx")]
    return []


def condition_files(st: str) -> list[str]:
    out = list(CONDITION_FILES.get(st, []))
    if st == "OH":
        for fn in (franklin_appraisal_urls,):
            try:
                out += fn()
            except Exception as e:  # noqa: BLE001
                print(f"  {fn.__name__}: FAILED {type(e).__name__}")
    return out



def groups() -> list[str]:
    out = [f"layer {i + 1}/{parts} {st}" for url, (st, parts) in BIG_LAYERS.items() for i in range(parts)]
    out += [MN_LOCAL_PREFIX + name for name in mn_local_jobs(Path("unused"))]
    out += [f"socrata {host} {ds}" for host, ds in sorted(SOCRATA_ALONE | PERMITS)]
    out += [f"permits {i + 1}/{PERMIT_PARTS}" for i in range(PERMIT_PARTS)]
    out.append("appeal rules")
    out += [f"sales {st}" for st in ("FL", *SALES_FILES)]
    out += [f"sales {i + 1}/{SALES_PARTS}" for i in range(SALES_PARTS)]
    out += [f"ratio {st}" for st in ("NY", *RATIO_FILES)]
    out.append("ratio ranking")
    out += [f"condition {st}" for st in CONDITION_STATES]
    out += [f"licence terms {i + 1}/{LICENCE_PARTS}" for i in range(LICENCE_PARTS)]
    out.append("extras")
    out.append("permits arcgis")
    out.append("uploaded")
    out += [f"reference {st}" for st in STATE_FIPS]
    out += [f"flood {st}" for st in STATE_FIPS]
    for st, layers in county_layers().items():   # county-by-county states (archive/county_layers/<ST>.json)
        if not layers:
            continue
        unique = {v["url"]: v["count"] for v in layers.values()}
        parts = max(1, -(-sum(unique.values()) // 1_500_000))
        out += [f"counties {i + 1}/{parts} {st}" for i in range(parts)]
    out += sorted(n for n in fp.STANDALONE if n not in ("Ramsey", "Goodhue"))
    return out


def run_importers(group: str, folder: Path) -> Recorder:
    """Run the checker's own importer(s) for a group with the recorder on; their slim output is thrown away."""
    rec = Recorder(folder / "files")
    sink = folder / "slim.jsonl"
    jobs = []
    if group.startswith(MN_LOCAL_PREFIX):
        jobs.append((group, lambda: mn_local_jobs(sink)[group[len(MN_LOCAL_PREFIX):]]()))
    else:
        jobs.append((group, lambda: fp.STANDALONE[group](sink)))
    urllib.request.urlopen = rec
    try:
        for name, job in jobs:
            try:
                job()
                print(f"  importer {name}: ok")
            except Exception as e:  # noqa: BLE001 - one source failing must not stop the rest
                print(f"  importer {name}: FAILED {type(e).__name__}: {str(e)[:200]}")
    finally:
        urllib.request.urlopen = _real_urlopen
        sink.unlink(missing_ok=True)
    return rec


def archive_group(group: str, work: Path, store: Store) -> dict:
    today = date.today().isoformat()
    group_stop = time.monotonic() + GROUP_MAX_SECONDS   # leave room to save before the 350-minute job limit
    work.mkdir(parents=True, exist_ok=True)
    entries = []

    def table(source_name: str, url: str, src: Path, kind: str, extra: dict) -> None:
        pq = work / (src.name + ".parquet")
        info = to_parquet(src, pq, kind)
        entry = {"source": source_name, "url": url, "kind": "table", **extra}
        if info:
            # stored by content, so a month with no changes costs no extra space
            digest = sha256(pq)
            key = f"tables/{slug(source_name)}/{digest[:20]}.parquet"
            fresh = not store.has(key)
            if fresh:
                store.put(pq, key)
            entry.update(info, key=key, sha256=digest, new=fresh)
            pq.unlink()
        else:   # keep the gzipped original when it will not convert
            key = f"tables/{slug(source_name)}/{today}{''.join(src.suffixes)}"
            store.put(src, key)
            entry.update(key=key, bytes=src.stat().st_size)
        entries.append(entry)
        print(f"  {source_name}: {entry.get('rows', '?')} rows, {len(entry.get('columns', []))} columns, "
              f"{entry['bytes'] / 1e6:.1f} MB")

    def keep_file(source: str, url: str, path: Path, size: int) -> None:
        digest = sha256(path)
        key = f"raw/{digest}{path.suffix}"
        fresh = not store.has(key)
        if fresh:
            store.put(path, key)
        entries.append({"source": source, "url": url, "kind": "file", "key": key, "bytes": size,
                        "sha256": digest, "new": fresh})
        print(f"  file {Path(urllib.parse.urlparse(url).path).name}: {size / 1e6:.1f} MB"
              f"{'' if fresh else ' (already stored)'}")
        kind = sniff_kind(path)
        members = zip_tables(path, work) if kind == "zip" else (
            [(path.name, path)] if kind == "csv" else sheet_tables(path, work) if kind == "xlsx"
            else sqlite_tables(path, work) if kind == "sqlite" else [])
        for member, csv in members:
            nj_layout = None
            if source.startswith("NJ "):
                nj_layout = (SR1A_LAYOUT if re.search(r"(sales\d{4}|sr1a)", member, re.I)
                             else MODIV_LAYOUT if re.search(r"\d{2}re\.txt$", member, re.I) else None)
            if nj_layout:
                fixed = csv.with_suffix(".fields.csv")
                fixed_to_csv(csv, nj_layout, fixed)
                csv.unlink(missing_ok=True)
                csv = fixed
            table(f"{source} {member}", url + "#" + member, csv, "csv", {})
            if csv != path:
                csv.unlink(missing_ok=True)
        path.unlink(missing_ok=True)

    m = re.match(r"layer (\d+)/(\d+) ([A-Z]{2})$", group)
    ref = re.match(r"reference ([A-Z]{2})$", group)
    flood = re.match(r"flood ([A-Z]{2})$", group)
    cm = re.match(r"counties (\d+)/(\d+) ([A-Z]{2})$", group)
    sm = re.match(r"socrata (\S+) (\S+)$", group)
    pm = re.match(r"permits (\d+)/(\d+)$", group)
    salm = re.match(r"sales (\d+)/(\d+)$", group)
    salf = re.match(r"(sales|ratio|condition) ([A-Z]{2})$", group)
    if group == "ratio ranking":
        rows = []
        ny = work / "ny-equity.csv"
        try:
            dump_socrata("data.ny.gov", "4sut-q3dt", ny)
            rows += ny_ratio_rows(ny)
        except Exception as e:  # noqa: BLE001
            print(f"  NY ratios: FAILED {type(e).__name__} {str(e)[:150]}")
        for y in range(2021, 2026):
            dest = work / f"tx-{y}.xlsx"
            try:
                with _real_urlopen(urllib.request.Request(TXC + f"cad-summary-worksheet-{y}.xlsx", headers=fp.UA), timeout=300) as r, open(dest, "wb") as fh:
                    shutil.copyfileobj(r, fh)
                rows += tx_ratio_rows(dest, y)
            except Exception as e:  # noqa: BLE001
                print(f"  TX {y} ratios: FAILED {type(e).__name__} {str(e)[:150]}")
        print(f"  ratio rows: {sum(r['state'] == 'NY' for r in rows)} NY, {sum(r['state'] == 'TX' for r in rows)} TX")
        for name, data in (("ratio studies combined", rows), ("ratio county ranking", ratio_ranking(rows))):
            dest = work / f"{slug(name)}.jsonl"
            dest.write_text("".join(json.dumps(r) + "\n" for r in data))
            if data:
                table(name, "built from state ratio studies", dest, "json", {})
            dest.unlink(missing_ok=True)
        for r in ratio_ranking(rows):
            if r["rank_in_state"] <= 5:
                print(f"  top {r['state']} {r['rank_in_state']}: {r['county']} {r['relative_level']} ({r['year']})")
    elif group.startswith("licence terms "):
        part, parts = map(int, group.split()[-1].split("/"))
        arc, soc = licence_sources()
        items = [("a", u) for u in arc] + [("s", x) for x in soc]
        dest = work / "licence-terms.jsonl"
        n = 0
        with open(dest, "w") as fh:
            for i, (k, x) in enumerate(items):
                if i % parts != part - 1:
                    continue
                fh.write(json.dumps(arcgis_terms(x) if k == "a" else socrata_terms(*x)) + "\n")
                n += 1
            if part == 1:   # file sources reviewed by hand (terms.json)
                for pattern, v in json.loads((Path(__file__).parent / "terms.json").read_text()).items():
                    if pattern.startswith("_") or not isinstance(v, dict):
                        continue
                    fh.write(json.dumps({"source_url": pattern, "host": pattern.split("/")[0],
                                         "publisher": v.get("publisher") or "not published",
                                         "licence": v.get("licence") or "not published",
                                         "terms_link": v.get("terms_link") or "not published",
                                         "terms_text": v.get("note") or "not published",
                                         "commercial_use": v.get("commercial_use") or "not published",
                                         "attribution": v.get("attribution") or "not published",
                                         "restricted": bool(v.get("restricted")),
                                         "checked": v.get("checked") or "not checked (first-pass note)"}) + "\n")
                    n += 1
        print(f"  licence terms: {n} sources read")
        table(f"licence terms part {part} of {parts}", "metadata of each source", dest, "json", {})
        dest.unlink(missing_ok=True)
    elif salf:
        kind, st = salf.groups()
        urls = (sales_files(st) if kind == "sales" else condition_files(st) if kind == "condition"
                else RATIO_FILES.get(st, []))
        if kind == "ratio" and st == "IN":
            urls = urls + in_ratio_page_files()
        if kind == "ratio" and st == "NY":
            urls = []
            for host, ds in RATIO_SOCRATA:
                dest = work / f"{ds}.csv"
                info = dump_socrata(host, ds, dest)
                table(f"ratio NY {host} {ds}", info["url"], dest, "csv", {})
                dest.unlink(missing_ok=True)
        for i, url in enumerate(urls):
            name = Path(urllib.parse.urlparse(url).path).name
            if kind == "condition":   # say whose file it is (county exports have generic names)
                name = next((c for h, c in CONDITION_HOSTS.items() if h in url), "") + " " + name
            dest = work / f"{i:03d}-{slug(name)[:60]}{Path(name).suffix.lower()}"
            try:
                for attempt in range(4):   # some state sites refuse connections when hit quickly: pace and retry
                    try:
                        if st in SLOW_HOSTS:
                            time.sleep(SLOW_HOSTS[st])
                        with _real_urlopen(urllib.request.Request(url, headers=fp.UA), timeout=900) as r, \
                                open(dest, "wb") as fh:
                            shutil.copyfileobj(r, fh, 1 << 20)
                        break
                    except urllib.error.URLError as e:
                        if isinstance(e, urllib.error.HTTPError) or attempt == 3:
                            raise
                        time.sleep(60 * (attempt + 1))
                keep_file(f"{st} {kind} {name}", url, dest, dest.stat().st_size)
            except Exception as e:  # noqa: BLE001
                print(f"  {name}: FAILED {type(e).__name__} {str(e)[:150]}")
                dest.unlink(missing_ok=True)
    elif salm:
        part, parts = int(salm.group(1)) - 1, int(salm.group(2))
        for i, (host, ds, name) in enumerate(sales_datasets()):
            if i % parts != part:
                continue
            if time.monotonic() > group_stop:
                print(f"  sales {host} {ds}: SKIPPED (job time budget used; next run)")
                continue
            dest = work / f"{ds}.csv"
            print(f"  sales {host} {ds}: start")
            try:
                info = dump_socrata(host, ds, dest, max_seconds=CATALOG_MAX_SECONDS)
                table(f"sales {host} {ds}", info["url"], dest, "csv", {"title": name[:120]})
            except Exception as e:  # noqa: BLE001
                print(f"  sales {host} {ds}: FAILED {type(e).__name__} {str(e)[:150]}")
            dest.unlink(missing_ok=True)
    elif group == "appeal rules":
        dest = work / "appeal-rules.jsonl"
        with open(dest, "w") as fh:
            for f in sorted((Path(__file__).parent / "appeal_rules").glob("*.json")):
                for row in appeal_rows(json.loads(f.read_text()), f.stem):
                    fh.write(json.dumps(row) + "\n")
        table("appeal rules", "repo:archive/appeal_rules", dest, "json", {})
        dest.unlink(missing_ok=True)
    elif pm:
        part, parts = int(pm.group(1)) - 1, int(pm.group(2))
        for i, (host, ds, name) in enumerate(permit_datasets()):
            if i % parts != part:
                continue
            if time.monotonic() > group_stop:
                print(f"  permits {host} {ds}: SKIPPED (job time budget used; next run)")
                continue
            dest = work / f"{ds}.csv"
            print(f"  permits {host} {ds}: start")
            try:
                info = dump_socrata(host, ds, dest, max_seconds=CATALOG_MAX_SECONDS)
                table(f"permits {host} {ds}", info["url"], dest, "csv", {"title": name[:120]})
            except Exception as e:  # noqa: BLE001
                print(f"  permits {host} {ds}: FAILED {type(e).__name__} {str(e)[:150]}")
            dest.unlink(missing_ok=True)
    elif sm:
        host, ds = sm.groups()
        dest = work / f"{ds}.csv"
        info = dump_socrata(host, ds, dest)
        table(f"{host} {ds}", info["url"], dest, "csv", {})
        dest.unlink(missing_ok=True)
    elif cm:
        part, parts, st = int(cm.group(1)) - 1, int(cm.group(2)), cm.group(3)
        seen, names = set(), []
        for county, info in sorted(county_layers().get(st, {}).items()):   # a regional layer can serve several counties
            if info["url"] not in seen:
                seen.add(info["url"])
                names.append((county, info))
        for i, (county, info) in enumerate(names):
            if i % parts != part:
                continue
            dest = work / f"{slug(county)}-{st}.jsonl.gz"
            try:
                table(f"{county} {st} parcels", info["url"], dest, "json", dump_layer(info["url"], dest))
            except Exception as e:  # noqa: BLE001
                print(f"  {county} {st}: FAILED {type(e).__name__} {str(e)[:150]}")
            dest.unlink(missing_ok=True)
    elif group == "uploaded":
        # Files Will put in the bucket by hand (Cloudflare dashboard): tabled where they sit, never moved or deleted.
        for key, (label, terms) in UPLOADED.items():
            if not store.has(key):
                print(f"  {key}: not in the bucket yet")
                continue
            dest = work / Path(key).name
            store._aws("s3", "cp", "--only-show-errors", f"s3://{store.bucket}/{key}", str(dest))
            table(label, f"r2://{key}", dest, "csv", {"terms": terms, "private_only": True})
            dest.unlink(missing_ok=True)
    elif group == "permits arcgis":
        for label, item, lyr in PERMIT_ITEMS:
            dest = work / f"{slug(label)}.jsonl.gz"
            try:
                with _real_urlopen(urllib.request.Request(
                        f"https://www.arcgis.com/sharing/rest/content/items/{item}?f=json", headers=fp.UA), timeout=120) as r:
                    url = json.load(r)["url"].rstrip("/")
                url = url if re.search(r"/\d+$", url) else f"{url}/{lyr}"
                table(f"{label} permits", url, dest, "json", dump_layer(url, dest))
            except Exception as e:  # noqa: BLE001
                print(f"  {label}: FAILED {type(e).__name__} {str(e)[:150]}")
            dest.unlink(missing_ok=True)
    elif group == "extras":
        extras_group(work, store, entries, table)
    elif flood:
        st = flood.group(1)
        dest = work / f"flood-{st}.jsonl.gz"
        info = dump_layer(NFHL_ZONES, dest, where=f"DFIRM_ID LIKE '{STATE_FIPS[st]}%'")
        table(f"FEMA flood zones {st}", NFHL_ZONES, dest, "json", info)
        dest.unlink(missing_ok=True)
    elif ref:
        reference_group(ref.group(1), work, store, entries, table)
    elif m:
        part, parts, st = int(m.group(1)) - 1, int(m.group(2)), m.group(3)
        url = next(u for u, (s, p) in BIG_LAYERS.items() if s == st and p == parts)
        dest = work / f"{st}-statewide-{part + 1}.jsonl.gz"
        info = dump_layer(url, dest, part, parts)
        table(f"{st} statewide parcels part {part + 1} of {parts}", url, dest, "json", info)
        dest.unlink(missing_ok=True)
    else:
        rec = run_importers(group, work)
        for url in rec.layers:
            name = f"{group} {url.split('/rest/services/')[-1]}"
            dest = work / f"{slug(name)}.jsonl.gz"
            try:
                info = dump_layer(url, dest)
                table(name, url, dest, "json", info)
            except Exception as e:  # noqa: BLE001
                print(f"  layer FAILED {url}: {type(e).__name__}: {str(e)[:200]}")
            dest.unlink(missing_ok=True)
        for host, ds in rec.socrata:
            dest = work / f"{slug(group)}-{ds}.csv"
            try:
                info = dump_socrata(host, ds, dest)
                table(f"{group} {host} {ds}", info["url"], dest, "csv", {})
            except Exception as e:  # noqa: BLE001
                print(f"  open-data table FAILED {host}/{ds}: {type(e).__name__}")
            dest.unlink(missing_ok=True)
        for f in rec.files:
            keep_file(group, f["url"], Path(f["path"]), f["bytes"])
    manifest = {"group": group, "state": state_of(group), "date": today,
                "uploaded": bool(store.live), "bytes": store.bytes, "entries": entries}
    path = work / "manifest.json"
    path.write_text(json.dumps(manifest, indent=1))
    store.put(path, f"manifests/{today}/{slug(group)}.json")
    return manifest


VALUE_HINT = re.compile(r"(VAL|ASSESS|APPR|MARKET|EMV|PRICE|SALE|TAX|BLD|SQ|AREA|YEAR|YR)", re.I)


def probe() -> None:
    """One line per candidate statewide layer: does it answer, how many records, how many columns, which look like
    values/sales/size. Column names only, never records."""
    cands = {k: v for k, v in json.loads((Path(__file__).parent / "us_candidates.json").read_text()).items() if k != "_how"}
    out = ["| state | answers | records | columns | value/sale/size columns |", "|---|---|---|---|---|"]
    todo = []
    for st, url in cands.items():            # a service URL (no layer number) stands for each of its first layers
        try:
            meta = fp.get_json(url, {"f": "json"}, tries=2)
            if not meta.get("fields") and meta.get("layers"):
                todo += [(f"{st} /{l['id']} {l.get('name', '')[:30]}", f"{url}/{l['id']}") for l in meta["layers"][:6]]
                continue
        except Exception:  # noqa: BLE001
            pass
        todo.append((st, url))
    for st, url in todo:
        try:
            meta = fp.get_json(url, {"f": "json"}, tries=2)
            fields = [f["name"] for f in meta.get("fields", [])]
            count = fp.get_json(url + "/query", {"where": "1=1", "returnCountOnly": "true", "f": "json"}, tries=2).get("count")
            hints = [f for f in fields if VALUE_HINT.search(f)]
            out.append(f"| {st} | yes | {count} | {len(fields)} | {', '.join(hints[:15])} |")
        except Exception as e:  # noqa: BLE001
            out.append(f"| {st} | no: {type(e).__name__} {str(e)[:80]} | | | |")
        print(out[-1], flush=True)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text("\n".join(out) + "\n")


STATE_NAMES = {"IN": "Indiana", "MT": "Montana", "MD": "Maryland", "NY": "New York", "IA": "Iowa", "TN": "Tennessee",
               "AK": "Alaska", "KY": "Kentucky", "PA": "Pennsylvania", "RI": "Rhode Island", "ME": "Maine",
               "NM": "New Mexico", "NE": "Nebraska", "SC": "South Carolina", "GA": "Georgia", "MS": "Mississippi",
               "WY": "Wyoming", "AL": "Alabama", "AZ": "Arizona", "CA": "California", "ID": "Idaho", "KS": "Kansas",
               "LA": "Louisiana", "MI": "Michigan", "MO": "Missouri", "NV": "Nevada", "OK": "Oklahoma", "OR": "Oregon",
               "SD": "South Dakota", "DC": "District of Columbia"}


def discover() -> None:
    """Search ArcGIS Online for public statewide parcel services in states not covered yet; print candidates."""
    for st, name in STATE_NAMES.items():
        q = f'(parcels OR parcel) AND ("{name}") AND (statewide OR state) AND type:"Feature Service"'
        try:
            data = fp.get_json("https://www.arcgis.com/sharing/rest/search",
                               {"q": q, "f": "json", "num": 8, "sortField": "numviews", "sortOrder": "desc"}, tries=2)
        except Exception as e:  # noqa: BLE001
            print(f"{st}: search failed {type(e).__name__}")
            continue
        for r in data.get("results", []):
            print(f"{st}\t{r.get('title')}\t{r.get('url')}\t{r.get('owner')}\tviews={r.get('numViews')}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="print the groups as a JSON list and stop")
    ap.add_argument("--probe", action="store_true", help="check each statewide layer in us_candidates.json and stop")
    ap.add_argument("--discover", action="store_true", help="search ArcGIS Online for statewide parcel services")
    ap.add_argument("--group")
    ap.add_argument("--work", type=Path, default=Path("archive-work"))
    ap.add_argument("--upload", action="store_true", help="send to R2 (needs R2_ACCOUNT_ID and AWS_* keys)")
    args = ap.parse_args()
    if args.list:
        print(json.dumps(groups()))
        return
    if args.probe:
        probe()
        return
    if args.discover:
        discover()
        return
    store = Store(args.upload)
    missing = [k for k in ("R2_ACCOUNT_ID", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_BUCKET", "CENSUS_API_KEY")
               if not os.environ.get(k)]
    print(f"{args.group}: {'uploading to R2' if store.live else 'measuring only (no R2 keys)'}; secrets not set: {missing or 'none'}")
    result = archive_group(args.group, args.work, store)
    print(f"{args.group}: {len(result['entries'])} items, {result['bytes'] / 1e6:.1f} MB")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as fh:
            fh.write(f"### {args.group}\n\n| item | rows | columns | MB |\n|---|---|---|---|\n")
            for e in result["entries"]:
                fh.write(f"| {e['source'] if e['kind'] == 'table' else Path(urllib.parse.urlparse(e['url']).path).name} "
                         f"| {e.get('rows', '')} | {len(e.get('columns', []))} | {e['bytes'] / 1e6:.1f} |\n")
            fh.write(f"\n**Total {result['bytes'] / 1e6:.1f} MB**\n")


if __name__ == "__main__":
    main()
