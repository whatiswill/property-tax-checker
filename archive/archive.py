"""Full-record property archive: keep everything each public source publishes, not just what the checker needs.

The checker's importers in fetch_parcels.py read only about ten columns of houses and condos. This script runs
the same importers with a recorder switched on, so every file they download is kept whole, and every map layer
they query is downloaded again with ALL columns, ALL property types and the parcel outline. The results go to a
private Cloudflare R2 bucket, never to the git repo or the website:

    raw/<sha256>.<ext>                         each downloaded file, stored once however often it is seen
    tables/<source>/<YYYY-MM-DD>.parquet       each map layer / open-data table, one snapshot per run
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
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fetch_parcels as fp  # noqa: E402

_real_urlopen = urllib.request.urlopen

# Statewide layers are far too big to download once per county, so each gets its own jobs, split by object id.
# Every per-county importer that queries one of them is skipped by the recorder.
BIG_LAYERS = {
    fp.SERVICE: ("MN", 6),
    fp.OHIO_PARCELS: ("OH", 8),
    "https://services9.arcgis.com/Gh9awoU677aKree0/arcgis/rest/services/Florida_Statewide_Cadastral/FeatureServer/0": ("FL", 16),
}
# Reference layers that are not property records (census place outlines used to name towns).
SKIP_HOSTS = {"tigerweb.geo.census.gov"}
SMALL = 1 << 20  # text responses under 1 MB (folder listings, web pages) are not worth keeping


def state_of(group: str) -> str:
    m = re.search(r"\b([A-Z]{2})$", group)
    return m.group(1) if m else "MN"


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
            if base and host not in SKIP_HOSTS and base not in BIG_LAYERS:
                self.layers.setdefault(base)
            return _real_urlopen(req, *args, **kwargs)
        if socrata_id(url):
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

def layer_windows(url: str, oid: str, page: int) -> list[tuple[int, int]]:
    """Object-id ranges of about `page` records each that together cover the whole layer. Uses the exact id list
    when the server returns all of it; some servers cap that list (Florida's stops at 1,000,000), so then the id
    span from the layer's lowest to highest id is cut into equal windows instead."""
    count = fp.get_json(url + "/query", {"where": "1=1", "returnCountOnly": "true", "f": "json"}).get("count") or 0
    try:
        ids = sorted(fp.get_json(url + "/query", {"where": "1=1", "returnIdsOnly": "true", "f": "json"}).get("objectIds") or [])
    except Exception:  # noqa: BLE001 - some servers refuse a very long id list
        ids = []
    if ids and len(ids) >= count:
        return [(ids[i], ids[min(i + page, len(ids)) - 1]) for i in range(0, len(ids), page)]
    stats = fp.get_json(url + "/query", {"where": "1=1", "f": "json", "outStatistics": json.dumps([
        {"statisticType": "min", "onStatisticField": oid, "outStatisticFieldName": "lo"},
        {"statisticType": "max", "onStatisticField": oid, "outStatisticFieldName": "hi"}])})
    a = stats["features"][0]["attributes"]
    lo, hi = int(a.get("lo") or a.get("LO")), int(a.get("hi") or a.get("HI"))
    return [(x, min(x + page - 1, hi)) for x in range(lo, hi + 1, page)]


def dump_layer(url: str, dest: Path, part: int = 0, parts: int = 1) -> dict:
    """Every column of every record (one slice of `parts` if split), with the outline in lon/lat, as gzipped
    JSON lines. Returns a summary without any record contents."""
    meta = fp.get_json(url, {"f": "json"})
    oid = meta.get("objectIdField") or next(
        (f["name"] for f in meta.get("fields", []) if f.get("type") == "esriFieldTypeOID"), "OBJECTID")
    has_geom = bool(meta.get("geometryType"))
    page = max(100, min(1000, meta.get("maxRecordCount") or 1000))
    windows = layer_windows(url, oid, page)
    if parts > 1:
        size = -(-len(windows) // parts)
        windows = windows[part * size:(part + 1) * size]
    n = 0
    columns: dict[str, None] = {}
    todo = list(reversed(windows))
    with gzip.open(dest, "wt", compresslevel=6) as fh:
        while todo:
            lo, hi = todo.pop()
            params = {"where": f"{oid} >= {lo} AND {oid} <= {hi}", "outFields": "*",
                      "returnGeometry": "true" if has_geom else "false", "f": "json"}
            if has_geom:
                params.update({"outSR": 4326, "geometryPrecision": 6})
            try:
                data = fp.get_json(url + "/query", params)
                if data.get("exceededTransferLimit") and hi - lo >= 20:
                    raise OverflowError
            except Exception:
                if hi - lo >= 20:   # too much at once (big outlines, server limit): split the window and retry
                    mid = (lo + hi) // 2
                    todo += [(mid + 1, hi), (lo, mid)]
                    continue
                raise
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
            "copyright": (meta.get("copyrightText") or "")[:500], "windows": len(windows)}


def dump_socrata(host: str, dataset: str, dest: Path) -> dict:
    url = f"https://{host}/api/views/{dataset}/rows.csv?accessType=DOWNLOAD"
    with _real_urlopen(urllib.request.Request(url, headers=fp.UA), timeout=7200) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    return {"url": url}


# ---- tables -----------------------------------------------------------------------------------------------

def to_parquet(src: Path, dest: Path, kind: str) -> dict | None:
    """Turn JSON lines or a CSV into a compressed Parquet table (a format any database or spreadsheet tool opens)."""
    import duckdb
    reader = {"json": "read_json('{p}', format='newline_delimited', sample_size=-1, union_by_name=true{x})",
              "csv": "read_csv('{p}', sample_size=-1, ignore_errors=true{x})"}[kind]
    p = str(src).replace("'", "''")
    for extra in ("", ", all_varchar=true") if kind == "csv" else ("", ", maximum_depth=1"):
        try:
            con = duckdb.connect()
            con.execute("SET memory_limit='5GB'; SET preserve_insertion_order=false")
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
    except zipfile.BadZipFile:
        pass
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


# ---- groups -----------------------------------------------------------------------------------------------

MN_LOCAL = "MN local sources"


def groups() -> list[str]:
    out = [f"layer {i + 1}/{parts} {st}" for url, (st, parts) in BIG_LAYERS.items() for i in range(parts)]
    out.append(MN_LOCAL)
    out += sorted(n for n in fp.STANDALONE if n not in ("Ramsey", "Goodhue"))
    return out


def run_importers(group: str, folder: Path) -> Recorder:
    """Run the checker's own importer(s) for a group with the recorder on; their slim output is thrown away."""
    rec = Recorder(folder / "files")
    sink = folder / "slim.jsonl"
    jobs = []
    if group == MN_LOCAL:
        jobs += [("Ramsey", lambda: fp.STANDALONE["Ramsey"](sink)), ("Goodhue", lambda: fp.STANDALONE["Goodhue"](sink))]
        for county, srcs in fp.EXTRAS.items():
            for src in srcs:
                jobs.append((src["city"], lambda src=src: fp.fetch_extra(src, open(sink, "w"))))
        jobs.append(("Becker", lambda: fp.fetch_becker(open(sink, "w"))))
        for county, args in fp.COUNTY_LAYERS.items():
            jobs.append((county, lambda args=args: fp.fetch_layer(open(sink, "w"), *args)))
        jobs.append(("Stearns", lambda: fp.fetch_stearns(open(sink, "w"))))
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
    work.mkdir(parents=True, exist_ok=True)
    entries = []

    def table(source_name: str, url: str, src: Path, kind: str, extra: dict) -> None:
        key = f"tables/{slug(source_name)}/{today}.parquet"
        pq = work / (src.name + ".parquet")
        info = to_parquet(src, pq, kind)
        entry = {"source": source_name, "url": url, "kind": "table", **extra}
        if info:
            store.put(pq, key)
            entry.update(info, key=key)
            pq.unlink()
        else:   # keep the gzipped original when it will not convert
            key = f"tables/{slug(source_name)}/{today}{''.join(src.suffixes)}"
            store.put(src, key)
            entry.update(key=key, bytes=src.stat().st_size)
        entries.append(entry)
        print(f"  {source_name}: {entry.get('rows', '?')} rows, {len(entry.get('columns', []))} columns, "
              f"{entry['bytes'] / 1e6:.1f} MB")

    m = re.match(r"layer (\d+)/(\d+) ([A-Z]{2})$", group)
    if m:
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
            path = Path(f["path"])
            digest = sha256(path)
            key = f"raw/{digest}{path.suffix}"
            fresh = not store.has(key)
            if fresh:
                store.put(path, key)
            entries.append({"source": group, "url": f["url"], "kind": "file", "key": key, "bytes": f["bytes"],
                            "sha256": digest, "new": fresh})
            print(f"  file {Path(urllib.parse.urlparse(f['url']).path).name}: {f['bytes'] / 1e6:.1f} MB"
                  f"{'' if fresh else ' (already stored)'}")
            members = zip_tables(path, work) if path.suffix == ".zip" else (
                [(path.name, path)] if path.suffix == ".csv" else [])
            for member, csv in members:
                table(f"{group} {member}", f["url"] + "#" + member, csv, "csv", {})
                if csv != path:
                    csv.unlink(missing_ok=True)
            path.unlink(missing_ok=True)
    manifest = {"group": group, "state": state_of(group) if not m else m.group(3), "date": today,
                "uploaded": bool(store.live), "bytes": store.bytes, "entries": entries}
    path = work / "manifest.json"
    path.write_text(json.dumps(manifest, indent=1))
    store.put(path, f"manifests/{today}/{slug(group)}.json")
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="print the groups as a JSON list and stop")
    ap.add_argument("--group")
    ap.add_argument("--work", type=Path, default=Path("archive-work"))
    ap.add_argument("--upload", action="store_true", help="send to R2 (needs R2_ACCOUNT_ID and AWS_* keys)")
    args = ap.parse_args()
    if args.list:
        print(json.dumps(groups()))
        return
    store = Store(args.upload)
    print(f"{args.group}: {'uploading to R2' if store.live else 'measuring only (no R2 keys)'}")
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
