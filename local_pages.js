#!/usr/bin/env node
/* Local "sold below value" pages: one static page per Ohio county and Massachusetts town where the appeal packet
   is on sale, a hub at /local/, plus sitemap.xml and robots.txt. Run after build_data.py (the weekly data job does):
     node local_pages.js            (reads site/, writes site/local/, site/sitemap.xml, site/robots.txt)
   The numbers come from the same public records the checker uses. Every figure is a count of recorded sales or a
   comparison with county values; no page says what any home is worth. */
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm'), crypto = require('crypto'), os = require('os'), { spawn } = require('child_process');

const ROOT = process.argv.slice(2).find(a => !a.startsWith('--')) || __dirname, SITE = path.join(ROOT, 'site'), OUT = path.join(SITE, 'local');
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
/* Each Ohio board's own filing steps (where the form goes, online or paper, notary), also as the packet states them. */
const filingHow = {};
try {
  const src = fs.readFileSync(path.join(ROOT, 'server', 'packet_app.js'), 'utf8');
  for (const m of src.matchAll(/'([a-z-]+-oh)':\{county:'[^']+'[^]*?filing:'[^']+',\s*how:'((?:[^'\\]|\\.)*)'/g)) filingHow[m[1]] = m[2].replace(/\\(.)/g, '$1');
} catch { /* pages still build without the section */ }

const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const slug = s => String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
/* An address box right on the page: it opens the checker with the address already typed (?a=), so a visitor from
   search starts the check here instead of tapping through and typing again. */
const checkForm = href => { const q = new URLSearchParams(href.split('?')[1] || ''); let hid = ''; q.forEach((v, k) => { hid += `<input type="hidden" name="${esc(k)}" value="${esc(v)}">`; });
  return `<form class="lc" action="/" method="get">${hid}<input name="a" type="text" autocomplete="street-address" enterkeyhint="search" autocapitalize="words" autocorrect="off" spellcheck="false" placeholder="e.g. 123 Main St" aria-label="Your street address" required><button type="submit">Check my home</button></form><p class="lcnote">Free · no sign-up · about 20 seconds</p>`; };
const pct = (a, b) => b ? Math.round(100 * a / b) : 0;
/* Middle of a place (average of its homes' map points), to list the places nearest to it. */
const centre = homes => { let la = 0, lo = 0, k = 0; for (const h of homes) if (h.lat && h.lon) { la += h.lat; lo += h.lon; k++; } return k ? { lat: la / k, lon: lo / k } : null; };
const apart = (a, b) => a && b ? Math.hypot(a.lat - b.lat, (a.lon - b.lon) * Math.cos(a.lat * Math.PI / 180)) : 1e9;
/* Every page in a county, so each page can link to the places next to it: byCounty[county slug] = [{name, slug, homes, at}]. */
const byCounty = {};
const nearLinks = (cslug, self, at, max) => (byCounty[cslug] || []).filter(x => x.slug && x.slug !== self)
  .sort((a, b) => at ? apart(at, a.at) - apart(at, b.at) : b.homes - a.homes).slice(0, max)
  .map(x => `<a href="/local/${x.slug}/">${esc(x.name)}</a>`).join('');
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

/* A place's own figures for its sales page: medians across every home on record, the same by living-area band, and
   how the recent counted sales compare with the value on record. Counts and medians of public records only. */
const BANDS = [[0, 1200, 'Under 1,200'], [1200, 1800, '1,200-1,799'], [1800, 2500, '1,800-2,499'], [2500, Infinity, '2,500+']];
function profile(homes) {
  const vals = [], per = [], size = [], year = [], price = [], ratio = [], bands = BANDS.map(() => ({ n: 0, vals: [], per: [] }));
  for (const h of homes) {
    if (!(h.emv > 0)) continue;
    vals.push(h.emv);
    if (h.year > 1700) year.push(h.year);
    if (h.sqft > 0) {
      size.push(h.sqft); per.push(h.emv / h.sqft);
      const b = bands[BANDS.findIndex(x => h.sqft >= x[0] && h.sqft < x[1])]; b.n++; b.vals.push(h.emv); b.per.push(h.emv / h.sqft);
    }
    if (h.price > 0 && h.sale && h.sale >= SINCE && h.price >= 0.5 * h.emv) { price.push(h.price); ratio.push(h.emv / h.price); }
  }
  const mid = a => Math.round(FAC.median(a) || 0);
  return { midValue: mid(vals), midPer: mid(per), midSize: mid(size), midYear: mid(year), midPrice: mid(price),
    ratio: Math.round(100 * (FAC.median(ratio) || 0)), bands: bands.map(b => ({ n: b.n, midValue: mid(b.vals), midPer: mid(b.per) })) };
}

/* Share of sampled homes whose value per square foot stands above at least 3 of 4 similar nearby homes by $10,000+
   (the checker's "Take a closer look" result). */
async function standsAbove(c, files, total) {
  let tested = 0, over = 0;
  for (const f of files) {
    const want = Math.max(1, Math.round(SAMPLE * f.homes.length / total)), step = Math.max(1, Math.floor(f.homes.length / want));
    for (let i = 0; i < f.homes.length; i += step) {
      const r = await check(c, f, f.homes[i]);
      if (!r) continue; tested++; if (r.verdict === 'over') over++;
    }
  }
  return { tested, over };
}
/* The checker's own comparison (FAC.compareNear): the 25 nearest similar homes, across town and ZIP files where the
   same office sets the values. */
const boxCache = {}, fileCache = {};
function check(c, f, you) {
  if (!(c.slug in boxCache)) { try { boxCache[c.slug] = JSON.parse(fs.readFileSync(path.join(SITE, 'data', 'boxes', c.slug + '.json'), 'utf8')); } catch { boxCache[c.slug] = null; } }
  const loadPath = p => fileCache[p] || (fileCache[p] = JSON.parse(fs.readFileSync(path.join(SITE, 'data', p), 'utf8')).map(FAC.toHome));
  return FAC.compareNear(you, `${c.slug}/${f.file}`, f.homes, loadPath, boxCache[c.slug]);
}

const load = (c, file) => JSON.parse(fs.readFileSync(path.join(SITE, 'data', c.slug, file), 'utf8')).map(FAC.toHome);

/* ---------- Saved county summaries. Reading every home and running the comparisons is what takes the time (about two
   hours for every county), and a data run usually changes only a few counties. Each county's figures are saved in
   local_pages_cache/<county>.json with a fingerprint of everything they come from: this file, site/compare.js, the
   county's entry in index.json, its data files and its boxes file. A county whose fingerprint still matches is not
   read again; change the generator or compare.js and every county is redone. Every page, hub and the sitemap is still
   written fresh on each run, so links and counts always match. `node local_pages.js --full` ignores what is saved.
   The folder sits outside site/, so it is not published. ---------- */
