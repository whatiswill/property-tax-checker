"""Buyers and checked homes, for the private property database (Will, Dec 11 2026).

- purchases: every paid Stripe Checkout Session (who bought, what, when, for which home), from Stripe with a
  read-only key (STRIPE_READ_KEY). Each row carries the home it was bought for, decoded from client_reference_id
  ("county|city file|parcel id"), so it joins to the property records.
- lookups: the homes checked on the site, written one small file at a time by functions/api/lookup.js, gathered
  here into one table.

Both go only to the private R2 bucket. This repo is public, so nothing here prints names, emails or addresses:
the log shows counts only.

    python archive/customers.py --work /tmp/cust --upload
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive import Store, to_parquet  # noqa: E402


def unpack_home(ref: str | None) -> dict:
    try:
        county, file, pin = bytes.fromhex(ref or "").decode("utf8").split("|")
        return {"home": f"{county}|{file}|{pin}", "home_county": county, "home_file": file, "home_pin": pin}
    except (ValueError, UnicodeDecodeError):
        return {"home": None, "home_county": None, "home_file": None, "home_pin": None}


def stripe_sessions(key: str):
    after = None
    while True:
        q = [("limit", "100"), ("expand[]", "data.line_items")]
        if after:
            q.append(("starting_after", after))
        req = urllib.request.Request("https://api.stripe.com/v1/checkout/sessions?" + urllib.parse.urlencode(q),
                                     headers={"Authorization": "Bearer " + key})
        with urllib.request.urlopen(req, timeout=60) as r:
            page = json.load(r)
        yield from page["data"]
        if not page.get("has_more"):
            return
        after = page["data"][-1]["id"]


# Will's own test purchases (Dec 2026, for his home) happened before this moment; anything earlier is marked test.
TESTS_BEFORE = 1797055200  # 2026-12-12 00:00 Central


def purchase_rows(sessions):
    for s in sessions:
        if s.get("payment_status") != "paid":
            continue
        c = s.get("customer_details") or {}
        a = c.get("address") or {}
        items = (s.get("line_items") or {}).get("data") or []
        yield {
            "session_id": s["id"], "created": s.get("created"), "livemode": s.get("livemode"),
            "test": (not s.get("livemode")) or (s.get("created") or 0) < TESTS_BEFORE,
            "amount_total": s.get("amount_total"), "currency": s.get("currency"),
            "products": "; ".join(i.get("description") or "" for i in items),
            "quantity": sum(i.get("quantity") or 0 for i in items),
            "payment_link": s.get("payment_link"), "customer": s.get("customer"),
            "email": c.get("email"), "name": c.get("name"), "phone": c.get("phone"),
            "billing_line1": a.get("line1"), "billing_city": a.get("city"), "billing_state": a.get("state"),
            "billing_postal_code": a.get("postal_code"), "billing_country": a.get("country"),
            "metadata": json.dumps(s.get("metadata") or {}), **unpack_home(s.get("client_reference_id")),
        }


# ---- customer outcomes (Will's brief, Dec 12 2026, dataset 2) ---------------------------------------------
# One row per packet buyer: did they file, how far they got, the result and the dollars saved. Nothing here is
# guessed: every answer field stays empty until the buyer tells us (survey reply), and "not answered" says so.
# Answers are recorded one file per purchase in the private bucket, activity/outcomes/answers/<session_id>.json,
# and survey sends in activity/outcomes/sent/<session_id>.json. No survey is sent without Will's yes.
ANSWER_FIELDS = ("filed", "step_reached", "result", "value_before", "value_after", "tax_saved_dollars",
                 "decision_date", "answered_at", "answer_source", "comment")

# The last day to file for the year the packet covers, per state (from archive/appeal_rules; see survey.md).
FILING_DEADLINE = {"oh": "2027-03-31", "ma": "2027-02-01"}


def state_of_home(county: str | None) -> str | None:
    if not county:
        return None
    tail = county.rsplit("-", 1)[-1]
    return tail if len(tail) == 2 and "-" in county else "mn"


def outcome_rows(purchases, answers: dict, sent: dict):
    from datetime import date, timedelta
    for p in purchases:
        st = state_of_home(p.get("home_county"))
        deadline = FILING_DEADLINE.get(st or "")
        a = answers.get(p["session_id"]) or {}
        row = {"session_id": p["session_id"], "created": p.get("created"), "test": p.get("test"),
               "home": p.get("home"), "home_county": p.get("home_county"), "state": st,
               "products": p.get("products"), "filing_deadline": deadline,
               "survey_due": str(date.fromisoformat(deadline) + timedelta(days=14)) if deadline else None,
               "survey_sent_at": (sent.get(p["session_id"]) or {}).get("sent_at"),
               "status": "answered" if a else "not answered"}
        row.update({k: a.get(k) for k in ANSWER_FIELDS})
        yield row


def read_folder(store, prefix: str, folder: Path) -> dict:
    """session_id -> record, from one-file-per-purchase JSON in the bucket."""
    if not store.live:
        return {}
    subprocess.run(["aws", "--endpoint-url", store.endpoint, "--region", "auto", "s3", "sync", "--only-show-errors",
                    f"s3://{store.bucket}/{prefix}", str(folder)], check=True)
    out = {}
    for f in folder.rglob("*.json"):
        try:
            out[f.stem] = json.loads(f.read_text())
        except ValueError:
            print(f"skipped unreadable record in {prefix}")
    return out


# ---- funnel (Will's brief, dataset 5): each home checked and each purchase, county-level only ----------------
# What was shown, where the visitor came from (ad codes or referring site) and whether the home was bought within
# 30 days. Built only from what lookups and purchases already hold: no new personal data, no visitor city.
BUY_WINDOW = 30 * 86400


def traffic(utm: dict, ref: str | None) -> tuple[str, str | None, str | None, str | None]:
    utm = utm or {}
    if utm.get("utm_source"):
        return utm["utm_source"], utm.get("utm_medium"), utm.get("utm_campaign"), utm.get("utm_term")
    if ref and "fairassessmentcheck" not in ref:
        return ref, "referral", None, None
    return "direct", None, None, None


def funnel_rows(lookups, purchases):
    from datetime import datetime
    def ts(t):
        try:
            return datetime.fromisoformat(str(t).replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None
    bought = {}
    for p in purchases:
        if p.get("home"):
            bought.setdefault(p["home"], []).append(p)
    matched = set()
    for lk in lookups:
        home = lk.get("home") or ""
        if home.startswith("test|"):
            continue
        county = home.split("|")[0]
        t = ts(lk.get("t"))
        hit = next((p for p in bought.get(home, []) if t is not None and p.get("created") is not None
                    and 0 <= p["created"] - t <= BUY_WINDOW), None)
        if hit:
            matched.add(hit["session_id"])
        src, medium, campaign, term = traffic(lk.get("utm"), lk.get("ref"))
        yield {"event": "lookup", "t": lk.get("t"), "home_county": county, "state": state_of_home(county),
               "verdict": lk.get("verdict"), "pct": lk.get("pct"), "offer_shown": lk.get("offer"),
               "source": src, "medium": medium, "campaign": campaign, "search_term": term,
               "bought": bool(hit), "purchase_test": hit.get("test") if hit else None,
               "session_id": hit["session_id"] if hit else None}
    for p in purchases:
        if p["session_id"] not in matched:
            meta = json.loads(p.get("metadata") or "{}")
            src, medium, campaign, term = traffic({k: v for k, v in meta.items() if k.startswith("utm_")}, None)
            yield {"event": "purchase without a recorded check", "t": p.get("created"),
                   "home_county": p.get("home_county"), "state": state_of_home(p.get("home_county")),
                   "verdict": None, "pct": None, "offer_shown": None, "source": src, "medium": medium,
                   "campaign": campaign, "search_term": term, "bought": True, "purchase_test": p.get("test"),
                   "session_id": p["session_id"]}


def keep_copy(store, path: Path, name: str) -> None:
    """Latest table, plus a dated copy so a refresh never overwrites an older day."""
    from datetime import date
    store.put(path, f"activity/{name}.parquet")
    store.put(path, f"activity/history/{name}/{date.today().isoformat()}.parquet")



def usage_summary(lookups, purchases) -> None:
    """Counts only (public log): checks per day (Central), state, verdict, traffic source; repeat and test share."""
    from collections import Counter
    from datetime import datetime, timedelta
    real = [lk for lk in lookups if not (lk.get("home") or "").startswith("test|")]
    test_homes = {p.get("home") for p in purchases if p.get("test") and p.get("home")}
    per_home = Counter(lk.get("home") for lk in real)
    def day(t):
        try:
            return (datetime.fromisoformat(str(t).replace("Z", "+00:00")) - timedelta(hours=6)).date().isoformat()
        except ValueError:
            return "unknown"
    def show(name, c):
        print(f"  {name}: " + ", ".join(f"{k}={v}" for k, v in sorted(c.items(), key=lambda kv: str(kv[0]))))
    print(f"usage: {len(real)} real checks of {len(per_home)} different homes; "
          f"{sum(v for v in per_home.values() if v > 1)} checks were of a home checked more than once; "
          f"{sum(per_home[h] for h in test_homes)} were of homes used for test purchases")
    show("per day (Central)", Counter(day(lk.get("t")) for lk in real))
    show("per state", Counter(state_of_home((lk.get("home") or "").split("|")[0]) or "?" for lk in real))
    show("per verdict", Counter(lk.get("verdict") or "?" for lk in real))
    from urllib.parse import urlparse
    def src(lk):
        s = traffic(lk.get("utm"), lk.get("ref"))[0] or "direct"
        return urlparse(s).netloc or s if "://" in s else s
    show("per source", Counter(src(lk) for lk in real))

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, default=Path("customers-work"))
    ap.add_argument("--upload", action="store_true")
    args = ap.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    store = Store(args.upload)

    key = os.environ.get("STRIPE_READ_KEY")
    rows = []
    if key:
        rows = list(purchase_rows(stripe_sessions(key)))
        src = args.work / "purchases.jsonl"
        src.write_text("".join(json.dumps(r) + "\n" for r in rows))
        real = sum(1 for r in rows if not r["test"])
        print(f"purchases: {len(rows)} paid sessions ({real} real, {len(rows) - real} tests), "
              f"{sum(1 for r in rows if r['home'])} tied to a home")
        if rows and to_parquet(src, args.work / "purchases.parquet", "json"):
            keep_copy(store, args.work / "purchases.parquet", "purchases")
        answers = read_folder(store, "activity/outcomes/answers/", args.work / "answers")
        sent = read_folder(store, "activity/outcomes/sent/", args.work / "sent")
        outs = list(outcome_rows(rows, answers, sent))
        src = args.work / "outcomes.jsonl"
        src.write_text("".join(json.dumps(r) + "\n" for r in outs))
        print(f"outcomes: {len(outs)} purchases, {sum(1 for r in outs if r['status'] == 'answered')} answered, "
              f"{sum(1 for r in outs if r['survey_sent_at'])} surveys sent")
        if outs and to_parquet(src, args.work / "outcomes.parquet", "json"):
            keep_copy(store, args.work / "outcomes.parquet", "outcomes")
    else:
        print("purchases: skipped (no STRIPE_READ_KEY secret)")

    if store.live:
        folder = args.work / "lookups"
        subprocess.run(["aws", "--endpoint-url", store.endpoint, "--region", "auto", "s3", "sync", "--only-show-errors",
                        f"s3://{store.bucket}/activity/lookups/", str(folder)], check=True)
        files = list(folder.rglob("*.json"))
        tests = sum(1 for f in files if '"home": "test|' in f.read_text() or '"home":"test|' in f.read_text())
        print(f"lookups: {len(files)} checks recorded ({tests} of them test pings)")
        if files:
            src = args.work / "lookups.jsonl"
            with open(src, "w") as out:
                for f in sorted(files):
                    out.write(f.read_text().strip() + "\n")
            if to_parquet(src, args.work / "lookups.parquet", "json"):
                keep_copy(store, args.work / "lookups.parquet", "lookups")
            lookups = [json.loads(line) for line in src.read_text().splitlines() if line.strip()]
            fun = list(funnel_rows(lookups, rows))
            src = args.work / "funnel.jsonl"
            src.write_text("".join(json.dumps(r) + "\n" for r in fun))
            print(f"funnel: {sum(1 for r in fun if r['event'] == 'lookup')} checks, "
                  f"{sum(1 for r in fun if r['bought'] and not r['purchase_test'])} real purchases")
            usage_summary(lookups, rows)
            if fun and to_parquet(src, args.work / "funnel.parquet", "json"):
                keep_copy(store, args.work / "funnel.parquet", "funnel")
    else:
        print("lookups: skipped (no R2 keys)")


if __name__ == "__main__":
    main()
