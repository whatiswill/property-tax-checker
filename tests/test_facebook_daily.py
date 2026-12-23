import datetime as dt
import importlib.util
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("facebook_daily", ROOT / ".github/scripts/facebook_daily.py")
fb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fb)

D = dt.date(2027, 1, 3)


def P(first, **kw):
    return dict(text=f"{first}\n\nbody", **kw)


def test_queue_file_is_valid():
    data = fb.load()
    assert data["posts"] and data["link"].startswith("https://")
    for p in data["posts"]:
        assert "zillow" not in p["text"].lower()


def test_list_order_and_skips_posted():
    posts = [P("One"), P("Two"), P("Three")]
    assert fb.pick(posts, [], D)["text"].startswith("One")
    assert fb.pick(posts, ["One\n\nbody\n\nhttps://x"], D)["text"].startswith("Two")


def test_timed_posts_first_and_only_in_window():
    posts = [P("Evergreen"), P("Late", not_before="2027-01-02", not_after="2027-01-08", jump=True),
             P("Soon", not_before="2027-01-01", not_after="2027-01-04", jump=True), P("Future", not_before="2027-02-01"),
             P("Window", not_after="2027-01-31")]
    assert fb.pick(posts, [], D)["text"].startswith("Soon")
    assert fb.pick(posts, ["Soon"], D)["text"].startswith("Late")
    assert fb.pick(posts, ["Soon", "Late"], D)["text"].startswith("Evergreen")
    assert fb.pick(posts, ["Soon", "Late", "Evergreen"], D)["text"].startswith("Window")
    assert fb.pick(posts, ["Soon", "Late", "Evergreen", "Window"], D) is None


def test_repeat_goes_round_oldest_first():
    posts = [P("A", repeat=True), P("B", repeat=True), P("C")]
    # newest first: B posted most recently, A longer ago
    assert fb.pick(posts, ["C", "B", "A"], D)["text"].startswith("A")
    assert fb.pick(posts, ["A", "C", "B"], D)["text"].startswith("B")


def test_banned_words_rejected(tmp_path):
    f = tmp_path / "q.json"
    f.write_text(json.dumps({"posts": [P("What your home is worth")]}))
    try:
        fb.load(f)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_compose_adds_link_once():
    assert fb.compose({"text": "Hi", "link": "https://a"}, "https://d") == "Hi\n\nhttps://a"
    assert fb.compose({"text": "Hi https://d"}, "https://d") == "Hi https://d"


def test_posted_within():
    now = dt.datetime(2027, 1, 3, 9, 17, tzinfo=fb.TZ)
    assert fb.posted_within([{"created_time": "2027-01-02T22:00:00+0000"}], now)
    assert not fb.posted_within([{"created_time": "2027-01-01T15:00:00+0000"}], now)
    assert not fb.posted_within([], now)



def test_every_post_has_its_own_picture():
    data = fb.load()
    imgs = [p.get("image", "") for p in data["posts"]]
    assert all(i.startswith("https://fairassessmentcheck.com/social/fb/") for i in imgs)
    assert len(set(imgs)) == len(imgs)
    for i in imgs:
        assert (ROOT / "site" / i.split(".com/", 1)[1]).exists()
