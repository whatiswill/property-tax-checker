"""Find each county's public parcel map layer in states with no statewide one, for the private archive.

For every county (names from the Census API), search ArcGIS Online for public parcel services, open each hit,
and keep the polygon layer with the most records whose name says parcel. Writes archive/county_layers/<ST>.json:
{"<County>": {"url": ..., "count": n, "fields": k, "value_fields": [...]}}. Only service metadata is read.

    python archive/discover_counties.py GA        (needs CENSUS_API_KEY)
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fetch_parcels as fp  # noqa: E402

FIPS = {"AL": "01", "AK": "02", "AZ": "04", "CA": "06", "GA": "13", "IA": "19", "IN": "18", "KS": "20", "KY": "21",
        "LA": "22", "ME": "23", "MI": "26", "MO": "29", "MS": "28", "MT": "30", "NE": "31", "NM": "35", "NV": "32",
        "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45", "SD": "46", "TN": "47", "WY": "56", "IL": "17",
        "TX": "48", "DC": "11"}
STATE_NAMES = {"AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "CA": "California", "GA": "Georgia", "IA": "Iowa",
               "IN": "Indiana", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MI": "Michigan",
               "MO": "Missouri", "MS": "Mississippi", "MT": "Montana", "NE": "Nebraska", "NM": "New Mexico",
               "NV": "Nevada", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island",
               "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "WY": "Wyoming", "IL": "Illinois",
               "TX": "Texas", "DC": "District of Columbia"}
VALUE = re.compile(r"(VAL|ASSESS|APPR|MARKET|PRICE|SALE|TAX|SQF|SQ_F|LIVING|YR_?BLT|YEAR_?BUILT)", re.I)
SKIP = re.compile(r"(historic|vacant|tif|zoning|tax[_ ]?sale|surplus|forfeit|exempt|sold|delinq|\b19\d\d\b|\b20[01]\d\b)", re.I)


def counties(st: str) -> list[str]:
    q = {"get": "NAME", "for": "county:*", "in": f"state:{FIPS[st]}", "key": os.environ.get("CENSUS_API_KEY", "")}
    for year in (2024, 2023):
        try:
            rows = fp.get_json(f"https://api.census.gov/data/{year}/acs/acs5?" + urllib.parse.urlencode(q, safe=":*"), tries=2)
            return sorted(r[0].split(",")[0] for r in rows[1:])
        except Exception:  # noqa: BLE001
            continue
    return []


def best_layer(service: str) -> dict | None:
    """The biggest parcel polygon layer of a service (or the layer itself when the URL ends in a number)."""
    urls = [service] if re.search(r"/\d+$", service) else []
    if not urls:
        meta = fp.get_json(service, {"f": "json"}, tries=1)
        urls = [f"{service}/{l['id']}" for l in meta.get("layers", [])
                if re.search(r"parcel", l.get("name", ""), re.I) and not SKIP.search(l.get("name", ""))]
    best = None
    for url in urls[:4]:
        meta = fp.get_json(url, {"f": "json"}, tries=1)
        if "Polygon" not in (meta.get("geometryType") or ""):
            continue
        n = fp.get_json(url + "/query", {"where": "1=1", "returnCountOnly": "true", "f": "json"}, tries=1).get("count") or 0
        fields = [f["name"] for f in meta.get("fields", [])]
        cand = {"url": url, "count": n, "fields": len(fields), "value_fields": [f for f in fields if VALUE.search(f)][:12]}
        if n > 500 and (best is None or (len(cand["value_fields"]), n) > (len(best["value_fields"]), best["count"])):
            best = cand
    return best


def point_of(url: str) -> tuple[float, float] | None:
    """One vertex of the layer's first feature, in lon/lat (falls back to the middle of the layer's extent)."""
    try:
        r = fp.get_json(url + "/query", {"where": "1=1", "resultRecordCount": 1, "returnGeometry": "true",
                                         "outFields": "", "outSR": 4326, "f": "json"}, tries=1)
        ring = r["features"][0]["geometry"]["rings"][0]
        return float(ring[0][0]), float(ring[0][1])
    except Exception:  # noqa: BLE001
        pass
    try:
        e = fp.get_json(url + "/query", {"where": "1=1", "returnExtentOnly": "true", "outSR": 4326, "f": "json"},
                        tries=1)["extent"]
        return (e["xmin"] + e["xmax"]) / 2, (e["ymin"] + e["ymax"]) / 2
    except Exception:  # noqa: BLE001
        return None


def state_at(lon: float, lat: float) -> str | None:
    """The state FIPS code at a point (Census geocoder, then the FCC area API)."""
    try:
        r = fp.get_json("https://geocoding.geo.census.gov/geocoder/geographies/coordinates",
                        {"x": lon, "y": lat, "benchmark": "Public_AR_Current", "vintage": "Current_Current",
                         "layers": "States", "format": "json"}, tries=2)
        return r["result"]["geographies"]["States"][0]["STATE"]
    except Exception:  # noqa: BLE001
        pass
    try:
        r = fp.get_json("https://geo.fcc.gov/api/census/area", {"lat": lat, "lon": lon, "format": "json"}, tries=2)
        return r["results"][0]["state_fips"]
    except Exception:  # noqa: BLE001
        return None


def in_state(url: str, st: str) -> bool | None:
    """True/False when the layer's parcels are (not) in the state; None when that can't be told."""
    pt = point_of(url)
    fips = state_at(*pt) if pt else None
    return None if fips is None else fips == FIPS[st]


def search(q: str) -> list:
    try:
        return fp.get_json("https://www.arcgis.com/sharing/rest/search",
                           {"q": q, "f": "json", "num": 15, "sortField": "numviews", "sortOrder": "desc"}, tries=2).get("results", [])
    except Exception:  # noqa: BLE001
        return []


# State services that hold one parcel layer per county (layer names like "LINCOLN_PARCELS").
COUNTY_LAYER_SERVICES = {"MS": "https://gis.mississippi.edu/server/rest/services/Cadastral/MS_Parcels_Aprl2024/MapServer"}


def from_state_service(st: str, names: list[str]) -> dict:
    """County -> layer from a state service with one layer per county; checked the same way as search finds."""
    out = {}
    url = COUNTY_LAYER_SERVICES.get(st)
    if not url:
        return out
    try:
        layers = fp.get_json(url, {"f": "json"}, tries=2).get("layers", [])
    except Exception:  # noqa: BLE001
        return out
    by_key = {re.sub(r"[^a-z]", "", n.lower().replace(" county", "")): n for n in names}
    for l in layers:
        m = re.match(r"(.+?)_?PARCELS?$", l.get("name", ""), re.I)
        county = m and by_key.get(re.sub(r"[^a-z]", "", m.group(1).lower()))
        if not county:
            continue
        try:
            cand = best_layer(f"{url}/{l['id']}")
        except Exception:  # noqa: BLE001
            continue
        if cand:
            cand["in_state"] = in_state(cand["url"], st)
            if cand["in_state"] is not False:
                out[county] = cand
    return out


def discover(st: str) -> dict:
    out = Path(__file__).resolve().parent / "county_layers" / f"{st}.json"
    found = json.loads(out.read_text()) if out.exists() else {}   # keep earlier finds; look only for the rest
    for county, cand in from_state_service(st, counties(st)).items():   # a state's own per-county layers win
        found[county] = cand
    for county, v in list(found.items()):           # drop earlier finds whose parcels lie in another state
        if "in_state" not in v:
            v["in_state"] = in_state(v["url"], st)
            if v["in_state"] is False:
                print(f"{st} {county}: earlier find is in another state, dropped", flush=True)
                del found[county]
    for county in counties(st):
        if county in found:
            continue
        short = county.replace(" County", "").replace(" Parish", "").replace(" Borough", "")
        kinds = '(type:"Feature Service" OR type:"Map Service")'
        hits = []
        for q in (f'parcels "{short}" "{STATE_NAMES[st]}" {kinds}', f'"{county}" parcel {kinds}',
                  f'"{county}" "{STATE_NAMES[st]}" (assessor OR "tax parcels" OR cadastral) {kinds}'):
            hits += search(q)
        best = None
        for h in hits:
            title = f"{h.get('title', '')} {h.get('snippet') or ''}"
            if not h.get("url") or not re.search(r"parcel", title, re.I) or SKIP.search(title):
                continue
            if short.lower() not in (title + " " + (h.get("owner") or "") + " " + (h.get("url") or "")).lower():
                continue
            try:
                cand = best_layer(h["url"].rstrip("/"))
            except Exception:  # noqa: BLE001
                continue
            if cand:
                cand["in_state"] = in_state(cand["url"], st)
                if cand["in_state"] is False:
                    continue
            if cand and (best is None or (len(cand["value_fields"]), cand["count"]) > (len(best["value_fields"]), best["count"])):
                best = cand
        if best:
            found[county] = best
        print(f"{st} {county}: {'found ' + str(best['count']) + ' parcels, ' + str(len(best['value_fields'])) + ' value columns' if best else 'none'}", flush=True)
    return found


def main() -> None:
    for st in sys.argv[1:]:
        found = discover(st)
        out = Path(__file__).resolve().parent / "county_layers" / f"{st}.json"   # (earlier finds are kept)
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(found, indent=1, sort_keys=True) + "\n")
        print(f"{st}: {len(found)} counties with a parcel layer, {sum(v['count'] for v in found.values()):,} parcels")


if __name__ == "__main__":
    main()
