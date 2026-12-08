# Fair Assessment Check

Free "Is my home over-assessed?" checker for Minnesota homeowners, covering eight counties plus Minneapolis and Moorhead.

- `site/` is the whole website (static; hosted on Cloudflare Pages, output folder `site`, no build command).
- `.github/workflows/county-data.yml` runs every Monday: downloads the free Metro Regional Parcel Dataset (`fetch_parcels.sh`), builds one JSON file per city (`build_data.py`) into `site/data/dakota/`, and commits it, which redeploys the site.
- Reminder sign-ups go to MailerLite (`SIGNUP_URL` in `site/index.html`).
- The single address box uses `site/data/find/` (built by `build_data.py`): one small file per house number % 1000.
- `site/packet.html` is the paid appeal packet page. It is an empty shell: the code and letters come from the Cloudflare Pages Function `functions/api/packet-code.js` (packet code in `server/packet_app.js`; after changing it run `python server/build_packet_code.py`), which sends them only for `packet.html?sample=1` (made-up demo home) or after Stripe confirms the Checkout Session in `packet.html?paid=cs_...` was paid. The home comes from the session's `client_reference_id`, which the checker's buy button sets, so one payment opens one home. Secrets live in Cloudflare Pages settings, never in this repo: `STRIPE_KEY` (restricted key, read-only on Checkout Sessions), optional `PAYMENT_LINK` (the `plink_...` id, to accept only that link) and `ALLOW_TEST=1` (previews only). Selling is switched off by `SELLING=false` in `site/compare.js`; while off, the checker shows no buy button. `site/compare.js` holds the comparison both pages share.
- Tests: `python -m pytest tests -q`.

Rules: the page shows the county's own public numbers and never states what a home is worth (Minnesota licenses appraisers, ch. 82B); only owners or Minnesota lawyers appear in Tax Court (Minn. R. 8610.0010), so this is self-help only. No owner names, emails or keys in the repo.
