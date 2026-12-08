# Fair Assessment Check

Free "Is my home over-assessed?" checker for Minnesota homeowners, starting with Dakota County.

- `site/` is the whole website (static; hosted on Cloudflare Pages, output folder `site`, no build command).
- `.github/workflows/county-data.yml` runs every Monday: downloads the free Metro Regional Parcel Dataset (`fetch_parcels.sh`), builds one JSON file per city (`build_data.py`) into `site/data/dakota/`, and commits it, which redeploys the site.
- Reminder sign-ups go to MailerLite (`SIGNUP_URL` in `site/index.html`).
- The single address box uses `site/data/find/` (built by `build_data.py`): one small file per house number % 1000.
- Tests: `python -m pytest tests -q`.

Rules: the page shows the county's own public numbers and never states what a home is worth (Minnesota licenses appraisers, ch. 82B); only owners or Minnesota lawyers appear in Tax Court (Minn. R. 8610.0010), so this is self-help only. No owner names, emails or keys in the repo.
