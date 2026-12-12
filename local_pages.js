#!/usr/bin/env node
/* Local "sold below value" pages: one static page per Ohio county and Massachusetts town where the appeal packet
   is on sale, a hub at /local/, plus sitemap.xml and robots.txt. Run after build_data.py (the weekly data job does):
     node local_pages.js            (reads site/, writes site/local/, site/sitemap.xml, site/robots.txt)
   The numbers come from the same public records the checker uses. Every figure is a count of recorded sales or a
   comparison with county values; no page says what any home is worth. */
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');

const ROOT = process.argv[2] || __dirname, SITE = path.join(ROOT, 'site'), OUT = path.join(SITE, 'local');
const ORIGIN = 'https://fairassessmentcheck.com';
const SINCE = '2025-01-01';          // sales counted: closed on or after this date
const GAP = 10000;                   // "below" means at least this many dollars under the current value
const SAMPLE = 500;                  // homes compared per place for the "stands above similar homes" share
const MIN_PLACE_SALES = 60;          // a city or ZIP group needs this many counted sales to get its own row

const ctx = { console, Date, Math, JSON, Object, String, Array, Number, isNaN };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(SITE, 'compare.js'), 'utf8') + ';this.FAC=FAC;', ctx);
const FAC = ctx.FAC;
const index = JSON.parse(fs.readFileSync(path.join(SITE, 'data', 'index.json'), 'utf8'));

