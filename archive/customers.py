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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, default=Path("customers-work"))
    ap.add_argument("--upload", action="store_true")
    args = ap.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    store = Store(args.upload)

    key = os.environ.get("STRIPE_READ_KEY")
    if key:
        rows = list(purchase_rows(stripe_sessions(key)))
        src = args.work / "purchases.jsonl"
        src.write_text("".join(json.dumps(r) + "\n" for r in rows))
        real = sum(1 for r in rows if not r["test"])
        print(f"purchases: {len(rows)} paid sessions ({real} real, {len(rows) - real} tests), "
              f"{sum(1 for r in rows if r['home'])} tied to a home")
        if rows and to_parquet(src, args.work / "purchases.parquet", "json"):
            store.put(args.work / "purchases.parquet", "activity/purchases.parquet")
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
                store.put(args.work / "lookups.parquet", "activity/lookups.parquet")
    else:
        print("lookups: skipped (no R2 keys)")


if __name__ == "__main__":
    main()
