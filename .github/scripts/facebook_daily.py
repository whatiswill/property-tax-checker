"""Daily Facebook post for the Fair Assessment Check Page (Will, Dec 15 2026: "post informative things on the fb daily").

Each run posts at most ONE item from social/facebook-posts.json to the Page through the official Graph API, as a
photo post with the link in the text (Facebook drops link cards on Pages past its free link-post limit; same
lesson as the Sheppy's Daily Brief poster this is modelled on).

Which item: the robot reads the Page's last 60 posts and skips any item whose first line is already among them, so
nothing is posted twice and nothing needs writing back to the repo. Items may carry "not_before" / "not_after"
dates (Central); a time-bound reminder marked "jump": true goes ahead of the list on its dates. When every item has been posted, items marked
"repeat": true go round again, the one posted longest ago first.

Nothing posts unless: the JSON's "posting" is true (Will's switch, changed by a PR he taps), the repo secret
FB_PAGE_TOKEN exists, and the Page has not posted in the last 18 hours (so the backup run never doubles up).
FB_PAGE_ID is optional: the Page key itself says which Page it belongs to.

The repo is public, so Actions logs are public: never print the key.

Env: FB_PAGE_TOKEN, FB_PAGE_ID (optional), DRY_RUN=1 (check the key and show today's pick, post nothing).
"""
import datetime as dt
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[2]
QUEUE = ROOT / "social" / "facebook-posts.json"
GRAPH = "https://graph.facebook.com/v21.0"
TZ = ZoneInfo("America/Chicago")
RECENT = dt.timedelta(hours=18)
BANNED = re.compile(r"zillow|\bworth\b", re.I)  # Will's rules: never name Zillow; never say what a home is worth


def key(text):
    """An item's identity: its first line, lower-cased, letters and digits only."""
    first = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    return re.sub(r"[^a-z0-9]", "", first.lower())


def load(path=QUEUE):
    data = json.loads(path.read_text())
    for p in data["posts"]:
        if BANNED.search(p["text"]):
            raise ValueError(f"post breaks a site rule (Zillow / 'worth'): {p['text'][:60]}")
        if not key(p["text"]):
            raise ValueError("post with empty first line")
    keys = [key(p["text"]) for p in data["posts"]]
    if len(keys) != len(set(keys)):
        raise ValueError("two posts share a first line; the robot tells posts apart by it")
    return data


def _date(s):
    return dt.date.fromisoformat(s) if s else None


def pick(posts, recent_messages, today):
    """The item to post today, or None. recent_messages: the Page's latest posts' text, newest first."""
    seen = {}
    for i, m in enumerate(recent_messages):
        seen.setdefault(key(m), i)  # 0 = newest

    def due(p):
        nb, na = _date(p.get("not_before")), _date(p.get("not_after"))
        return (nb is None or today >= nb) and (na is None or today <= na)

    fresh = [p for p in posts if due(p) and key(p["text"]) not in seen]
    timed = sorted((p for p in fresh if p.get("jump")), key=lambda p: p.get("not_after") or "9999")
    if timed:
        return timed[0]
    if fresh:
        return fresh[0]
    again = [p for p in posts if p.get("repeat") and due(p)]
    if not again:
        return None
    # Posted longest ago first; one older than the window we can see counts as oldest of all.
    return max(again, key=lambda p: seen.get(key(p["text"]), len(recent_messages) + 1))


def compose(p, default_link):
    text = p["text"].strip()
    link = p.get("link", default_link)
    if link and link not in text:
        text += f"\n\n{link}"
    return text


def _call(method, path, params):
    data = urllib.parse.urlencode(params).encode()
    url = f"{GRAPH}/{path}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}")
    else:
        req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        body = body.replace(params.get("access_token", "\0"), "***")
        return e.code, {"error_text": body[:400]}