/* Each Ohio board's own filing page, as the packet uses it (server/packet_app.js). */
const filing = {};
try {
  const src = fs.readFileSync(path.join(ROOT, 'server', 'packet_app.js'), 'utf8');
  for (const m of src.matchAll(/'([a-z-]+-oh)':\{county:'[^']+'[^]*?filing:'([^']+)'/g)) filing[m[1]] = m[2];
} catch { /* pages still build; they fall back to a search link */ }

const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const slug = s => String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const pct = (a, b) => b ? Math.round(100 * a / b) : 0;
const num = n => Math.round(n).toLocaleString('en-US');
const oneIn = p => p >= 45 ? 'about half' : p >= 30 ? `about 1 in ${Math.round(100 / p)}` : p >= 3 ? `about 1 in ${Math.round(100 / p)}` : 'very few';
const builtDate = (() => { const d = new Date(index.built || Date.now()); return isNaN(d) ? '' : d.toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' }); })();

/* Counted sale: on or after SINCE, at a price of at least half the current value (lower prices are usually
   transfers between relatives, foreclosures or partial interests, not open-market sales). */
function salesStats(homes) {
  let n = 0, below = 0;
  for (const h of homes) {
    if (!(h.price > 0) || !h.sale || h.sale < SINCE || h.price < 0.5 * h.emv) continue;
    n++; if (h.price <= h.emv - GAP) below++;
  }
  return { n, below };
}

/* Share of sampled homes whose value per square foot stands above at least 3 of 4 similar nearby homes by $10,000+
   (the checker's "Take a closer look" result). */
function standsAbove(files, total) {
  let tested = 0, over = 0;
  for (const f of files) {
    const want = Math.max(1, Math.round(SAMPLE * f.homes.length / total)), step = Math.max(1, Math.floor(f.homes.length / want));
    for (let i = 0; i < f.homes.length; i += step) {
      const r = FAC.compare({ ...f.homes[i] }, f.homes.map(h => ({ ...h })));
      if (!r) continue; tested++; if (r.verdict === 'over') over++;
    }
  }
  return { tested, over };
}

const load = (c, file) => JSON.parse(fs.readFileSync(path.join(SITE, 'data', c.slug, file), 'utf8')).map(FAC.toHome);

const places = [];
for (const c of index.counties) {
  if (c.state === 'OH' && FAC.SELL_IN.includes(c.slug)) {
    const files = c.cities.map(t => ({ name: t.name, homes: load(c, t.file) }));
    const all = files.flatMap(f => f.homes), s = salesStats(all), a = standsAbove(files, all.length);
    const parts = files.map(f => ({ name: f.name, ...salesStats(f.homes) })).filter(p => p.n >= MIN_PLACE_SALES)
      .sort((x, y) => y.below / y.n - x.below / x.n);
    places.push({ kind: 'oh', name: `${c.name} County`, state: 'Ohio', slug: `${slug(c.name)}-county-oh`, county: c,
      homes: all.length, ...s, ...a, parts, check: `/?c=${c.slug}`, filing: filing[c.slug] });
  }
  if (c.state === 'MA') for (const t of c.cities) {
    if (!FAC.maOpen(`${c.slug}/${t.file}`)) continue;
    const homes = load(c, t.file), s = salesStats(homes), a = standsAbove([{ homes }], homes.length);
    places.push({ kind: 'ma', name: t.name, state: 'Massachusetts', slug: `${slug(t.name)}-ma`, county: c,
      homes: homes.length, ...s, ...a, parts: [], check: '/?st=ma' });
  }
}
places.sort((a, b) => a.state.localeCompare(b.state) || a.name.localeCompare(b.name));

const CSS = `:root{--ink:#1b1d21;--body:#3a3f47;--mute:#6b7280;--line:#e5e7eb;--char:#26282c;--teal:#0e7490;--teal-d:#0b5c72;--coral:#ef4b3f;--brick:#b91c1c;--tint:#f6f7f8}
*{box-sizing:border-box}body{margin:0;color:var(--body);font:16px/1.6 Inter,system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--teal)}.wrap{max-width:760px;margin:0 auto;padding:0 20px}
header{background:var(--char)}header .wrap{display:flex;align-items:center;height:64px}header a{display:flex;align-items:center;gap:10px;color:#fff;text-decoration:none;font-weight:700}header img{width:34px;height:34px}
.hero{background:var(--char);color:#d4d6da;padding:28px 0 36px}.eyebrow{font-size:13px;font-weight:600;color:#f3a29b;letter-spacing:.02em}
h1,h2{font-family:"Bricolage Grotesque",Inter,sans-serif;color:var(--ink);letter-spacing:-.02em;line-height:1.12;margin:0}.hero h1{color:#fff;font-size:clamp(28px,6.5vw,42px);margin:10px 0 12px}
h2{font-size:22px;margin:0 0 10px}.hero p{margin:0;max-width:600px}
.stats{display:grid;gap:12px;margin:26px 0 0}@media(min-width:620px){.stats{grid-template-columns:1fr 1fr}}
.stat{background:#fff;border-radius:12px;padding:16px 18px;color:var(--body)}.stat b{display:block;font:600 32px/1.1 "IBM Plex Mono",ui-monospace,monospace;color:var(--brick)}.stat span{font-size:14px}
.btn{display:inline-flex;align-items:center;justify-content:center;min-height:52px;padding:0 24px;border-radius:10px;background:var(--teal);color:#fff;font-weight:700;text-decoration:none;margin-top:22px}.btn:hover{background:var(--teal-d);color:#fff}
section{padding:30px 0;border-bottom:1px solid var(--line)}section p{margin:0 0 10px}
.due{background:var(--tint);border-left:4px solid var(--coral);padding:14px 16px;border-radius:8px}
table{width:100%;border-collapse:collapse;font-size:15px}th,td{text-align:left;padding:9px 6px;border-bottom:1px solid var(--line)}td.n,th.n{text-align:right;font-family:"IBM Plex Mono",ui-monospace,monospace}
.list a{display:block;padding:10px 0;border-bottom:1px solid var(--line);text-decoration:none;color:var(--ink);font-weight:600}.list a span{float:right;font-weight:500;color:var(--brick);font-family:"IBM Plex Mono",ui-monospace,monospace}
footer{font-size:13px;color:var(--mute);padding:26px 0 40px}`;

const head = (title, desc, url) => `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(title)}</title><meta name="description" content="${esc(desc)}"><link rel="canonical" href="${ORIGIN}${url}">
<meta property="og:title" content="${esc(title)}"><meta property="og:description" content="${esc(desc)}"><meta property="og:image" content="${ORIGIN}/brand/share.png"><meta property="og:type" content="article">
<meta name="theme-color" content="#26282c"><link rel="icon" href="/brand/icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/brand/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=Bricolage+Grotesque:opsz,wght@12..96,700&family=IBM+Plex+Mono:wght@600&display=swap" rel="stylesheet">
<style>${CSS}</style></head><body>
<header><div class="wrap"><a href="/"><img src="/brand/icon.svg" alt="">Fair Assessment Check</a></div></header>`;

const FOOT = `<footer><div class="wrap"><p>These are counts of public county and state records, not an appraisal, not an opinion of what any home is worth, and not legal advice. Fair Assessment Check is independent and not affiliated with any county, town or government office. We never file for anyone. Deadlines and rules can change; check with your county or town.</p>
<p><a href="/local/">All places</a> · <a href="/">Check an address</a></p></div></footer></body></html>\n`;

function deadline(p) {
  if (p.kind === 'ma') return `<p class="due"><b>Abatement applications are due February 1, 2027.</b> ${esc(p.name)} sends quarterly tax bills, so the application (State Tax Form 128) goes to the town's Board of Assessors by the due date of the first actual bill of fiscal 2027. It is free to apply, and a postmark counts. Keep paying your bill on time while you wait.</p>`;
  const open = p.county.slug === 'franklin-oh' ? 'The board is taking complaints now, until March 31, 2027.' : 'The board takes complaints from January 1 to March 31, 2027.';
  const link = p.filing ? ` <a href="${esc(p.filing)}" rel="nofollow">The board's filing page</a>.` : '';
  return `<p class="due"><b>Board of Revision complaints are due March 31, 2027.</b> ${open} Filing is free.${link} Ohio boards decide mostly on sales and appraisals, so a recent sale of your home, or of similar homes nearby, is the strongest evidence.</p>`;
}

function page(p) {
  const share = pct(p.below, p.n), above = pct(p.over, p.tested), where = p.kind === 'oh' ? `${p.name}, Ohio` : `${p.name}, Massachusetts`;
  const valueWord = p.kind === 'oh' ? "county's value" : 'assessment';
  const title = `${where}: ${share}% of recent home sales came in below the ${p.kind === 'oh' ? 'county value' : 'assessment'}`;
  const desc = `Of ${num(p.n)} homes sold in ${p.name} since January 2025, ${share}% sold for $10,000 or more below the ${valueWord} now on record. Check your own address free.`;
  const rows = p.parts.slice(0, 15).map(x => `<tr><td>${esc(x.name)}</td><td class="n">${num(x.n)}</td><td class="n">${pct(x.below, x.n)}%</td></tr>`).join('');
  return head(title, desc, `/local/${p.slug}/`) + `
<div class="hero"><div class="wrap">
<div class="eyebrow">${esc(where)} · public records${builtDate ? ', updated ' + esc(builtDate) : ''}</div>
<h1>${share}% of recent ${esc(p.name)} home sales came in $10,000+ below the ${valueWord}</h1>
<p>That is ${oneIn(share)} homes sold since January 2025. If yours looks high too, you can ask for a review yourself, for free.</p>
<div class="stats">
<div class="stat"><b>${share}%</b><span>of ${num(p.n)} homes sold since Jan 2025 went for at least $10,000 less than the ${valueWord} on record</span></div>
<div class="stat"><b>${above}%</b><span>of homes are valued higher per square foot than at least 3 of 4 similar homes nearby, by $10,000 or more</span></div>
</div>
<a class="btn" href="${p.check}">Check your address free</a>
</div></div>
<main class="wrap">
<section><h2>The deadline</h2>${deadline(p)}</section>
${rows ? `<section><h2>By area</h2><p>Areas with at least ${MIN_PLACE_SALES} counted sales, highest share first.</p><table><thead><tr><th>Area</th><th class="n">Sales</th><th class="n">Below</th></tr></thead><tbody>${rows}</tbody></table></section>` : ''}
<section><h2>How we counted</h2>
<p>We looked at all ${num(p.homes)} houses and condos in the ${p.kind === 'oh' ? "auditor's" : "state's"} public parcel records for ${esc(p.name)}. A sale counts if it closed on or after January 1, 2025 at a price of at least half the ${valueWord}; lower prices are usually transfers between relatives or other sales that are not on the open market. "Below" means the price was at least $10,000 under the ${valueWord} on record today.</p>
<p>A sale below the value does not by itself mean that home is valued too high: homes differ in condition, updates and lot. The free check lines your home up against the 25 nearest similar homes and recent sales, so you can decide whether to ask for a review.</p>
<p><a href="${p.check}">Check your address</a>. The check is free with no sign-up. An optional $39 do-it-yourself packet is offered when the numbers support asking for a review.</p>
</section>
</main>` + FOOT;
}

function hub() {
  const by = st => places.filter(p => p.state === st).map(p => `<a href="/local/${p.slug}/">${esc(p.name)}<span>${pct(p.below, p.n)}%</span></a>`).join('');
  return head('Recent home sales below the county value, by place | Fair Assessment Check',
    'For each Ohio county and Massachusetts town covered: the share of homes sold since January 2025 for $10,000 or more below the value on record.', '/local/') + `
<div class="hero"><div class="wrap"><div class="eyebrow">Public records${builtDate ? ', updated ' + esc(builtDate) : ''}</div>
<h1>Where recent home sales came in below the value on record</h1>
<p>Share of homes sold since January 2025 for at least $10,000 less than the county value or town assessment. Places where a review can still be requested this season.</p>
<a class="btn" href="/">Check your address free</a></div></div>
<main class="wrap">
<section><h2>Ohio counties</h2><p>Board of Revision complaints are due March 31, 2027.</p><div class="list">${by('Ohio')}</div></section>
<section><h2>Massachusetts towns</h2><p>Abatement applications are due February 1, 2027.</p><div class="list">${by('Massachusetts')}</div></section>
</main>` + FOOT;
}

fs.rmSync(OUT, { recursive: true, force: true });
for (const p of places) {
  fs.mkdirSync(path.join(OUT, p.slug), { recursive: true });
  fs.writeFileSync(path.join(OUT, p.slug, 'index.html'), page(p));
}
fs.writeFileSync(path.join(OUT, 'index.html'), hub());
const urls = ['/', '/local/', ...places.map(p => `/local/${p.slug}/`)];
fs.writeFileSync(path.join(SITE, 'sitemap.xml'), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.map(u => `<url><loc>${ORIGIN}${u}</loc></url>`).join('\n')}\n</urlset>\n`);
fs.writeFileSync(path.join(SITE, 'robots.txt'), `User-agent: *\nAllow: /\nDisallow: /packet\n\nSitemap: ${ORIGIN}/sitemap.xml\n`);
fs.writeFileSync(path.join(OUT, 'numbers.json'), JSON.stringify(places.map(p => ({ place: `${p.name}, ${p.state}`, page: `/local/${p.slug}/`, homes: p.homes, sales: p.n, below: p.below, below_pct: pct(p.below, p.n), stands_above_pct: pct(p.over, p.tested) })), null, 1) + '\n');
console.log(`${places.length} local pages written to ${path.relative(ROOT, OUT)}/`);
