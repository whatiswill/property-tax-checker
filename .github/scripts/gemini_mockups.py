"""Turn each 'name | prompt' line of a prompts file into an image from Gemini.

Writes <out>/<name>.png (or .jpg) and <out>/log.txt (what happened, never the key).
Tries the newer interactions endpoint first, then generateContent, across a few image models.
"""
import base64, json, os, sys, urllib.request, urllib.error

KEY = os.environ.get("GEMINI_API_KEY", "")
BASE = "https://generativelanguage.googleapis.com/v1beta"
MODELS = ["gemini-nano-banana-2.1", "gemini-3-pro-image", "gemini-3.1-flash-image", "gemini-2.5-flash-image"]


def post(url, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")[:400]


def find_images(node, found):
    """Collect (mime, base64) pairs from anywhere in a response."""
    if isinstance(node, dict):
        data = node.get("data")
        mime = node.get("mime_type") or node.get("mimeType") or ""
        if isinstance(data, str) and len(data) > 1000 and (mime.startswith("image") or not mime):
            found.append((mime or "image/png", data))
        for v in node.values():
            find_images(v, found)
    elif isinstance(node, list):
        for v in node:
            find_images(v, found)
    return found


def generate(prompt, ratio):
    tries = []
    for m in MODELS:
        tries.append((m, f"{BASE}/interactions", {"model": m, "input": [{"type": "text", "text": prompt}],
                      "response_format": {"type": "image", "aspect_ratio": ratio}}))
        tries.append((m, f"{BASE}/models/{m}:generateContent", {"contents": [{"parts": [{"text": prompt}]}],
                      "generationConfig": {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": ratio}}}))
    notes = []
    for model, url, body in tries:
        status, resp = post(url, body)
        if status == 200:
            imgs = find_images(resp, [])
            if imgs:
                return model, imgs, notes
            notes.append(f"{model} {url.rsplit('/',1)[-1]}: 200 but no image")
        else:
            notes.append(f"{model} {url.rsplit('/',1)[-1]}: {status} {str(resp)[:200]}")
    return None, [], notes


def main(prompts_file, out):
    os.makedirs(out, exist_ok=True)
    log = []
    if not KEY:
        log.append("GEMINI_API_KEY secret is missing.")
    else:
        for line in open(prompts_file, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#") or "|" not in line:
                continue
            parts = [p.strip() for p in line.split("|")]
            name, ratio, prompt = (parts[0], parts[1], "|".join(parts[2:])) if len(parts) > 2 else (parts[0], "9:16", parts[1])
            model, imgs, notes = generate(prompt, ratio)
            log += [f"[{name}] " + n for n in notes]
            for i, (mime, data) in enumerate(imgs[:2]):
                ext = "jpg" if "jpeg" in mime else "png"
                path = os.path.join(out, f"{name}{'' if i == 0 else '-' + str(i + 1)}.{ext}")
                open(path, "wb").write(base64.b64decode(data))
                log.append(f"[{name}] saved {path} from {model}")
            if not imgs:
                log.append(f"[{name}] FAILED")
    open(os.path.join(out, "log.txt"), "w").write("\n".join(log) + "\n")
    print("\n".join(log))


if __name__ == "__main__":
    main(*sys.argv[1:3])
