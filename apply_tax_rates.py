"""Puts tax_rates.json into the published site data without a full rebuild.

A home's tax column is replaced only where it was filled in from a stand-in rate (no bill on file): its tax is 0, or
equals its value times the old county or statewide stand-in. Homes with a real bill keep it. build_data.py applies the
same table on every later build, so this is needed once after the table changes.

    python apply_tax_rates.py            # rewrites site/data/<county>/*.json and prints a summary per county
"""
import json
import sys
from pathlib import Path

import build_data
import tax_rates

DATA = Path(__file__).parent / "site" / "data"


def previous_rates():
    """The table as it was on the last commit, so homes filled from an older version of it count as stand-ins too."""
    import subprocess
    try:
        return json.loads(subprocess.run(["git", "show", "HEAD:tax_rates.json"], capture_output=True, text=True,
                                         check=True, cwd=Path(__file__).parent).stdout)
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        return {"county": {}, "town": {}}


def main(dry=False):
    rates = tax_rates.load()
    before = previous_rates()
    index = json.loads((DATA / "index.json").read_text())
    tax_i, emv_i = build_data.ROW.index("tax"), build_data.ROW.index("emv")
    for c in index["counties"]:
        slug, state = c["slug"], c.get("state", "MN")
        old = build_data.COUNTY_TAX_RATE.get(slug) or build_data.STATE_TAX_RATE.get(state)
        changed = kept = 0
        for t in c["cities"]:
            new = tax_rates.rate_for(rates, slug, t["name"])
            if not new:
                continue
            path = DATA / slug / t["file"]
            rows = json.loads(path.read_text())
            hit = False
            for r in rows:
                emv, tax = r[emv_i] or 0, r[tax_i] or 0
                prev = tax_rates.rate_for(before, slug, t["name"])
                standin = not tax or (old and abs(tax - round(emv * old)) <= 1) or (prev and tax == round(emv * prev))
                if emv and standin:
                    r[tax_i] = round(emv * new)
                    changed += 1
                    hit = True
                else:
                    kept += 1
            if hit and not dry:
                path.write_text(json.dumps(rows, separators=(",", ":")))
        if changed or kept and tax_rates.rate_for(rates, slug, ""):
            print(f"{slug}: {changed} homes now use local rates, {kept} keep their own bill")


if __name__ == "__main__":
    main(dry="--dry" in sys.argv)
