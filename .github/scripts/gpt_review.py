"""Ask OpenAI's GPT to review site copy or screenshots.

Reads <dir>/request.txt and every .png/.jpg in <dir>, writes <dir>/gpt-review.md.
Picks the newest full GPT model this key can use (via /v1/models); never prints the key.
"""
import base64, glob, json, os, re, sys, urllib.request, urllib.error

KEY = os.environ.get("OPENAI_API_KEY", "")
BASE = "https://api.openai.com/v1"
SKIP = ("mini", "nano", "audio", "realtime", "image", "search", "transcribe", "tts", "codex", "instruct", "embedding", "chat-latest", "oss")


def call(path, body=None):
    req = urllib.request.Request(BASE + path, json.dumps(body).encode() if body else None,
                                 {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())


def models():
    """Full GPT models, newest version first (e.g. gpt-6 before gpt-5.2 before gpt-4.1)."""
    try:
        ids = [m["id"] for m in call("/models").get("data", [])]
    except Exception as e:
        print("model list failed:", e); return ["gpt-5"]
    ids = [i for i in ids if i.startswith("gpt-") and not any(s in i for s in SKIP) and not re.search(r"\d{4}-\d\d-\d\d", i)]
    def ver(i):
        m = re.match(r"gpt-(\d+)(?:\.(\d+))?", i)
        return (int(m.group(1)), int(m.group(2) or 0), "pro" in i, -len(i)) if m else (0, 0, False, 0)
    return sorted(ids, key=ver, reverse=True)


def main(folder):
    out = os.path.join(folder, "gpt-review.md")
    if not KEY:
        open(out, "w").write("OPENAI_API_KEY secret is missing.\n"); return
    content = [{"type": "input_text", "text": open(os.path.join(folder, "request.txt"), encoding="utf-8").read()}]
    for f in sorted(glob.glob(os.path.join(folder, "*.png")) + glob.glob(os.path.join(folder, "*.jpg"))):
        mime = "image/png" if f.endswith(".png") else "image/jpeg"
        content.append({"type": "input_text", "text": f"Screenshot: {os.path.basename(f)}"})
        content.append({"type": "input_image", "image_url": f"data:{mime};base64," + base64.b64encode(open(f, "rb").read()).decode()})
    notes = []
    for m in [x for x in models() if "pro" not in x][:3] + ["gpt-5"]:
        try:
            data = call("/responses", {"model": m, "input": [{"role": "user", "content": content}]})
            text = data.get("output_text") or "".join(c.get("text", "") for o in data.get("output", [])
                                                      for c in o.get("content", []) or [] if c.get("type") == "output_text")
            if text:
                open(out, "w").write(f"<!-- model: {m} -->\n{text}\n"); print(f"review from {m}"); return
            notes.append(f"{m}: no text in reply")
        except urllib.error.HTTPError as e:
            notes.append(f"{m}: {e.code} {e.read().decode(errors='replace')[:200]}")
        except Exception as e:
            notes.append(f"{m}: {e}")
    open(out, "w").write("GPT review failed:\n" + "\n".join(notes) + "\n"); print("\n".join(notes))


if __name__ == "__main__":
    main(sys.argv[1])
