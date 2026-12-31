"""Which stored tables carry home condition, quality/grade, remodel or effective-year fields, and permits.

Reads every dated catalog in R2 (column names only) and prints, per state, the sources and the matching column
names. Public repo: prints column names and counts only, never values.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

KINDS = {
    "condition": re.compile(r"(^|[^a-z])(cond|condition|cdu|phys_?cond|physical_?cond)", re.I),
    "quality/grade": re.compile(r"(quality|grade|^qual|[^a-z]qual|bldg_?class|building_?class|construction_?class)", re.I),
    "remodel/renovation": re.compile(r"(remod|renov|rehab|yr_?remod|year_?remod|addition_?yr|updated_?year)", re.I),
    "effective year": re.compile(r"(eff(ective)?_?(yr|year|age)|effyr|yr_?eff)", re.I),
    "permit": re.compile(r"(permit)", re.I),
}


def main() -> None:
    work = Path(sys.argv[1] if len(sys.argv) > 1 else "audit")
    work.mkdir(exist_ok=True)
    endpoint = f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"
    bucket = os.environ.get("R2_BUCKET") or "property-archive"
    subprocess.run(["aws", "--endpoint-url", endpoint, "--region", "auto", "s3", "sync", "--only-show-errors",
                    f"s3://{bucket}/manifests/", str(work)], check=True)
    find = os.environ.get("FIND", "waseca").lower()
    site_copies = []
    for f in sorted(work.rglob("*.json")):          # where a held place's data sits: keys and dates only
        try:
            m = json.loads(f.read_text())
        except ValueError:
            continue
        for s in m.get("entries", []):
            text = " ".join(str(s.get(k) or "") for k in ("source", "url", "label")).lower()
            if find in text:
                print(f"FIND {find}: {f.relative_to(work)} | {s.get('source')} | {s.get('key')}")
            if s.get("url") == "repo:site/data":
                site_copies.append(f"{f.relative_to(work)} | {s.get('key')} | new={s.get('new')}")
    print(f"checker site data copies ({len(site_copies)}):")
    for c in site_copies:
        print("  " + c)
    seen: dict[str, dict] = {}
    for f in sorted(work.rglob("*.json")):          # dated folders, newest last, so the latest columns win
        try:
            m = json.loads(f.read_text())
        except ValueError:
            continue
        st = m.get("state") or "?"
        for s in m.get("entries", []):
            seen[f"{st}\t{s.get('source')}"] = {"state": st, "columns": s.get("columns") or [],
                                                "rows": s.get("rows") or 0}
    by_state: dict[str, list] = defaultdict(list)
    for key, e in seen.items():
        hits = {k: [c for c in e["columns"] if rx.search(str(c))] for k, rx in KINDS.items()}
        hits = {k: v for k, v in hits.items() if v}
        if hits:
            by_state[e["state"]].append((key.split("\t", 1)[1], e["rows"], hits))
    print(f"tables read: {len(seen)}; with condition/quality/remodel/permit fields: "
          f"{sum(len(v) for v in by_state.values())}")
    for st in sorted(by_state):
        rows = by_state[st]
        kinds = defaultdict(int)
        for _, _, h in rows:
            for k in h:
                kinds[k] += 1
        print(f"\n== {st}: {len(rows)} tables (" + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())) + ")")
        for src, n, h in sorted(rows, key=lambda r: -r[1])[:60]:
            print(f"  {src[:90]} | {n:,} rows | " + "; ".join(f"{k}: {', '.join(map(str, v[:6]))}" for k, v in h.items()))


if __name__ == "__main__":
    main()
