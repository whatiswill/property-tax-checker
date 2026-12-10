"""Opens a file-share page and prints its visible text and the data requests it makes (names and sizes, no file contents)."""
import sys
from playwright.sync_api import sync_playwright

url = sys.argv[1]
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    seen = []

    def on_response(r):
        if "webapi" in r.url or "entry.cgi" in r.url:
            try:
                body = r.text()[:3000]
            except Exception as e:  # binary or gone
                body = repr(e)
            seen.append((r.request.method, r.url[:300], (r.request.post_data or "")[:600], body))
    page.on("response", on_response)
    page.goto(url, wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(8000)
    print("URL", page.url)
    print("TITLE", page.title())
    print("TEXT", page.inner_text("body")[:4000])
    for s in seen:
        print("REQ", s)
    b.close()
