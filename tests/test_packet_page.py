from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def test_checker_and_packet_share_one_comparison():
    for page in ("index.html", "packet.html"):
        html = (SITE / page).read_text()
        assert '<script src="compare.js"></script>' in html
        assert "function compare(" not in html  # the only copy lives in compare.js
    assert "function compare(" in (SITE / "compare.js").read_text()


def test_packet_keeps_the_legal_lines():
    html = (SITE / "packet.html").read_text()
    assert "not an appraisal" in html and "not legal advice" in html
    assert "not affiliated with any county" in html
    assert "We do not file, appear or speak for you" in html
    lowered = html.lower()
    for phrase in ("is worth $", "should be valued at", "fair value", "you will save"):
        assert phrase not in lowered
    assert 'name="robots" content="noindex"' in html  # draft: stays out of search until reviewed


def test_selling_is_off_until_will_says_go():
    js = (SITE / "compare.js").read_text()
    assert "SELLING=false" in js  # flip to true only on Will's say-so
    assert "BUY_URL='https://buy.stripe.com/" in js
    index = (SITE / "index.html").read_text()
    assert 'id="buy" hidden' in index  # the buy card starts hidden and shows only when selling is on
    assert "sk_live" not in js + index and "sk_test" not in js + index  # no secret keys, ever
