/* Opens a copy of the site the way a visitor would and says whether it works, at iPhone and desktop size.
     node .github/scripts/check_preview.js <site address> [--places=franklin-oh,middlesex-ma,dakota] [--out=folder]
   For each place it takes a real home from the biggest city file, types its address, picks it and waits for a result.
   Needs Playwright, with its Chromium or Chrome. Cloud sessions can't open the pages.dev previews; a computer can.
   Calls to /api/ are answered here and visitor-count and ad scripts are blocked, so a check adds nothing to the numbers. Nothing is bought or sent.
   Ends with code 1 if anything failed. */
'use strict';
const fs = require('fs'), path = require('path'), { chromium, devices } = require('playwright');
const opt = (k, d) => (process.argv.find(a => a.startsWith(`--${k}=`)) || `--${k}=${d}`).slice(k.length + 3);
const site = (process.argv.slice(2).find(a => !a.startsWith('--')) || '').replace(/\/$/, '');
if (!/^https?:\/\//.test(site)) { console.error('Give the site address, like https://example.pages.dev'); process.exit(2); }
const places = opt('places', 'franklin-oh,middlesex-ma,dakota').split(',').filter(Boolean), out = path.resolve(opt('out', 'preview-check'));
const SIZES = { phone: devices['iPhone 14'], desktop: { viewport: { width: 1280, height: 900 } } };
const nice = s => s.toLowerCase().replace(/\b[a-z]/g, c => c.toUpperCase());

(async () => {
  fs.mkdirSync(out, { recursive: true });
  /* Playwright's own Chromium, or the computer's Chrome (with an empty profile) where that isn't installed. */
  const browser = await chromium.launch().catch(() => chromium.launch({ channel: 'chrome' }));
  let failed = 0;
  const say = (ok, what) => { if (!ok) failed++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`); };
  for (const [size, device] of Object.entries(SIZES)) {
    const context = await browser.newContext(device);
    await context.route(u => u.pathname.startsWith('/api/'), r => r.fulfill({ status: 204 }));
    await context.route(/googletagmanager|google-analytics|doubleclick|cloudflareinsights|connect\.facebook|facebook\.com\/tr/, r => r.abort());
    const get = async p => { const r = await context.request.get(`${site}/${p}`); if (!r.ok()) throw new Error(`${p}: ${r.status()}`); return r.json(); };
    let index;
    try { index = await get('data/index.json'); } catch (e) { say(false, `${size}: home list did not load (${e.message.split('\n')[0]})`); await context.close(); continue; }
    for (const place of places) {
      const page = await context.newPage(), errors = [];
      page.on('pageerror', e => errors.push('script error: ' + e.message));
      page.on('response', r => { if (r.status() >= 400 && r.url().startsWith(site)) errors.push(`${r.status()} ${r.url().slice(site.length)}`); });
      const name = `${size} ${place}`;
      try {
        const county = index.counties.find(c => c.slug === place);
        if (!county) throw new Error('not in the list of counties');
        const town = county.cities.reduce((a, b) => b.homes > a.homes ? b : a), homes = await get(`data/${place}/${town.file}`);
        const addr = homes[homes.length >> 1][1], t = Date.now();
        await page.goto(`${site}/?near=${place}`, { waitUntil: 'load' });
        const loaded = Date.now() - t;
        await page.fill('#addr', addr);
        const row = page.locator('#sug li[data-i]').filter({ hasText: nice(town.name.replace(/\s*\(.*/, '')) }).first();
        await row.waitFor({ timeout: 20000 });
        await row.click();
        await page.waitForFunction(() => { const r = document.getElementById('result'); return (r.offsetHeight > 0 && !r.classList.contains('stale') && document.getElementById('verdict').textContent.trim()) || document.getElementById('err').textContent.trim(); }, null, { timeout: 20000 });
        const err = (await page.textContent('#err')).trim();
        if (err) throw new Error('page said: ' + err);
        const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
        if (wide > 1) errors.push(`page is ${wide}px wider than the screen`);
        const verdict = (await page.textContent('#verdict')).trim().replace(/\s+/g, ' ');
        say(!errors.length, `${name}: opened in ${(loaded / 1000).toFixed(1)} s, "${verdict.slice(0, 70)}"${errors.length ? ' | ' + errors.join('; ') : ''}`);
      } catch (e) { say(false, `${name}: ${[e.message.split('\n')[0], ...errors].join('; ')}`); }
      await page.waitForTimeout(2500);   // let the chart finish drawing
      await page.screenshot({ path: path.join(out, `${size}-${place}.png`) }).catch(() => {});
      await page.close();
    }
    await context.close();
  }
  await browser.close();
  console.log(failed ? `${failed} checks failed` : 'All checks passed', `(pictures in ${out})`);
  process.exit(failed ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
