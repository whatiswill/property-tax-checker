"""Gemini + GPT check of a Facebook post before it goes out (Will, Dec 16 2026: "each post should run through api
reviews").

Runs when a batch of posts is written (workflow facebook-posts-review.yml, on claude/* branches). Each reviewer
answers PASS or FAIL: <reason>, plus an optional NOTE. Their answers are advice (Will, Dec 16: "their advice should
be taken into consideration", not automatic skipping): Claude reads the review file and revises the posts before
the batch is merged. Will finds GPT overly cautious, so weigh its risk worries as one opinion.

Run alone to review every post in social/facebook-posts.json and write social/facebook-posts-review.md:
    python .github/scripts/post_review.py --all
Env: GEMINI_API_KEY, OPENAI_API_KEY. Never prints a key.
"""
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]

RULES = """You are checking one Facebook post for "Fair Assessment Check" (fairassessmentcheck.com), a free tool that
compares a home's assessed value with the 25 nearest similar homes in public records. It also sells an optional $39
do-it-yourself appeal packet, offered only where a home's records support asking for a review, in some Ohio counties
and Massachusetts towns, with a money-back guarantee: if the appeal doesn't lower one year's property tax by at
least $39, the $39 is refunded (fairassessmentcheck.com/guarantee). The owner files the appeal; the company never
files for anyone.

Facts you can rely on (December 2026): Ohio Board of Revision complaints about 2026 values are filed January 1 to
March 31, 2027 (Franklin County's board already takes them), filing is free, and the board can raise a value as well
as lower it. Massachusetts abatement applications (State Tax Form 128) are due with the first actual tax bill,
usually February 1, 2027 in towns with quarterly bills; applying is free and a postmark counts. Minnesota valuation
notices arrive in March 2027. Local sales figures quoted in posts come from the site's own counts of public records.
The tool covers about 20 million homes in 9 states.

FAIL the post only for a hard problem:
- says or implies what a home is "worth", or promises or implies a guaranteed lower value or tax result;
- says the company files, represents or argues for anyone, or gives legal advice as if it were a lawyer;
- claims "proven", "tested", success rates or customer results (there are no outcomes yet);
- names Zillow;
- pitches the tool or packet without making clear it is not an appraisal / not legal advice / not affiliated with
  any county, when the post is mainly a sales pitch for the packet;
- a date, deadline, number or legal statement that conflicts with the facts above or looks wrong;
- anything misleading, spammy (fake urgency, all caps, clickbait), or likely to break Facebook's rules.
Do not FAIL for tone, length, wording you would do differently, or general caution: put those in a NOTE.

Answer in this exact form, nothing else:
Line 1: PASS  or  FAIL: <one sentence naming the hard problem>
Line 2 (optional): NOTE: <one short suggestion>

The post:
"""


def _post(url, body, headers):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read())


def _get(url, headers):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
        return json.loads(r.read())


def gemini(prompt):
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return None
    base = "https://generativelanguage.googleapis.com/v1beta"
    h = {"x-goog-api-key": key}
    names = ["gemini-3.1-pro-preview"]
    try:
        ms = _get(f"{base}/models?pageSize=200", h).get("models", [])
        listed = [m["name"].split("/", 1)[1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])
                  and "pro" in m["name"] and not re.search(r"image|tts|vision|embed", m["name"])]
        names += sorted(listed, reverse=True)[:3]
    except Exception:
        pass
    for m in dict.fromkeys(names):
        try:
            d = _post(f"{base}/models/{m}:generateContent", {"contents": [{"parts": [{"text": prompt}]}]}, h)
            text = "".join(p.get("text", "") for c in d.get("candidates", []) for p in c.get("content", {}).get("parts", []))
            if text.strip():
                return m, text.strip()
        except Exception:
            continue
    return None


GPT_SKIP = ("mini", "nano", "audio", "realtime", "image", "search", "transcribe", "tts", "codex", "instruct",
            "embedding", "chat-latest", "oss", "pro")


def gpt(prompt):
    key = os.environ.get("OPENAI_API_KEY", "")
    if not key:
        return None
    base, h = "https://api.openai.com/v1", {"Authorization": f"Bearer {key}"}
    names = []
    try:
        ids = [m["id"] for m in _get(f"{base}/models", h).get("data", [])]
        ids = [i for i in ids if i.startswith("gpt-") and not any(s in i for s in GPT_SKIP)
               and not re.search(r"\d{4}-\d\d-\d\d", i)]

        def ver(i):
            m = re.match(r"gpt-(\d+)(?:\.(\d+))?", i)
            return (int(m.group(1)), int(m.group(2) or 0), -len(i)) if m else (0, 0, 0)
        names = sorted(ids, key=ver, reverse=True)[:3]
    except Exception:
        pass
    for m in names + ["gpt-5"]:
        try:
            d = _post(f"{base}/responses", {"model": m, "input": prompt}, h)
            text = d.get("output_text") or "".join(c.get("text", "") for o in d.get("output", [])
                                                   for c in o.get("content", []) or [] if c.get("type") == "output_text")
            if text.strip():
                return m, text.strip()
        except Exception:
            continue
    return None


def verdict(text):
    """'PASS' or 'FAIL: ...' from a reviewer's reply (first line that starts with either)."""
    for line in text.splitlines():
        s = line.strip().strip("*").strip()
        if s.upper().startswith("PASS"):
            return "PASS"
        if s.upper().startswith("FAIL"):
            return s
    return "UNCLEAR: " + text.strip().splitlines()[0][:120] if text.strip() else "UNCLEAR"


def review(post_text, reviewers=(("Gemini", gemini), ("GPT", gpt))):
    """(ok, lines). ok only if at least one reviewer answered and none failed it. UNCLEAR does not block."""
    lines, answered, failed = [], 0, False
    for name, fn in reviewers:
        got = fn(RULES + post_text)
        if not got:
            lines.append(f"{name}: no answer")
            continue
        model, text = got
        answered += 1
        v = verdict(text)
        failed |= v.startswith("FAIL")
        note = next((l.strip() for l in text.splitlines() if l.strip().upper().startswith("NOTE")), "")
        lines.append(f"{name} ({model}): {v}" + (f" | {note}" if note else ""))
    return answered > 0 and not failed, lines


def main():
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    import facebook_daily as fb
    data = fb.load()
    out = ["# Gemini + GPT check of every queued post\n"]
    bad = 0
    for i, p in enumerate(data["posts"], 1):
        text = fb.compose(p, data.get("link"))
        when = (f"[This post is scheduled to go out between {p.get('not_before', 'now')} and {p['not_after']}; "
                "judge its dates and urgency as of then.]\n\n") if p.get("not_after") else ""
        ok, lines = review(when + text)
        bad += not ok
        first = text.splitlines()[0]
        out.append(f"\n## {i}. {'OK' if ok else 'BLOCKED'}: {first[:90]}\n\n" + "\n".join(f"- {l}" for l in lines) + "\n")
        print(f"{i:2} {'OK     ' if ok else 'BLOCKED'} {first[:70]}")
    out.insert(1, f"\n{len(data['posts']) - bad} of {len(data['posts'])} posts pass.\n")
    (ROOT / "social" / "facebook-posts-review.md").write_text("".join(out))


if __name__ == "__main__" and "--all" in sys.argv:
    main()
