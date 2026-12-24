"""Daily site visit counts from Cloudflare (read-only token CLOUDFLARE_ANALYTICS_TOKEN), for the public log.

Prints counts only: Web Analytics visits and page views per day (Central dates as Cloudflare reports them, UTC),
the top landing paths, and the zone's daily requests / page views / unique visitors when the token can see the
zone. Never prints the token or any request detail beyond paths. Also saves the same numbers as JSON in the
private bucket (activity/visits/<date>.json) when R2 keys are set.
"""
import json
import os
import subprocess
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

API = "https://api.cloudflare.com/client/v4"
SITE = "fairassessmentcheck.com"


def call(path: str, token: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:   # Cloudflare's own error text holds no secrets; keep it short
        try:
            return json.load(e)
        except ValueError:
            return {"errors": [{"message": f"HTTP {e.code}"}]}


def errors(res: dict) -> str:
    return "; ".join(str(e.get("message"))[:200] for e in (res.get("errors") or []))


def main() -> None:
    token = os.environ.get("CLOUDFLARE_ANALYTICS_TOKEN", "").strip()
    account = os.environ.get("R2_ACCOUNT_ID", "").strip()
    if not token:
        print("visits: skipped (no CLOUDFLARE_ANALYTICS_TOKEN secret)")
        return
    days = int(os.environ.get("VISIT_DAYS", "14"))
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)
    out = {"from": start.date().isoformat(), "to": end.date().isoformat()}

    # 1. Web Analytics (the cookie-free beacon on every page): visits and page views per day, and by path.
    q = """query($a: String!, $s: Time!, $e: Time!) { viewer { accounts(filter: {accountTag: $a}) {
      daily: rumPageloadEventsAdaptiveGroups(limit: 100, filter: {datetime_geq: $s, datetime_lt: $e},
             orderBy: [date_ASC]) { count sum { visits } dimensions { date } }
      paths: rumPageloadEventsAdaptiveGroups(limit: 25, filter: {datetime_geq: $s, datetime_lt: $e},
             orderBy: [sum_visits_DESC]) { count sum { visits } dimensions { requestPath } } } } }"""
    res = call("/graphql", token, {"query": q, "variables": {"a": account, "s": start.isoformat(), "e": end.isoformat()}})
    acc = ((res.get("data") or {}).get("viewer") or {}).get("accounts") or []
    if acc:
        daily = [{"date": g["dimensions"]["date"], "visits": g["sum"]["visits"], "page_views": g["count"]}
                 for g in acc[0].get("daily") or []]
        paths = [{"path": g["dimensions"]["requestPath"], "visits": g["sum"]["visits"], "page_views": g["count"]}
                 for g in acc[0].get("paths") or []]
        out.update(web_analytics_daily=daily, top_paths=paths)
        print(f"visits (Web Analytics, last {days} days, UTC dates):")
        for d in daily:
            print(f"  {d['date']}: {d['visits']} visits, {d['page_views']} page views")
        print("  top landing paths: " + ", ".join(f"{p['path']}={p['visits']}" for p in paths))
    else:
        print(f"visits: Web Analytics not readable ({errors(res) or 'no account data'})")

    # 2. Zone traffic (all requests, including bots), if the token can find the zone.
    z = call(f"/zones?name={SITE}", token)
    zone = (z.get("result") or [{}])[0].get("id") if z.get("success") and z.get("result") else None
    if zone:
        q = """query($z: String!, $s: Date!) { viewer { zones(filter: {zoneTag: $z}) {
          httpRequests1dGroups(limit: 40, filter: {date_geq: $s}, orderBy: [date_ASC]) {
            dimensions { date } sum { requests pageViews } uniq { uniques } } } } }"""
        res = call("/graphql", token, {"query": q, "variables": {"z": zone, "s": start.date().isoformat()}})
        zs = ((res.get("data") or {}).get("viewer") or {}).get("zones") or []
        if zs:
            rows = [{"date": g["dimensions"]["date"], "requests": g["sum"]["requests"],
                     "page_views": g["sum"]["pageViews"], "uniques": g["uniq"]["uniques"]}
                    for g in zs[0].get("httpRequests1dGroups") or []]
            out["zone_daily"] = rows
            print("zone traffic (all requests incl. bots, UTC dates):")
            for r in rows:
                print(f"  {r['date']}: {r['uniques']} unique visitors, {r['page_views']} page views, {r['requests']} requests")
        else:
            print(f"zone traffic: not readable ({errors(res) or 'no zone data'})")
    else:
        print(f"zone traffic: zone not visible to the token ({errors(z) or 'no match'}); needs Zone Read to look it up")

    work = Path(sys.argv[1] if len(sys.argv) > 1 else "visits-work")
    work.mkdir(parents=True, exist_ok=True)
    f = work / f"{date.today().isoformat()}.json"
    f.write_text(json.dumps(out, indent=1))
    bucket = os.environ.get("R2_BUCKET")
    if account and bucket and os.environ.get("AWS_ACCESS_KEY_ID"):
        subprocess.run(["aws", "--endpoint-url", f"https://{account}.r2.cloudflarestorage.com", "--region", "auto",
                        "s3", "cp", "--only-show-errors", str(f), f"s3://{bucket}/activity/visits/{f.name}"], check=False)


if __name__ == "__main__":
    main()
