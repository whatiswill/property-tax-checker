"""Combine one run's per-group manifests into catalog.json (what the archive holds, by state and source, with each
source's reuse terms from terms.json) and write the run's size summary. Uploads catalog.json to R2 when keys exist."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def terms_for(url: str, terms: dict) -> dict:
    best = None
    for pattern, note in terms.items():
        if pattern in url and (best is None or len(pattern) > len(best)):
            best = pattern
    return terms[best] if best else {"note": "Not reviewed yet."}


def main() -> None:
    folder = Path(sys.argv[1])
    terms = json.loads((HERE / "terms.json").read_text())
    manifests = [json.loads(p.read_text()) for p in sorted(folder.rglob("manifest.json"))]
    states: dict[str, dict] = {}
    for m in manifests:
        st = states.setdefault(m["state"], {"bytes": 0, "rows": 0, "sources": []})
        st["bytes"] += m["bytes"]
        for e in m["entries"]:
            st["rows"] += e.get("rows", 0) or 0
            st["sources"].append({**e, "terms": terms_for(e["url"], terms)})
    total = sum(s["bytes"] for s in states.values())
    catalog = {"date": manifests[0]["date"] if manifests else None, "groups": len(manifests),
               "uploaded": any(m["uploaded"] for m in manifests), "bytes": total, "states": states}
    Path("catalog.json").write_text(json.dumps(catalog, indent=1))
    lines = ["## Property archive run", "", f"{len(manifests)} groups, **{total / 1e9:.2f} GB** "
             f"({'stored in R2' if catalog['uploaded'] else 'measured only, nothing stored'})", "",
             "| state | records (tables) | GB |", "|---|---|---|"]
    lines += [f"| {k} | {v['rows']:,} | {v['bytes'] / 1e9:.2f} |" for k, v in sorted(states.items())]
    unreviewed = sorted({(s["url"].split("/") + ["", "", ""])[2] for v in states.values() for s in v["sources"]
                         if s["terms"].get("note") == "Not reviewed yet."})
    if unreviewed:
        lines += ["", "Hosts without reuse notes yet: " + ", ".join(unreviewed)]
    text = "\n".join(lines) + "\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text(text)
    if "--upload" in sys.argv and os.environ.get("R2_ACCOUNT_ID") and os.environ.get("AWS_ACCESS_KEY_ID"):
        endpoint = f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com"
        bucket = os.environ.get("R2_BUCKET") or "property-archive"
        for key in ("catalog.json", f"catalogs/{catalog['date']}.json"):
            subprocess.run(["aws", "--endpoint-url", endpoint, "--region", "auto", "s3", "cp", "--only-show-errors",
                            "catalog.json", f"s3://{bucket}/{key}"], check=True)


if __name__ == "__main__":
    main()
