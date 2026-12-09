"""Ask Gemini to review screenshots of the site.

Reads <dir>/request.txt (the question) and every .png/.jpg in <dir>, writes <dir>/gemini-review.md.
Tries a few text models in order; never prints the key.
"""
import base64, glob, json, os, sys, urllib.request, urllib.error

KEY = os.environ.get("GEMINI_API_KEY", "")
BASE = "https://generativelanguage.googleapis.com/v1beta"
MODELS = ["gemini-3.1-pro-preview", "gemini-3.8-flash"]


def listed():
    """Text models this key can use, newest pro models first."""
    try:
        req = urllib.request.Request(f"{BASE}/models?pageSize=200", headers={"x-goog-api-key": KEY})
        with urllib.request.urlopen(req, timeout=60) as r:
            ms = json.loads(r.read()).get("models", [])
    except Exception:
        return []
    names = [m["name"].split("/", 1)[1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])
             and "gemini" in m["name"] and not any(x in m["name"] for x in ("image", "tts", "audio", "embedding", "live", "banana"))]
    return sorted(names, key=lambda n: ("pro" not in n, "lite" in n, n), reverse=False)


def ask(model, parts):
    body = {"contents": [{"role": "user", "parts": parts}]}
    req = urllib.request.Request(f"{BASE}/models/{model}:generateContent", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            data = json.loads(r.read())
        text = "".join(p.get("text", "") for c in data.get("candidates", []) for p in c.get("content", {}).get("parts", []))
        return text or None, "no text in reply"
    except urllib.error.HTTPError as e:
        return None, f"{e.code} {e.read().decode(errors='replace')[:200]}"


def main(folder):
    out = os.path.join(folder, "gemini-review.md")
    if not KEY:
        open(out, "w").write("GEMINI_API_KEY secret is missing.\n"); return
    parts = [{"text": open(os.path.join(folder, "request.txt"), encoding="utf-8").read()}]
    for f in sorted(glob.glob(os.path.join(folder, "*.png")) + glob.glob(os.path.join(folder, "*.jpg"))):
        parts.append({"text": f"Screenshot: {os.path.basename(f)}"})
        parts.append({"inline_data": {"mime_type": "image/png" if f.endswith(".png") else "image/jpeg",
                                      "data": base64.b64encode(open(f, "rb").read()).decode()}})
    notes = []
    for m in MODELS + [n for n in listed() if n not in MODELS][:6]:
        text, why = ask(m, parts)
        if text:
            open(out, "w").write(f"<!-- model: {m} -->\n{text}\n"); print(f"review from {m}"); return
        notes.append(f"{m}: {why}")
    open(out, "w").write("Gemini review failed:\n" + "\n".join(notes) + "\n"); print("\n".join(notes))


if __name__ == "__main__":
    main(sys.argv[1])