def page_of(token):
    code, d = _call("GET", "me", {"fields": "id,name", "access_token": token})
    if code >= 400:
        raise RuntimeError(f"Facebook refused the Page key ({code}): {d.get('error_text')}")
    return d["id"], d.get("name", "")


def check_key(token):
    """Problems with the key: wrong type, missing permission, or an expiry date."""
    code, d = _call("GET", "debug_token", {"input_token": token, "access_token": token})
    if code >= 400:
        print(f"[key] could not read the key's details ({code}); posting may still work")
        return []
    d = d.get("data", {})
    problems = []
    if d.get("type") != "PAGE":
        problems.append(f"the key is a {d.get('type')} key, not a Page key")
    if "pages_manage_posts" not in d.get("scopes", []):
        problems.append("the key lacks the pages_manage_posts permission")
    exp = d.get("expires_at", 0)
    when = f"{dt.datetime.fromtimestamp(exp, TZ):%Y-%m-%d %I:%M %p} Central" if exp else "never"
    print(f"[key] expires: {when}")
    if exp:
        problems.append("the key expires; make the never-expiring Page key (extend the user key first)")
    return problems


def recent_posts(page_id, token):
    code, d = _call("GET", f"{page_id}/posts", {"fields": "message,created_time", "limit": 60, "access_token": token})
    if code >= 400:
        raise RuntimeError(f"Facebook would not list the Page's posts ({code}): {d.get('error_text')}")
    return d.get("data", [])


def posted_within(posts, now, span=RECENT):
    if not posts:
        return False
    when = dt.datetime.strptime(posts[0]["created_time"], "%Y-%m-%dT%H:%M:%S%z")
    return now - when < span


def publish(page_id, token, text, image):
    if image:
        code, d = _call("POST", f"{page_id}/photos", {"url": image, "caption": text, "access_token": token})
        if code < 400:
            pid = d.get("post_id") or f"{page_id}_{d['id']}"
            return f"https://www.facebook.com/{pid.replace('_', '/posts/', 1)}"
        print(f"[post] photo post refused ({code}): {d.get('error_text')}; posting as text")
    code, d = _call("POST", f"{page_id}/feed", {"message": text, "access_token": token})
    if code >= 400:
        raise RuntimeError(f"Facebook refused the post ({code}): {d.get('error_text')}")
    return f"https://www.facebook.com/{d['id'].replace('_', '/posts/', 1)}"


def main(now=None):
    now = now or dt.datetime.now(TZ)
    dry = os.environ.get("DRY_RUN") == "1"
    data = load()
    token = os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not data.get("posting") and not dry:
        print('"posting" is off in social/facebook-posts.json; nothing posted.')
        return
    if not token:
        if dry:
            p = pick(data["posts"], [], now.date())
            print("[dry run] no Page key yet. With an empty Page the first post would be:\n")
            print(compose(p, data.get("link")) if p else "(nothing due)")
            return
        print("No Page key yet (repo secret FB_PAGE_TOKEN); nothing posted.")
        return
    page_id, name = page_of(token)
    want = os.environ.get("FB_PAGE_ID", "").strip()
    if want and want != page_id:
        raise RuntimeError(f"the key belongs to Page {page_id} ({name}), not FB_PAGE_ID {want}")
    print(f"[key] Page: {name} ({page_id})")
    if dry:
        for prob in check_key(token):
            print(f"[key] PROBLEM: {prob}")
    posts = recent_posts(page_id, token)
    if not dry and os.environ.get("FORCE") != "1" and posted_within(posts, now):
        print("The Page already posted in the last 18 hours; nothing to do.")
        return
    p = pick(data["posts"], [x.get("message", "") for x in posts], now.date())
    if not p:
        print("Nothing due to post.")
        return
    text = compose(p, data.get("link"))
    image = p.get("image", data.get("image"))
    if dry:
        print(f"[dry run] would post (image {image}):\n\n{text}")
        return
    print(f"Posted: {publish(page_id, token, text, image)}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError) as e:
        print(f"ERROR: {e}")
        sys.exit(1)
