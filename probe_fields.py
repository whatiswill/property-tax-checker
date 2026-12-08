"""One-off: how full is every field, per county, in the state open parcel service?

Samples rows per county (all fields except owner/taxpayer name and address fields,
which are never requested) and prints fill rates, so we can see which counties
could be added and what to group them by. Prints no owner data.
"""
import json
import re
import sys
from collections import Counter

import fetch_parcels as fp

PRIVATE = re.compile(r"OWN|TAX_NAME|TAX_ADD|BUYER|SELLER|GRANT", re.I)


def main():
    info = fp.get_json(fp.SERVICE, {"f": "json"})
    names = [f["name"] for f in info["fields"] if not PRIVATE.search(f["name"]) and f["type"] != "esriFieldTypeGeometry"]
    print("FIELDS:", ", ".join(names))
    co = next(n for n in names if n.upper() == "CO_NAME")
    counties = fp.counties(fp.SERVICE, co)
    want = sys.argv[1].split(",") if len(sys.argv) > 1 else counties
    out = {}
    for c in want:
        rows = []
        for off in (0, 4000, 12000):
            d = fp.get_json(fp.SERVICE + "/query", {"where": f"{co}='{c}'", "outFields": ",".join(names),
                                                     "returnGeometry": "false", "resultOffset": off,
                                                     "resultRecordCount": 1000, "f": "json"})
            rows += [f["attributes"] for f in d.get("features", [])]
        n = len(rows) or 1
        fill = {k: round(sum(1 for r in rows if r.get(k) not in (None, "", 0, "0", " ")) / n, 2) for k in names}
        top = lambda k: Counter(str(r.get(k))[:30] for r in rows).most_common(6)
        out[c] = {"sample": len(rows), "fill": {k: v for k, v in fill.items() if v > 0},
                  "USECLASS1": top("USECLASS1"), "CTU_NAME": top("CTU_NAME"), "POSTCOMM": top("POSTCOMM"),
                  "ZIP": top("ZIP") if "ZIP" in names else None, "CTU_ID": top("CTU_ID") if "CTU_ID" in names else None}
        print(c, json.dumps(out[c]))
    json.dump(out, open("probe.json", "w"), indent=1)


if __name__ == "__main__":
    main()
