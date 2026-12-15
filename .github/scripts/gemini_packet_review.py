"""Ask Gemini to review real appeal packets, one check at a time.

Reads <dir>/context.md (rules every reviewer must respect), every <dir>/request-*.txt (one check each) and every
.pdf in <dir>. Writes <dir>/review-<name>.md for each request. Never prints the key.
"""
import base64, glob, json, os, sys, urllib.request, urllib.error

KEY = os.environ.get("GEMINI_API_KEY", "")
BASE = "https://generativelanguage.googleapis.com/v1beta"
MODELS = ["gemini-3.1-pro-preview", "gemini-3.8-flash"]


def ask(model, parts):
    body = {"contents": [{"role": "user", "parts": parts}]}
    req = urllib.request.Request(f"{BASE}/models/{model}:generateContent", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            data = json.loads(r.read())
        text = "".join(p.get("text", "") for c in data.get("candidates", []) for p in c.get("content", {}).get("parts", []))
        return text or None, "no text in reply"
    except urllib.error.HTTPError as e:
        return None, f"{e.code} {e.read().decode(errors='replace')[:300]}"
    except Exception as e:  # timeouts
        return None, repr(e)[:300]


def main(folder):
    if not KEY:
        open(os.path.join(folder, "review-error.md"), "w").write("GEMINI_API_KEY secret is missing.\n"); return
    context = open(os.path.join(folder, "context.md"), encoding="utf-8").read()
    pdfs = []
    for f in sorted(glob.glob(os.path.join(folder, "*.pdf"))):
        pdfs.append({"text": f"Packet file: {os.path.basename(f)}"})
        pdfs.append({"inline_data": {"mime_type": "application/pdf", "data": base64.b64encode(open(f, "rb").read()).decode()}})
    for req in sorted(glob.glob(os.path.join(folder, "request-*.txt"))):
        name = os.path.basename(req)[len("request-"):-4]
        parts = [{"text": context}, {"text": open(req, encoding="utf-8").read()}] + pdfs
        notes = []
        for m in MODELS:
            text, why = ask(m, parts)
            if text:
                open(os.path.join(folder, f"review-{name}.md"), "w").write(f"<!-- model: {m} -->\n{text}\n"); print(f"{name}: {m}"); break
            notes.append(f"{m}: {why}")
        else:
            open(os.path.join(folder, f"review-{name}.md"), "w").write("Gemini review failed:\n" + "\n".join(notes) + "\n"); print(name, notes)


if __name__ == "__main__":
    main(sys.argv[1])
