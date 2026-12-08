# Fair Assessment Check

Free "Is my home over-assessed?" checker for Minnesota homeowners, covering eight counties plus Minneapolis and Moorhead.

- `site/` is the whole website (static; hosted on Cloudflare Pages, output folder `site`, no build command).
- `.github/workflows/county-data.yml` runs every Monday: downloads the free Metro Regional Parcel Dataset (`fetch_parcels.sh`), builds one JSON file per city (`build_data.py`) into `site/data/dakota/`, and commits it, which redeploys the site.
- Reminder sign-ups go to MailerLite (`SIGNUP_URL` in `site/index.html`).
- The single address box uses `site/data/find/` (built by `build_data.py`): one small file per house number % 1000.
- `site/packet.html` is the draft appeal packet (printable, built in the browser from the same data; `packet.html?county=dakota&city=Apple%20Valley&pin=...`, or no parameters for a demo home). Selling is switched off by `SELLING=false` in `site/compare.js`; while off, the checker shows no buy button and the packet page is an unlinked draft. When on, the checker offers the packet ($39 Stripe Payment Link) for homes valued above similar homes, and the packet opens after payment (honour-system unlock kept in the browser; there is no server). `site/compare.js` holds the comparison both pages share.
- Tests: `python -m pytest tests -q`.

Rules: the page shows the county's own public numbers and never states what a home is worth (Minnesota licenses appraisers, ch. 82B); only owners or Minnesota lawyers appear in Tax Court (Minn. R. 8610.0010), so this is self-help only. No owner names, emails or keys in the repo.
