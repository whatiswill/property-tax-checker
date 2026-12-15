"""Download each 'name url' line of a list into a folder; 'js:' urls are rendered in headless Chromium first."""
import os, sys, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (property-tax-checker data robot)"}
CAP = 20_000_000


def browser(url, out):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.goto(url, wait_until="networkidle", timeout=120000)
        page.wait_for_timeout(5000)
        open(out, "w", encoding="utf-8").write(page.content())
        b.close()


def main(listing, folder):
    os.makedirs(folder, exist_ok=True)
    for line in open(listing, encoding="utf-8"):
        parts = line.split()
        if len(parts) != 2 or line.startswith("#"):
            continue
        name, url = parts
        out = os.path.join(folder, os.path.basename(name))
        try:
            if url.startswith("js:"):
                browser(url[3:], out)
            else:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                    data = r.read(CAP + 1)
                if len(data) > CAP:
                    print(name, "too big, skipped"); continue
                open(out, "wb").write(data)
            print(name, "ok", os.path.getsize(out))
        except Exception as e:
            print(name, "FAILED", repr(e)[:300])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
