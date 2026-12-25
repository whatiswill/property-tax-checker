/* Cloudflare Pages Function: POST /api/step
   Counts where visitors stop before a check: "land" (page opened), "type" (started typing an address), "nomatch"
   (no home matched what they typed), and after an offer: "buy" (tapped the buy button, on the way to Stripe) and
   "sample" (opened the sample packet); "local" (a /local/ search page opened). Checks themselves are kept by /api/lookup. Stored in the private R2 bucket
   (ARCHIVE binding) under activity/steps/<date>/. What is kept: the step, the landing state (?st / ?c), the ad
   campaign codes, the site the visitor came from (its name only) and the visitor's rough area as Cloudflare sees it. Never the IP
   address, never what was typed. Without the binding it does nothing. */
const STEPS = new Set(['land', 'type', 'nomatch', 'buy', 'sample', 'save', 'local']);   // local: a /local/ search page opened

export async function onRequestPost({ request, env }) {
  const done = new Response(null, { status: 204, headers: { 'cache-control': 'no-store' } });
  if (!env.ARCHIVE) return done;
  let b; try { b = await request.json() } catch { return done }
  if (!b || !STEPS.has(b.s)) return done;
  const cf = request.cf || {}, now = new Date(), utm = {};
  for (const [k, v] of Object.entries(b.utm || {})) if (/^utm_[a-z]{1,10}$/.test(k)) utm[k] = String(v).slice(0, 150);
  const rec = { t: now.toISOString(), s: b.s, st: /^[A-Z]{2}$/.test(b.st || '') ? b.st : null,
    country: cf.country || null, region: cf.region || null, city: cf.city || null, mobile: /Mobi/.test(request.headers.get('user-agent') || ''),
    bot: /bot|crawl|spider|headless|lighthouse|preview|monitor|curl|python|http/i.test(request.headers.get('user-agent') || ''),   // a guess from the browser's name, to keep robots out of the counts
    ref: /^[a-z0-9.-]{1,100}$/i.test(b.ref || '') ? b.ref.toLowerCase() : null, utm,
    page: /^[a-z]{1,12}$/.test(b.page || '') ? b.page : null };   // for 'local': sales, place or hub
  const key = `activity/steps/${now.toISOString().slice(0, 10)}/${now.getTime()}-${b.s}-${crypto.randomUUID().slice(0, 8)}.json`;
  try { await env.ARCHIVE.put(key, JSON.stringify(rec), { httpMetadata: { contentType: 'application/json' } }) } catch { }
  return done;
}