const CACHE = path.join(ROOT, 'local_pages_cache'), FULL = process.argv.includes('--full');
const CODE = crypto.createHash('sha1').update(fs.readFileSync(__filename)).update(fs.readFileSync(path.join(SITE, 'compare.js'))).digest('hex');
function fingerprint(c) {
  const h = crypto.createHash('sha1').update(CODE).update(JSON.stringify(c));
  for (const t of c.cities) h.update('\n' + t.file + '\n').update(fs.readFileSync(path.join(SITE, 'data', c.slug, t.file)));
  try { h.update(fs.readFileSync(path.join(SITE, 'data', 'boxes', c.slug + '.json'))); } catch { h.update('no boxes'); }
  return h.digest('hex');
}

const places = [];
(async () => {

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
.lc{display:flex;margin:20px 0 0;max-width:560px;border-radius:12px;overflow:hidden;background:#fff;box-shadow:0 0 0 1px rgba(255,255,255,.12)}.lc input[name=a]{flex:1;min-width:0;border:0;padding:0 14px;font:500 17px Inter,sans-serif;height:54px;color:var(--ink);outline:0}.lc button{border:0;background:var(--teal);color:#fff;font:700 16px Inter,sans-serif;padding:0 16px;cursor:pointer;white-space:nowrap}.lc button:hover{background:var(--teal-d)}.lcnote{font-size:13px;color:#9ba1a9;margin:8px 0 0!important}
section{padding:30px 0;border-bottom:1px solid var(--line)}section p{margin:0 0 10px}
.due{background:var(--tint);border-left:4px solid var(--coral);padding:14px 16px;border-radius:8px}
ol.steps{margin:0;padding-left:22px}ol.steps li{margin:10px 0}.small{font-size:13px;color:var(--mute)}
table{width:100%;border-collapse:collapse;font-size:15px}th,td{text-align:left;padding:9px 6px;border-bottom:1px solid var(--line)}td.n,th.n{text-align:right;font-family:"IBM Plex Mono",ui-monospace,monospace}
.list a{display:block;padding:10px 0;border-bottom:1px solid var(--line);text-decoration:none;color:var(--ink);font-weight:600}.list a span{float:right;font-weight:500;color:var(--brick);font-family:"IBM Plex Mono",ui-monospace,monospace}
footer{font-size:13px;color:var(--mute);padding:26px 0 40px}
/* Rounded look, matching the home page (Dec 21) */
html{background:#1f2125}body{min-height:100vh;background:radial-gradient(circle at 1px 1px,rgb(20 24 31/.055) 1px,transparent 1.5px) 0 0/26px 26px,#f3f5f8;display:flex;flex-direction:column}
header{background:none;position:relative;z-index:1}
.hero{margin-top:-64px;padding-top:88px!important;background:radial-gradient(70% 120% at 100% 0%,rgb(14 116 144/.42),transparent 70%),radial-gradient(50% 90% at 0% 0%,rgb(239 75 63/.14),transparent 70%),#1f2125;border-radius:0 0 28px 28px;padding-bottom:38px;margin-bottom:14px;box-shadow:0 18px 40px -26px rgb(20 24 31/.7)}
.eyebrow{display:inline-block;font:600 11px/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.12em;text-transform:uppercase;color:#7fd3e6;border:1px solid rgb(127 211 230/.35);border-radius:999px;padding:6px 10px}
section{padding:7px 16px;border:0}
section>.wrap,main.wrap>section{background:#fff;border-radius:22px;padding:22px 20px;box-shadow:0 0 0 1px rgb(20 24 31/.05),0 14px 30px -20px rgb(20 24 31/.28)}
main.wrap{padding:0 16px;width:100%}main.wrap>section{margin:14px 0}
.stat{border-radius:18px;box-shadow:0 14px 28px -18px rgb(0 0 0/.6)}
.btn{border-radius:14px;background:linear-gradient(135deg,#1397b8,#0e7490)}
.lc{border-radius:16px;box-shadow:0 0 0 1px rgb(255 255 255/.14),0 16px 34px -18px rgb(14 116 144/.9)}.lc button{background:linear-gradient(135deg,#1397b8,#0e7490);padding:0 20px}
.due,.box{border-left:0;border-radius:16px;background:#eef6f8}
.due{background:#fdf1ef}
.list a{padding:12px 0;break-inside:avoid}
@media(min-width:560px){.list{column-width:220px;column-gap:30px}}
footer{margin-top:auto;padding:22px 0 40px}footer .wrap{padding:0 36px}
@media(min-width:720px){.hero{border-radius:0 0 36px 36px;padding-bottom:46px}section{padding:8px 20px}main.wrap>section{padding:28px 30px;margin:16px 0}section>.wrap{padding:28px 30px}.wrap{max-width:820px}}
@media print{html,body{background:#fff}section>.wrap,main.wrap>section{box-shadow:none}}`;

/* Breadcrumbs for search engines: [[name, url], ...] from the home page down to this page. */
const crumbsLd = crumbs => !crumbs || !crumbs.length ? '' : `<script type="application/ld+json">${JSON.stringify({ '@context': 'https://schema.org', '@type': 'BreadcrumbList',
  itemListElement: crumbs.map(([name, u], i) => ({ '@type': 'ListItem', position: i + 1, name, item: ORIGIN + u })) }).replace(/</g, '\\u003c')}</script>`;
const head = (title, desc, url, crumbs) => `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(title)}</title><meta name="description" content="${esc(desc)}"><link rel="canonical" href="${ORIGIN}${url}">
<meta property="og:title" content="${esc(title)}"><meta property="og:description" content="${esc(desc)}"><meta property="og:image" content="${ORIGIN}/brand/share.png"><meta property="og:type" content="article"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#26282c"><link rel="icon" href="/brand/icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/brand/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=Bricolage+Grotesque:opsz,wght@12..96,700&family=IBM+Plex+Mono:wght@600&display=swap" rel="stylesheet">
${crumbsLd(crumbs)}<style>${CSS}</style></head><body>
<header><div class="wrap"><a href="/"><img src="/brand/icon.svg" alt="">Fair Assessment Check</a></div></header>`;

/* kind: sales, place or hub. Counts the visit (no address, no IP kept; see functions/api/step.js). */
const FOOT_ = kind => `<footer><div class="wrap"><p>These figures are counts of public county and state records. This is not an appraisal or legal advice. Fair Assessment Check is independent and is not affiliated with any government office. We never file for anyone. Deadlines and rules can change; check with your county or town.</p>
<p><a href="/local/">All places</a> · <a href="/">Check an address</a></p></div></footer><script>try{fetch('/api/step',{method:'POST',keepalive:true,headers:{'content-type':'application/json'},body:JSON.stringify({s:'local',page:'${kind}',ref:(()=>{try{return new URL(document.referrer).hostname}catch{return ''}})()})}).catch(()=>{})}catch{}</script><!-- Cloudflare Web Analytics: cookie-free visit counts --><script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' data-cf-beacon='{"token": "6c8add5579834ba5ba5ab6adc33cbbbf"}'></script></body></html>\n`;

function deadline(p) {
  if (p.kind === 'ma') return `<p class="due"><b>File by the due date on your first actual tax bill${FAC.maDue(`${p.county.slug}/${p.file}`) ? ': ' + esc(FAC.maDue(`${p.county.slug}/${p.file}`)) + ' in ' + esc(p.name) : ', usually February 1, 2027'}.</b> ${esc(p.name)} sends quarterly tax bills, so the application (State Tax Form 128) goes to the ${esc(p.name)} Board of Assessors by the due date of the first actual bill of fiscal 2027. If the actual bills were mailed after December 31, the due date is May 1 or 30 days after mailing, whichever is later. Check the date on your bill. It is free to apply, and a postmark counts. Keep paying your bill on time while you wait.</p>`;
  /* Pages are rebuilt every Monday, so from the build of January 4, 2027 (when board offices reopen) they say the window is open. */
  const open = p.county.slug === 'franklin-oh' || Date.now() >= Date.UTC(2027, 0, 4) ? 'The board is taking complaints now, until March 31, 2027.' : 'The board takes complaints from January 1 to March 31, 2027.';
  const link = p.filing ? ` <a href="${esc(p.filing)}" rel="nofollow">The board's filing page</a>.` : '';
  return `<p class="due"><b>Board of Revision complaints are due March 31, 2027.</b> ${open} Filing is free.${link} Ohio boards decide mostly on sales and appraisals, so a recent sale of your home, or of similar homes nearby, is the strongest evidence.</p>`;
}

/* "How do I file with the <county> Board of Revision": the steps in one place, for people who search for exactly that.
   Ohio selling counties only, and only where the board's own steps are on record in server/packet_app.js. */
function howToFile(p) {
  /* Massachusetts: the same steps the packet gives (server/packet_app.js), which were checked against Form 128 and the state's rules. */
  if (p.kind === 'ma') {
    const due = FAC.maDue(`${p.county.slug}/${p.file}`);
    return `<section id="how-to-file"><h2>How to apply for a property tax abatement in ${esc(p.name)}</h2>
<ol class="steps">
<li><b>See whether you have a case.</b> <a href="${p.check}">Check your address</a>, free. It lines your home up against the 25 nearest similar homes and recent sales.</li>
<li><b>Check your property record card.</b> Get it from the ${esc(p.name)} assessors' office or its website. If the living area, bedrooms, baths or condition are wrong, say so in your application.</li>
<li><b>Get the form.</b> It is State Tax Form 128, "Application for Abatement of Real Property Tax". The ${esc(p.name)} assessors' office has it.</li>
<li><b>Send it in on time.</b> The form goes to the ${esc(p.name)} Board of Assessors by the due date of your first actual tax bill${due ? ', ' + esc(due) : ', usually February 1, 2027'}. It must be in the office by the close of business that day or carry a U.S. Postal Service postmark by then. The assessors cannot extend this deadline. Filing is free.</li>
<li><b>Wait for the decision.</b> The assessors have three months. If you hear nothing in that time, the application counts as denied, and you may appeal to the state Appellate Tax Board.</li>
</ol>
<p class="small">General Massachusetts rules, checked in December 2026. Rules can change, so your bill and the assessors' instructions are the final word.</p></section>`;
  }
  const how = p.kind === 'oh' && filingHow[p.county.slug];
  if (!how) return '';
  const form = p.filing ? `<a href="${esc(p.filing)}" rel="nofollow">The board's filing page</a> has it.` : "The county auditor's website has it.";
  return `<section id="how-to-file"><h2>How to file with the ${esc(p.name)} Board of Revision</h2>
<ol class="steps">
<li><b>See whether you have a case.</b> <a href="${p.check}">Check your address</a>, free. It lines your home up against the 25 nearest similar homes and recent sales.</li>
<li><b>Get the form.</b> The complaint is Ohio's form DTE 1, "Complaint Against the Valuation of Real Property". ${form}</li>
<li><b>Send it in on time.</b> ${esc(how)}</li>
<li><b>Add your evidence.</b> A recent sale of your home, or an appraisal, counts most. Filing is free and you can do it yourself.</li>
</ol>
<p class="small">Taken from the board's own pages, checked in December 2026. Rules can change, so the board's instructions are the final word.</p></section>`;
}

/* "<Place> at a glance": the place's own medians and a table by home size. */
function glance(p) {
  const f = p.prof; if (!f || !f.midValue) return '';
  const v = p.kind === 'oh' ? "county's value" : 'assessment';
  const rows = f.bands.map((b, i) => b.n >= 20 ? `<tr><td style="white-space:nowrap">${BANDS[i][2]}</td><td class="n">${num(b.n)}</td><td class="n">$${num(b.midValue)}</td><td class="n">$${num(b.midPer)}</td></tr>` : '').join('');
  const sold = f.midPrice && p.n >= 60 && f.ratio >= 70 && f.ratio <= 115 ? ` Among the ${num(p.n)} homes with a counted sale since January 2025, the median price was $${num(f.midPrice)}, and the ${v} was typically ${f.ratio}% of the price paid.` : '';
  return `<section><h2>${esc(p.name)} ${p.kind === 'oh' ? 'property values' : 'assessed values'} at a glance</h2>
<p>The median ${p.kind === 'oh' ? 'county value' : 'assessment'} of a ${esc(p.name)} house or condo is $${num(f.midValue)}${f.midPer ? `, or $${num(f.midPer)} per square foot` : ''}.${f.midSize ? ` The median home has ${num(f.midSize)} square feet of living area${f.midYear ? ` and was built in ${f.midYear}` : ''}.` : ''}${sold}</p>
${rows ? `<div style="overflow-x:auto"><style>.g th,.g td{padding:9px 3px;font-size:13px}</style><table class="g"><thead><tr><th>Sq ft</th><th class="n">Homes</th><th class="n">Value</th><th class="n" style="white-space:nowrap">Per sq ft</th></tr></thead><tbody>${rows}</tbody></table></div>
<p class="small">Medians from public records. If your home sits well above the per-square-foot figure for its size, <a href="${p.check}">check your address</a> to see it against its nearest similar homes.</p>` : ''}</section>`;
}

function page(p) {
  const share = pct(p.below, p.n), above = pct(p.over, p.tested), where = p.kind === 'oh' ? `${p.name}, Ohio` : `${p.name}, Massachusetts`;
  const valueWord = p.kind === 'oh' ? "county's value" : 'assessment';
  /* Titles carry the words people search with (Search Console, Dec 2026: "<town> ma assessors database", "<county> property ..."). */
  const title = p.kind === 'oh' ? `${where} property values: ${share}% of recent homes sold for less than the county value`
    : `${p.name}, MA assessed values: ${share}% of recent homes sold for less than the assessment`;
  const desc = `Of ${num(p.n)} homes sold in ${p.name} since January 2025, ${share}% sold for $10,000 or more below the ${valueWord} now on record. ${p.kind === 'oh' ? "Check your address against the county's property records, free." : "Check your address against the assessors' records, free. Independent, not the town's database."}`;
  const rows = p.parts.slice(0, 15).map(x => `<tr><td>${esc(x.name)}</td><td class="n">${num(x.n)}</td><td class="n">${pct(x.below, x.n)}%</td></tr>`).join('');
  const near = nearLinks(p.county.slug, p.slug, p.kind === 'ma' ? p.at : null, 12);
  return head(title, desc, `/local/${p.slug}/`, [['Home', '/'], [p.state, `/local/${slug(p.state)}/`], [p.name, `/local/${p.slug}/`]]) + `
<div class="hero"><div class="wrap">
<div class="eyebrow">${esc(where)} · public records${builtDate ? ', updated ' + esc(builtDate) : ''}</div>
<h1>${share}% of recent ${esc(p.name)} homes sold for $10,000+ less than the ${valueWord}</h1>
<p>That is ${oneIn(share)} homes sold since January 2025. If yours looks high too, you can ask for a review yourself, for free.</p>
${checkForm(p.check)}
<div class="stats">
<div class="stat"><b>${share}%</b><span>of ${num(p.n)} homes whose last recorded sale was since Jan 2025 sold for at least $10,000 less than the ${valueWord} on record</span></div>
<div class="stat"><b>${num(p.over)} of ${num(p.tested)}</b><span>${esc(p.name)} homes we checked were flagged for a closer look</span></div>
</div>
</div></div>
<main class="wrap">
<section><h2>The deadline</h2>${deadline(p)}</section>
${howToFile(p)}
${glance(p)}
${rows ? `<section><h2>By area</h2><p>Areas with at least ${MIN_PLACE_SALES} counted sales, highest share first.</p><table><thead><tr><th>Area</th><th class="n">Sales</th><th class="n">Below</th></tr></thead><tbody>${rows}</tbody></table></section>` : ''}
<section><h2>How we counted</h2>
<p>We looked at all ${num(p.homes)} houses and condos in the ${p.kind === 'oh' ? "auditor's" : "state's"} public parcel records for ${esc(p.name)}. The records keep each home's last recorded sale. A sale counts if it closed on or after January 1, 2025 at a price of at least half the ${valueWord}; we leave out lower prices because many are not open-market sales. These are not verified open-market sales. "Below" means the price was at least $10,000 under the ${valueWord} on record today.</p>
<p>For the second figure we ran the free check on ${num(p.tested)} homes spread across ${esc(p.name)}, and ${num(p.over)} were flagged for a closer look. ${FLAG} It is a sample, not every home.</p>
<p>A sale below the value does not by itself mean that home is valued too high: homes differ in condition, updates and lot. The free check lines your home up against the 25 nearest similar homes and recent sales, so you can decide whether to ask for a review.</p>
<p><a href="${p.check}">Check your address</a>. The check is free with no sign-up. An optional $39 do-it-yourself packet is offered when the numbers support asking for a review.</p>
</section>
${near ? `<section><h2>${p.kind === 'oh' ? `Cities in ${esc(p.name)}` : `Towns near ${esc(p.name)}`}</h2><div class="list">${near}</div><p><a href="/local/${slug(p.state)}/">All of ${esc(p.state)}</a></p></section>` : ''}
</main>` + FOOT_('sales');
}

function hub() {
  const by = st => places.filter(p => p.state === st).map(p => `<a href="/local/${p.slug}/">${esc(p.name)}<span>${pct(p.below, p.n)}%</span></a>`).join('');
  return head('Property assessments by place: recent sales below the value | Fair Assessment Check',
    'For each Ohio county and Massachusetts town covered: the share of homes sold since January 2025 for $10,000 or more below the value on record.', '/local/', [['Home', '/'], ['Places', '/local/']]) + `
<div class="hero"><div class="wrap"><div class="eyebrow">Public records${builtDate ? ', updated ' + esc(builtDate) : ''}</div>
<h1>Where recent homes sold for less than the value on record</h1>
<p>Share of homes sold since January 2025 for at least $10,000 less than the county value or town assessment. Places where a review can still be requested this season.</p>
${checkForm('/')}</div></div>
<main class="wrap">
<section><h2>Ohio counties</h2><p>Board of Revision complaints are due March 31, 2027.</p><div class="list">${by('Ohio')}</div></section>
<section><h2>Massachusetts towns</h2><p>File by the due date on your first actual tax bill, usually February 1, 2027 in these towns. Check the date on your bill.</p><div class="list">${by('Massachusetts')}</div></section>
<section><h2>Every place we cover</h2><p>Pick your state to find your county, city or town.</p><div class="list">${hubStates.map(st => `<a href="/local/${slug(STATE[st])}/">${esc(STATE[st])}</a>`).join('')}</div></section>
</main>` + FOOT_('hub');
}

/* ---------- Every other covered place: one "is your home assessed too high?" page per county and per city or
   town with enough homes, so people searching for their own place find the free check. These pages never mention the
   packet outside the places where it is on sale, and state each state's appeal window only in general terms. ---------- */
const STATE = { OH: 'Ohio', MA: 'Massachusetts', MN: 'Minnesota', CT: 'Connecticut', IL: 'Illinois', TX: 'Texas', FL: 'Florida', NC: 'North Carolina', VA: 'Virginia', WA: 'Washington', CO: 'Colorado', PA: 'Pennsylvania', AZ: 'Arizona', UT: 'Utah', OR: 'Oregon', NV: 'Nevada', WI: 'Wisconsin', MI: 'Michigan', MD: 'Maryland', NE: 'Nebraska', NY: 'New York', DC: 'Washington, DC', TN: 'Tennessee', MO: 'Missouri', OK: 'Oklahoma', SC: 'South Carolina', GA: 'Georgia', IA: 'Iowa', MT: 'Montana', ID: 'Idaho' };
const CITY_MIN = 1500;               // a city (all its ZIP parts together) needs this many homes for its own page
const TOWN_MIN = 300;                // Massachusetts and Connecticut towns: each town is its own assessor
const RULES = {
  OH: 'In Ohio, complaints about the 2026 value go to the county Board of Revision from January 1 to March 31, 2027. Filing is free.',
  MA: "In Massachusetts, abatement applications go to your city or town's Board of Assessors by the due date of the first actual tax bill of the fiscal year: usually February 1 in towns that bill four times a year, earlier in towns that bill twice, and later if the bills were mailed late. Check the date on your bill. Filing is free.",
  CT: "In Connecticut, appeals go to the town's Board of Assessment Appeals. Applications are usually due February 20 (March 20 in some revaluation years).",
  MN: 'In Minnesota, valuation notices arrive in March. You can ask the assessor to take another look, then appeal to the local or county board, which meets from April to June.',
  TX: 'In Texas, the appraisal district mails notices in spring. A protest is due May 15 or 30 days after your notice was mailed, whichever is later. Filing is free.',
  FL: "In Florida, the property appraiser mails proposed values (the TRIM notice) in August. A petition to the Value Adjustment Board is due 25 days after that mailing; you can ask the property appraiser for an informal review first.",
  IL: "In Illinois, appeals are taken for about 30 days after a township's new values are published: in Cook County first by the Assessor, then by the Board of Review; elsewhere by the county Board of Review.",
  NC: "In North Carolina, you can ask the county assessor for an informal review, then appeal to the county Board of Equalization and Review, which usually meets in the first months of the year.",
  VA: "In Virginia, new assessments are mailed early in the year. You can ask the county's assessment office for a review, then appeal to the Board of Equalization by the dates on your notice. Filing is free.",
  WA: "In Washington, value notices go out area by area during the year. You can ask the county Assessor for a review, then appeal to the County Board of Equalization by July 1 or 60 days after the notice's mailing date, whichever is later. Filing is free.",
  CO: "In Colorado, every county reappraises in odd years and mails notices of value around May 1. You can appeal to the county Assessor from May 1 to June 8, then to the County Board of Equalization by September 15. Filing is free.",
  UT: "In Utah, counties mail value notices in July. You can appeal to the County Board of Equalization by September 15 or 45 days after your notice, whichever is later.",
  OR: "In Oregon, tax statements go out in October. You can petition the County Board of Property Tax Appeals by December 31. Taxes follow a capped assessed value, so a lower market value may not lower the bill.",
  NV: "In Nevada, assessment notices go out in December. You can appeal to the County Board of Equalization by January 15.",
  WI: "In Wisconsin, assessment notices go out in spring. You can talk to the assessor during Open Book, then file an objection with the Board of Review, usually in May.",
  MI: "In Michigan, assessment notices go out in February. You can ask the assessor for a review, then petition the March Board of Review, then the Michigan Tax Tribunal.",
  MD: "In Maryland, each home is reassessed every three years. Appeal within 45 days of a reassessment notice; in the other years, a Petition for Review is due by the first working day after January 1. No fee at the appeals board or Tax Court.",
  NE: "In Nebraska, notices of value changes go out by June 1, and protests go to the County Board of Equalization from June 1 to June 30.",
  NY: "In New York City, Notices of Property Value go out about January 15. Owners of one- to three-family homes can apply to the NYC Tax Commission by March 15.",
  'erie-ny': "In Buffalo, complaints about a value go to the Board of Assessment Review on form RP-524 when the roll is open for review; for the 2025 values that was December 1 to 31.",
  'oswego-ny': "In most New York towns, Grievance Day is the fourth Tuesday in May (May 25, 2027): file form RP-524 with the Board of Assessment Review by then. The cities of Oswego and Fulton set their own dates.",
  DC: "In Washington, DC, notices of proposed value go out about March 1. You can ask the Office of Tax and Revenue for a first-level review by April 1, then appeal to the Real Property Tax Appeals Commission.",
  TN: "In Tennessee, notices go out in spring when a value changes. You can ask the Assessor for an informal review, then appeal to the County Board of Equalization in June.",
  MO: "In Missouri, counties set new values in odd years, with notices around June. Appeals go to the County Board of Equalization, usually by mid-July.",
  SC: "In South Carolina, counties reassess every five years. In other years you can send the County Assessor a written objection at any time; filed before January 16 it counts for that tax year.",
  IA: "In Iowa, values are set as of January 1. Protests go to the county Board of Review from April 2 to April 30.",
  ID: "In Idaho, assessment notices are mailed by early June. Talk to the county Assessor first; appeals to the County Board of Equalization are due by the fourth Monday in June.",
  MT: "In Montana, the Department of Revenue reappraises every two years. Ask for an informal review (Form AB-26) within 30 days of your notice; new notices come in 2027.",
  GA: "In Georgia, counties mail assessment notices each spring. Appeals go to the county Board of Assessors within 45 days of the notice.",
  OK: "In Oklahoma, values are set as of January 1. A written informal protest to the County Assessor is due 30 days after a notice of increase, or by the first Monday in April if the value did not change; then the County Board of Equalization.",
  AZ: "In Arizona, the county Assessor mails notices of value in February, and you have 60 days from the notice to appeal to the Assessor; after that, the State Board of Equalization.",
  PA: "In Pennsylvania, each county sets its own schedule. Philadelphia mails new values in summer, with a First Level Review due around September 1 and Board of Revision of Taxes appeals due in early October. Allegheny County takes annual appeals in summer (July 1 to September 1 in 2026), free.",
};
const baseName = n => String(n).replace(/\s*\([^)]*\)\s*$/, '').trim().replace(/\bMc([a-z])/g, (m, a) => 'Mc' + a.toUpperCase());
/* What "flagged for a closer look" means, said once under the counts. */
const FLAG = 'A home is flagged when its value per square foot is higher than at least three quarters of its 25 nearest similar homes, and its value is $10,000 or more above what the typical one\'s value per square foot would give it.';
const general = [], cityRows = {};      // cityRows[countyPageSlug] = rows for that county's table

/* Per state, for the home page's "what's at stake" card: the flagged homes' gaps and estimated yearly tax differences. */
const stateAgg = {};
/* Samples a few homes per file and runs the same comparison the checker shows; returns per-file results. */
async function sampleFile(c, f, agg) {
  const homes = f.homes, want = Math.min(100, Math.max(10, Math.ceil(homes.length / 200))), step = Math.max(1, Math.floor(homes.length / want));
  let tested = 0, over = 0;
  for (let i = 0; i < homes.length; i += step) { const r = await check(c, f, homes[i]); if (!r) continue; tested++; agg.tested++; if (r.verdict === 'over') { over++; agg.gaps.push(r.gap); agg.yearly.push(Math.max(r.gap, 0) * r.rate); } }
  return { tested, over };
}
function summarize(files) {
  const homes = files.flatMap(f => f.homes), s = salesStats(homes);
  const vals = [], per = [], tax = [];
  for (const h of homes) { if (h.emv > 0) vals.push(h.emv); if (h.emv > 0 && h.sqft > 0) per.push(h.emv / h.sqft); if (h.tax > 0) tax.push(h.tax); }
  const tested = files.reduce((a, f) => a + f.t.tested, 0), over = files.reduce((a, f) => a + f.t.over, 0);
  return { homes: homes.length, at: centre(homes), ...s, tested, over, midValue: FAC.median(vals), midPer: FAC.median(per), midTax: FAC.median(tax), prof: profile(homes) };
}

/* Everything the pages need to know about one county, as plain data (this is what gets saved): its sales pages
   (places), its county, city and town pages (general), the rows of its county table, and its share of the state's
   "what's at stake" numbers. */
async function countyFacts(c) {
  const st = c.state, stName = STATE[st] || st, cslug = slug(c.name);
  const out = { files: c.cities.length, places: [], general: [], countyPage: '', rows: [], agg: null };
  const files = c.cities.map(t => ({ name: t.name, file: t.file, base: baseName(t.name), homes: fileCache[`${c.slug}/${t.file}`] = load(c, t.file) }));
  if (st === 'OH' && FAC.SELL_IN.includes(c.slug)) {
    const all = files.flatMap(f => f.homes), s = salesStats(all), a = await standsAbove(c, files, all.length);
    const parts = files.map(f => ({ name: f.name, ...salesStats(f.homes) })).filter(p => p.n >= MIN_PLACE_SALES)
      .sort((x, y) => y.below / y.n - x.below / x.n);
    out.places.push({ kind: 'oh', name: `${c.name} County`, state: 'Ohio', slug: `${cslug}-county-oh`,
      homes: all.length, ...s, ...a, parts, prof: profile(all), check: `/?c=${c.slug}` });
  }
  if (st === 'MA') for (const f of files) {
    if (!FAC.maOpen(`${c.slug}/${f.file}`)) continue;
    const homes = f.homes, s = salesStats(homes), a = await standsAbove(c, [f], homes.length);
    out.places.push({ kind: 'ma', file: f.file, name: f.name, state: 'Massachusetts', slug: `${slug(f.name)}-ma`, at: centre(homes),
      homes: homes.length, ...s, ...a, parts: [], prof: profile(homes), check: `/?st=ma&near=${c.slug}~${slug(f.base)}` });
  }
  if (files.length) out.agg = { tested: 0, gaps: [], yearly: [] };
  for (const f of files) f.t = await sampleFile(c, f, out.agg);
  const sells = st === 'OH' && FAC.SELL_IN.includes(c.slug);
  const check = sells ? `/?c=${c.slug}` : `/?st=${st.toLowerCase()}`;
  /* Virginia's independent cities ("Newport News City") are one city, not a county: no county page. */
  const town = st === 'MA' || st === 'CT' || ((st === 'VA' || st === 'MD' || st === 'MO' || st === 'DC') && / City$/.test(c.name) && !/^(James|Charles) City$/.test(c.name));
  const countyPage = town ? '' : `${cslug}-county-${st.toLowerCase()}`;
  if (!town && files.length) {
    out.general.push({ kind: 'county', st, state: stName, name: `${c.name} County`, slug: countyPage, check: sells ? check : `${check}&near=${c.slug}`, sells, ...summarize(files) });
  }
  /* Cities: join a city's ZIP parts ("San Antonio (78245)") into one page. */
  const groups = new Map();
  for (const f of files) { if (!groups.has(f.base)) groups.set(f.base, []); groups.get(f.base).push(f); }
  const rows = [];
  for (const [name, fs_] of groups) {
    const sum = summarize(fs_);
    if (town && st === 'MA' && fs_.some(f => FAC.maOpen(`${c.slug}/${f.file}`))) continue;   // has its own sales page
    let pslug = '';
    if (sum.homes >= (town ? TOWN_MIN : CITY_MIN)) {
      pslug = `${slug(name)}-${st.toLowerCase()}`;
      out.general.push({ kind: town ? 'town' : 'city', st, state: stName, name, slug: pslug, countyPage, check: `${check}&near=${c.slug}~${slug(name)}`, sells, ...sum });
    }
    rows.push({ name, slug: pslug, ...sum });
  }
  out.countyPage = countyPage; out.rows = rows.sort((a, b) => b.homes - a.homes);
  for (const k of Object.keys(fileCache)) delete fileCache[k];
  return out;
}

/* Read again only the counties whose fingerprint changed. When several need it (a first run, or after a change to
   this file or compare.js), the work is shared between copies of this script, one per processor core (--only=<county>
   reads one county and saves its figures); this run then reads what they saved. */
const cacheFile = c => path.join(CACHE, c.slug + '.json');
const saved = c => { try { const r = JSON.parse(fs.readFileSync(cacheFile(c), 'utf8')); return r.key === fingerprint(c) ? r : null; } catch { return null; } };
const redo = async c => { fs.writeFileSync(cacheFile(c), JSON.stringify({ key: fingerprint(c), ...(await countyFacts(c)) })); console.log(`${c.slug}: ${c.cities.length} files read`); };
fs.mkdirSync(CACHE, { recursive: true });
const ONLY = (process.argv.find(a => a.startsWith('--only=')) || '').slice(7);
if (ONLY) { for (const s of ONLY.split(',')) await redo(index.counties.find(c => c.slug === s)); return; }
const recs = new Map(), miss = [];
for (const c of index.counties) { const r = FULL ? null : saved(c); if (r) recs.set(c.slug, r); else miss.push(c); }
const jobs = Math.min(os.availableParallelism(), 4, miss.length);
if (jobs > 1) {
  /* Largest first, each core taking the next county as it finishes one, so one slow county does not hold up a share of the rest. */
  const size = c => c.cities.reduce((a, t) => a + (t.homes || 0), 0), queue = [...miss].sort((x, y) => size(y) - size(x));
  const one = c => new Promise((ok, fail) => spawn(process.execPath, [__filename, ROOT, '--only=' + c.slug], { stdio: 'inherit' })
    .on('error', fail).on('exit', code => code ? fail(new Error(c.slug + ': worker stopped with code ' + code)) : ok()));
  await Promise.all(Array.from({ length: jobs }, async () => { for (let c; (c = queue.shift());) await one(c); }));
} else for (const c of miss) await redo(c);
const facts = index.counties.map(c => { const rec = recs.get(c.slug) || saved(c); if (!rec) throw new Error('no figures for ' + c.slug); return [c, rec]; });
for (const f of fs.readdirSync(CACHE)) if (!index.counties.some(c => c.slug + '.json' === f)) fs.rmSync(path.join(CACHE, f));
console.log(`${miss.length} of ${index.counties.length} counties read again, ${index.counties.length - miss.length} unchanged`);

for (const [c, rec] of facts) for (const p of rec.places) places.push({ ...p, county: c, filing: filing[c.slug] });
places.sort((a, b) => a.state.localeCompare(b.state) || a.name.localeCompare(b.name));
const sellingSlugs = new Set(places.map(p => p.slug));
for (const [c, rec] of facts) {
  for (const g of rec.general) if (!(g.kind === 'county' && sellingSlugs.has(g.slug))) general.push({ ...g, county: c });
  if (rec.countyPage) cityRows[rec.countyPage] = rec.rows;
  if (rec.agg) { const a = stateAgg[c.state] || (stateAgg[c.state] = { tested: 0, gaps: [], yearly: [] }); a.tested += rec.agg.tested; for (const x of rec.agg.gaps) a.gaps.push(x); for (const x of rec.agg.yearly) a.yearly.push(x); }
}
/* The same city name in two counties of one state: add the county to both slugs. */
{
  const seen = {};
  for (const g of general) (seen[g.slug] = seen[g.slug] || []).push(g);
  for (const [s, gs] of Object.entries(seen)) if (gs.length > 1 || sellingSlugs.has(s)) for (const g of gs) {
    if (g.kind === 'county' || (g.kind === 'town' && g.st === 'VA')) continue;   // a Virginia independent city keeps the plain name
    const ns = `${slug(g.name)}-${slug(g.county.name)}-county-${g.st.toLowerCase()}`;
    for (const r of cityRows[g.countyPage] || []) if (r.slug === s && r.name === g.name) r.slug = ns;
    g.slug = ns;
  }
}
for (const g of general) if (g.kind !== 'county') (byCounty[g.county.slug] = byCounty[g.county.slug] || []).push({ name: g.name, slug: g.slug, homes: g.homes, at: g.at });
for (const p of places) if (p.kind === 'ma') (byCounty[p.county.slug] = byCounty[p.county.slug] || []).push({ name: p.name, slug: p.slug, homes: p.homes, at: p.at });
general.sort((a, b) => a.state.localeCompare(b.state) || (a.kind === 'county' ? 0 : 1) - (b.kind === 'county' ? 0 : 1) || a.name.localeCompare(b.name));

const money0 = n => '$' + num(n);
/* A place's values by home size, for the county, city and town pages: its own figures, so pages do not read alike. */
function bySize(g, valueWord) {
  const f = g.prof; if (!f) return '';
  const rows = f.bands.map((b, i) => b.n >= 20 ? `<tr><td style="white-space:nowrap">${BANDS[i][2]}</td><td class="n">${num(b.n)}</td><td class="n">$${num(b.midValue)}</td><td class="n">$${num(b.midPer)}</td></tr>` : '').join('');
  if (!rows || !f.midSize) return '';
  const zip = /^ZIP /.test(g.name);
  return `<section><h2>${zip ? `Values by home size in ${esc(g.name)}` : `${esc(g.name)} values by home size`}</h2>
<p>The median home here has ${num(f.midSize)} square feet on record${f.midYear ? ` and was built in ${f.midYear}` : ''}. Median ${valueWord} by size:</p>
<div style="overflow-x:auto"><style>.g th,.g td{padding:9px 3px;font-size:13px}</style><table class="g"><thead><tr><th>Sq ft</th><th class="n">Homes</th><th class="n">Value</th><th class="n" style="white-space:nowrap">Per sq ft</th></tr></thead><tbody>${rows}</tbody></table></div>
<p class="small">Medians from public records. If your home sits well above the per-square-foot figure for its size, <a href="${g.check}">check your address</a> to see it against its nearest similar homes.</p></section>`;
}

function gpage(g) {
  const above = pct(g.over, g.tested), zip = /^ZIP /.test(g.name), where = zip ? `${g.name}, ${g.county.name} County, ${g.state}` : `${g.name}, ${g.state}`;
  const valueWord = g.st === 'MA' || g.st === 'CT' ? 'assessment' : 'value on record';
  const hasSales = g.n >= MIN_PLACE_SALES, share = pct(g.below, g.n);
  /* The words people search with differ by state (Search Console, Dec 2026): Florida's office is the property
     appraiser, Texas has appraisal districts, New England towns have assessors. */
  const office = { FL: 'property appraiser values', TX: 'appraisal district values', MA: "assessors' values", CT: "assessors' values" }[g.st] || 'property assessments';
  const title = `${where} ${office}: is yours too high?`;
  /* The search-result description leads with the strongest true figure for this place: the flagged share when the
     sample is big enough to mean something, else recent sales below the value, else the size of the record. */
  const flagOk = g.tested >= 20 && above >= 3;
  const desc = flagOk ? `In a sample of ${num(g.tested)} ${zip ? 'homes in ' + g.name : g.name + ' homes'}, ${num(g.over)} (${above}%) are valued higher per square foot than most similar homes nearby. Compare yours with up to 25 similar homes, free, from public records.`
    : hasSales && share >= 5 ? `Of ${num(g.n)} ${zip ? 'homes in ' + g.name : g.name + ' homes'} sold since January 2025, ${share}% sold for $10,000 or more below the ${valueWord}. Compare your home with up to 25 similar homes nearby, free, from public records.`
    : `Compare your ${zip ? 'home in ' + g.name : g.name + ' home'}'s ${valueWord} with up to 25 similar homes nearby, free, from public records. ${num(g.homes)} houses and condos on record${g.midPer ? `; median value per square foot ${money0(g.midPer)}` : ''}.`;
  const near = g.kind === 'county' ? '' : nearLinks(g.county.slug, g.slug, g.at, 10);
  const crumbs = [['Home', '/'], [g.state, `/local/${slug(g.state)}/`], ...(g.countyPage && g.kind === 'city' ? [[`${g.county.name} County`, `/local/${g.countyPage}/`]] : []), [g.name, `/local/${g.slug}/`]];
  const rows = g.kind === 'county' ? (cityRows[g.slug] || []).filter(r => r.homes >= 200).slice(0, 40) : [];
  const table = rows.length ? `<section><h2>By city</h2><p>Median value per square foot, and the share of sampled homes flagged for a closer look.</p><table><thead><tr><th>City</th><th class="n">Homes</th><th class="n">Value per sq ft</th><th class="n">Flagged</th></tr></thead><tbody>${rows.map(r => `<tr><td>${r.slug ? `<a href="/local/${r.slug}/">${esc(r.name)}</a>` : esc(r.name)}</td><td class="n">${num(r.homes)}</td><td class="n">${r.midPer ? money0(r.midPer) : '–'}</td><td class="n">${r.tested >= 10 ? pct(r.over, r.tested) + '%' : '–'}</td></tr>`).join('')}</tbody></table></section>` : '';
  const up = g.countyPage && g.kind === 'city' ? `<p><a href="/local/${g.countyPage}/">All of ${esc(g.county.name)} County</a></p>` : '';
  const sellLine = g.sells ? ' An optional $39 do-it-yourself packet is offered when recent sales support asking for a review.' : '';
  return head(title, desc, `/local/${g.slug}/`, crumbs) + `
<div class="hero"><div class="wrap">
<div class="eyebrow">${esc(where)} · public records${builtDate ? ', updated ' + esc(builtDate) : ''}</div>
<h1>${zip ? `Is your home in ${esc(g.name)} assessed too high?` : `Is your ${esc(g.name)} home assessed too high?`}</h1>
<p>Type your address and see how your ${valueWord} compares with up to 25 similar homes.</p>
${checkForm(g.check)}
<div class="stats">
${flagOk || !g.midValue ? `<div class="stat"><b>${num(g.over)} of ${num(g.tested)}</b><span>${zip ? 'homes we checked in ' + esc(g.name) : esc(g.name) + ' homes we checked'} were flagged for a closer look</span></div>`
    : `<div class="stat"><b>${money0(g.midValue)}</b><span>median ${valueWord}${zip ? ' in ' + esc(g.name) : ' of a ' + esc(g.name) + ' home'}, from public records</span></div>`}
${hasSales ? `<div class="stat"><b>${share}%</b><span>of ${num(g.n)} homes whose last recorded sale was since Jan 2025 sold for at least $10,000 less than the ${valueWord}</span></div>`
    : `<div class="stat"><b>${g.midPer ? money0(g.midPer) : '–'}</b><span>median ${valueWord} per square foot, across ${num(g.homes)} houses and condos</span></div>`}
</div>
</div></div>
<main class="wrap">
<section><h2>What the records show</h2>
<p>We looked at ${num(g.homes)} houses and condos in the public parcel records for ${esc(g.name)}. Median ${valueWord}: ${money0(g.midValue)}.${g.midPer ? ` Median value per square foot: ${money0(g.midPer)}.` : ''} We ran the free check on a sample of ${num(g.tested)} of them, spread across ${esc(g.name)}, and ${num(g.over)} were flagged for a closer look. ${FLAG}</p>
<p>Homes of the same size and age, a few streets apart, are often valued differently. The free check finds the 25 nearest similar homes and shows where yours stands, so you can decide whether to ask for a review.</p>
${up}</section>
${bySize(g, valueWord)}
${table}
<section><h2>Asking for a review</h2><p class="due">${esc(RULES[g.county && g.county.slug] || (g.st === 'NY' && g.county && !['bronx-ny', 'kings-ny', 'new-york-ny', 'queens-ny', 'richmond-ny'].includes(g.county.slug) ? RULES['oswego-ny'].replace(' The cities of Oswego and Fulton set their own dates.', ' Some cities and villages set their own dates.') : '') || RULES[g.st] || 'Each county sets its own appeal window, usually soon after value notices go out.')} Dates can change, so check with your ${g.st === 'MA' || g.st === 'CT' ? 'town' : 'county'}.</p>
<p><a href="${g.check}">Check your address</a>. The check is free with no sign-up.${sellLine}</p></section>
${near ? `<section><h2>Nearby</h2><div class="list">${near}</div><p><a href="/local/${slug(g.state)}/">All of ${esc(g.state)}</a></p></section>` : ''}
</main>` + FOOT_('place');
}
function stateHub(st) {
  const list = general.filter(g => g.st === st), name = STATE[st];
  const sell = places.filter(p => p.state === name);
  const label = x => x.kind === 'town' && ['VA', 'MD', 'MO', 'DC'].includes(x.st) ? `City of ${x.name}` : x.name;   // a Virginia independent city
  const link = x => `<a href="/local/${x.slug}/">${esc(label(x))}</a>`;
  const counties = list.filter(g => g.kind === 'county');
  const towns = list.filter(g => g.kind !== 'county');
  /* Two places with one name (Columbus in Franklin and in Delaware County) get their county after the name. */
  const seen = {}; for (const g of towns) seen[g.name] = (seen[g.name] || 0) + 1;
  const tlink = x => seen[x.name] > 1 && !(x.kind === 'town' && x.st === 'VA') ? `<a href="/local/${x.slug}/">${esc(x.name)} <small>(${esc(x.county.name)} County)</small></a>` : link(x);
  return head(`${name} property assessments by place | Fair Assessment Check`,
    `Free check for ${name} homeowners: see how your home's value compares with similar homes nearby. Pick your ${st === 'MA' || st === 'CT' ? 'town' : 'county or city'}.`, `/local/${slug(name)}/`, [['Home', '/'], [name, `/local/${slug(name)}/`]]) + `
<div class="hero"><div class="wrap"><div class="eyebrow">${esc(name)} · public records</div>
<h1>Is your ${esc(name)} home assessed too high?</h1><p>Pick your place, or check your address right away.</p>
${checkForm('/?st=' + st.toLowerCase())}</div></div>
<main class="wrap">
${sell.length ? `<section><h2>Recent sales below the value</h2><div class="list">${sell.map(link).join('')}</div></section>` : ''}
${counties.length ? `<section><h2>Counties</h2><div class="list">${counties.map(link).join('')}</div></section>` : ''}
${towns.length ? `<section><h2>${st === 'MA' || st === 'CT' ? 'Towns' : 'Cities and communities'}</h2><div class="list">${towns.map(tlink).join('')}</div></section>` : ''}
</main>` + FOOT_('hub');
}
const hubStates = Object.keys(STATE).filter(st => general.some(g => g.st === st) || places.some(p => p.state === STATE[st]));

fs.rmSync(OUT, { recursive: true, force: true });
for (const p of places) {
  fs.mkdirSync(path.join(OUT, p.slug), { recursive: true });
  fs.writeFileSync(path.join(OUT, p.slug, 'index.html'), page(p));
}
for (const g of general) {
  fs.mkdirSync(path.join(OUT, g.slug), { recursive: true });
  fs.writeFileSync(path.join(OUT, g.slug, 'index.html'), gpage(g));
}
for (const st of hubStates) {
  fs.mkdirSync(path.join(OUT, slug(STATE[st])), { recursive: true });
  fs.writeFileSync(path.join(OUT, slug(STATE[st]), 'index.html'), stateHub(st));
}
fs.writeFileSync(path.join(OUT, 'index.html'), hub());
const lastmod = (() => { const d = new Date(index.built || Date.now()); return (isNaN(d) ? new Date() : d).toISOString().slice(0, 10); })();
const urls = ['/', '/guarantee', '/local/', ...hubStates.map(st => `/local/${slug(STATE[st])}/`), ...places.map(p => `/local/${p.slug}/`), ...general.map(g => `/local/${g.slug}/`)];
fs.writeFileSync(path.join(SITE, 'sitemap.xml'), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.map(u => `<url><loc>${ORIGIN}${u}</loc><lastmod>${lastmod}</lastmod></url>`).join('\n')}\n</urlset>\n`);
fs.writeFileSync(path.join(SITE, 'robots.txt'), `User-agent: *\nAllow: /\nDisallow: /packet\n\nSitemap: ${ORIGIN}/sitemap.xml\n`);
fs.writeFileSync(path.join(OUT, 'states.json'), JSON.stringify(Object.entries(stateAgg).map(([state, a]) => ({ state, tested: a.tested, flagged: a.gaps.length, gap_mid: Math.round(FAC.median(a.gaps) || 0), yearly_mid: Math.round(FAC.median(a.yearly) || 0) })).sort((x, y) => y.flagged - x.flagged)));
fs.writeFileSync(path.join(OUT, 'numbers.json'), JSON.stringify(places.map(p => ({ place: `${p.name}, ${p.state}`, page: `/local/${p.slug}/`, homes: p.homes, sales: p.n, below: p.below, below_pct: pct(p.below, p.n), stands_above_pct: pct(p.over, p.tested), stands_above_count: p.over, stands_above_sampled: p.tested })), null, 1) + '\n');
console.log(`${places.length} sales pages, ${general.length} place pages, ${hubStates.length} state pages written to ${path.relative(ROOT, OUT)}/`);
})().catch(e => { console.error(e); process.exit(1); });
