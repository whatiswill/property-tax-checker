"""Money-back guarantee ledger: each sale stays pending until its last claim day (site/guarantee.html)."""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "archive"))
import customers as c  # noqa: E402


def ts(day):
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp())


def test_last_claim_day_matches_terms_page():
    assert c.guarantee_closes("oh", ts("2026-12-20")) == "2027-12-31"
    assert c.guarantee_closes("ma", ts("2027-01-10")) == "2027-07-31"
    page = (Path(__file__).resolve().parent.parent / "site" / "guarantee.html").read_text()
    assert "Dec 31, 2027" in page and "Jul 31, 2027" in page


def test_pending_until_window_closes_then_earned():
    p = [dict(session_id="a", created=ts("2026-12-20"), home_county="franklin-oh", amount_total=3900,
              payment_intent="pi1", test=False)]
    assert next(c.guarantee_rows(p, {}, {}, {}, "2027-06-01"))["status"] == "pending"
    assert next(c.guarantee_rows(p, {}, {}, {}, "2028-01-01"))["status"] == "earned"
    assert next(c.guarantee_rows(p, {"pi1": 3900}, {}, {}, "2028-01-01"))["status"] == "refunded"
    assert next(c.guarantee_rows(p, {}, {"a": {"status": "claim open"}}, {}, "2028-01-01"))["status"] == "claim open"
