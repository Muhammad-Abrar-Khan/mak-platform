#!/usr/bin/env node
// webqa: passive, read-only website QA.
//   node webqa.mjs smoke   <url>  [options]
//   node webqa.mjs compare <urlA> <urlB> [options]
// Only GET/HEAD navigation. Never submits forms, never clicks, never logs in. Cookie values are never printed.
// Options: --urls <file: one address per line; checks exactly these>  --max-pages 25  --viewports 375x812,1366x900  --out <dir>  --delay 300  --timeout 30000
//          --no-screenshots  --no-axe  --check-links  --sitemap  --insecure  --paths /,/about  (compare)
//          --threshold 0.1 (pixel sensitivity)  --ignore-selector ".cookie-banner,.ad"  (hide dynamic parts for screenshots)
// Exit code: 0 = no high-severity findings, 1 = high-severity findings, 2 = usage/runtime error.
import { chromium } from 'playwright';
import AxeBuilder from '@axe-core/playwright';
import pixelmatch from 'pixelmatch';
import pngjs from 'pngjs';
import fs from 'node:fs';
import path from 'node:path';
const { PNG } = pngjs;

// ------------------------------------------------------------------ args and helpers
function parseArgs(argv) {
  const pos = [], o = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) { const k = a.slice(2); const nx = argv[i + 1]; o[k] = (nx !== undefined && !nx.startsWith('--')) ? (i++, nx) : true; } else pos.push(a);
  }
  return { pos, o };
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const slug = (s) => (s.replace(/^https?:\/\/[^/]+/, '').replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '') || 'home').slice(0, 60);
const stamp = () => new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
function norm(u) { try { const x = new URL(u); x.hash = ''; return x.toString(); } catch { return null; } }
const sameOrigin = (a, b) => { try { return new URL(a).origin === new URL(b).origin; } catch { return false; } };
const SKIP_EXT = /\.(pdf|zip|rar|7z|png|jpe?g|gif|webp|avif|svg|ico|mp4|webm|mp3|wav|woff2?|ttf|otf|css|js|json|xml|txt|docx?|xlsx?|pptx?)(\?|$)/i;
const SECURITY_HEADERS = ['strict-transport-security', 'content-security-policy', 'x-content-type-options', 'x-frame-options', 'referrer-policy', 'permissions-policy', 'cross-origin-opener-policy', 'cross-origin-resource-policy'];
const vpList = (s) => String(s || '375x812,1366x900').split(',').map((v) => { const [w, h] = v.trim().split('x').map(Number); return { w: w || 1366, h: h || 900 }; });

// ------------------------------------------------------------------ page collection
async function autoScroll(page) {
  await page.evaluate(async () => {
    const step = Math.max(300, Math.floor(innerHeight * 0.8)); let y = 0;
    while (y < document.body.scrollHeight && y < 30000) { scrollTo(0, y); y += step; await new Promise((r) => setTimeout(r, 120)); }
    scrollTo(0, 0);
  }).catch(() => {});
}

const DOM_SCRIPT = () => {
  const q = (s) => document.querySelector(s);
  const meta = (n) => q(`meta[name="${n}"]`)?.content ?? null;
  const prop = (n) => q(`meta[property="${n}"]`)?.content ?? null;
  const imgs = [...document.images].map((i) => ({ src: i.currentSrc || i.src, alt: i.getAttribute('alt'), w: i.getAttribute('width'), h: i.getAttribute('height'), lazy: i.loading === 'lazy', broken: i.complete && i.naturalWidth === 0 && !!(i.currentSrc || i.src), below: i.getBoundingClientRect().top + scrollY > innerHeight * 1.5 }));
  const jsonld = [...document.querySelectorAll('script[type="application/ld+json"]')].map((s) => { try { const d = JSON.parse(s.textContent); return String(d['@type'] || (d['@graph'] ? 'graph' : 'unknown')); } catch { return 'INVALID'; } });
  const jsonldFull = [...document.querySelectorAll('script[type="application/ld+json"]')].map((s) => { try { return JSON.parse(s.textContent); } catch { return { INVALID: s.textContent.slice(0, 300) }; } });
  const inputs = [...document.querySelectorAll('input:not([type=hidden]):not([type=submit]):not([type=button]), select, textarea')];
  const unlabeled = inputs.filter((el) => !(el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)) || el.closest('label') || el.title)).length;
  const firstLink = [...document.querySelectorAll('a[href]')].find((a) => a.offsetParent !== null || true);
  return {
    title: document.title || null, description: meta('description'), robots: meta('robots'), viewport: meta('viewport'),
    canonical: q('link[rel=canonical]')?.href ?? null, lang: document.documentElement.lang || null, dir: document.documentElement.dir || null,
    og: { title: prop('og:title'), image: prop('og:image'), url: prop('og:url') },
    headings: [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].slice(0, 80).map((h) => [h.tagName, h.textContent.trim().replace(/\s+/g, ' ').slice(0, 80)]),
    hreflang: [...document.querySelectorAll('link[rel=alternate][hreflang]')].map((l) => [l.hreflang, l.href]),
    links: [...new Set([...document.querySelectorAll('a[href]')].map((a) => a.href))],
    images: imgs, jsonld, jsonldFull, forms: document.forms.length, unlabeledInputs: unlabeled,
    skipLink: !!(firstLink && (firstLink.getAttribute('href') || '').startsWith('#') && /skip|main|content/i.test(firstLink.textContent + (firstLink.getAttribute('href') || ''))),
    words: (document.body?.innerText || '').split(/\s+/).filter(Boolean).length,
    mixed: location.protocol === 'https:' ? performance.getEntriesByType('resource').filter((r) => r.name.startsWith('http:')).length : 0,
    nav: (() => { const n = performance.getEntriesByType('navigation')[0]; return n ? { dcl: Math.round(n.domContentLoadedEventEnd), load: Math.round(n.loadEventEnd), ttfb: Math.round(n.responseStart) } : null; })(),
  };
};

async function collect(ctx, url, o, vps, outDir, label) {
  const page = await ctx.newPage();
  const res = { url, label, errors: [], failed: [], console: [], shots: [] };
  page.on('pageerror', (e) => res.console.push(`pageerror: ${String(e.message).slice(0, 160)}`));
  page.on('console', (m) => { if (m.type() === 'error') res.console.push(`console: ${m.text().slice(0, 160)}`); });
  page.on('requestfailed', (r) => { const e = r.failure()?.errorText || ''; if (!/ERR_ABORTED/.test(e)) res.failed.push({ url: r.url().slice(0, 140), error: e }); });
  page.on('response', (r) => { if (r.status() >= 400 && r.url() !== url) res.failed.push({ url: r.url().slice(0, 140), status: r.status(), type: r.request().resourceType() }); });
  try {
    await page.setViewportSize({ width: vps[vps.length - 1].w, height: vps[vps.length - 1].h });
    const t0 = Date.now();
    const resp = await page.goto(url, { waitUntil: 'load', timeout: Number(o.timeout) || 30000 });
    await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {});
    res.ms = Date.now() - t0;
    res.status = resp?.status() ?? 0; res.finalUrl = page.url();
    let hops = 0, rq = resp?.request(); while (rq?.redirectedFrom()) { hops++; rq = rq.redirectedFrom(); } res.redirects = hops;
    res.headers = resp ? Object.fromEntries(Object.entries(resp.headers()).filter(([k]) => SECURITY_HEADERS.includes(k) || ['server', 'x-powered-by', 'cache-control', 'content-type'].includes(k))) : {};
    await autoScroll(page);
    Object.assign(res, await page.evaluate(DOM_SCRIPT));
    res.cookies = (await ctx.cookies(res.finalUrl).catch(() => [])).map((c) => ({ name: c.name, secure: c.secure, httpOnly: c.httpOnly, sameSite: c.sameSite }));
    if (!o['no-axe']) {
      try { const ax = await new AxeBuilder({ page }).analyze(); res.axe = ax.violations.filter((v) => ['serious', 'critical'].includes(v.impact)).map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.length, help: v.help })); }
      catch (e) { res.axe = null; res.errors.push(`axe failed: ${String(e.message).slice(0, 100)}`); }
    }
    if (!o['no-screenshots']) {
      if (o['ignore-selector']) await page.addStyleTag({ content: `${o['ignore-selector']}{visibility:hidden!important}` }).catch(() => {});
      await page.addStyleTag({ content: '*{animation:none!important;transition:none!important;caret-color:transparent!important}' }).catch(() => {});
      for (const vp of vps) {
        await page.setViewportSize({ width: vp.w, height: vp.h }); await sleep(250);
        const file = path.join(outDir, 'screens', `${label ? label + '-' : ''}${slug(url)}-${vp.w}.png`);
        fs.mkdirSync(path.dirname(file), { recursive: true });
        await page.screenshot({ path: file, fullPage: true, animations: 'disabled' }).then(() => res.shots.push({ w: vp.w, file })).catch((e) => res.errors.push(`screenshot ${vp.w}: ${String(e.message).slice(0, 80)}`));
      }
    }
  } catch (e) { res.errors.push(`navigation failed: ${String(e.message).split('\n')[0].slice(0, 160)}`); res.status = res.status ?? 0; }
  await page.close().catch(() => {});
  return res;
}

// ------------------------------------------------------------------ findings
function findings(r, isHttps) {
  const f = []; const add = (sev, code, msg) => f.push({ sev, code, msg });
  if (r.errors.some((e) => e.startsWith('navigation failed'))) add('high', 'NAV_FAILED', r.errors.find((e) => e.startsWith('navigation failed')));
  if (r.status >= 400) add('high', 'HTTP_STATUS', `status ${r.status}`);
  if (r.redirects > 3) add('medium', 'REDIRECT_CHAIN', `${r.redirects} redirects`);
  if (!r.title) add('high', 'NO_TITLE', 'missing <title>'); else if (r.title.length > 65 || r.title.length < 10) add('low', 'TITLE_LENGTH', `title length ${r.title.length}`);
  if (r.description == null) add('medium', 'NO_META_DESC', 'missing meta description'); else if (r.description.length > 170) add('low', 'DESC_LENGTH', `description length ${r.description.length}`);
  if (!r.canonical) add('medium', 'NO_CANONICAL', 'missing canonical');
  const h1 = (r.headings || []).filter((h) => h[0] === 'H1').length; if (h1 === 0) add('high', 'NO_H1', 'no <h1>'); else if (h1 > 1) add('medium', 'MULTI_H1', `${h1} <h1>`);
  if (!r.lang) add('high', 'NO_LANG', '<html lang> missing');
  if (!r.viewport) add('high', 'NO_VIEWPORT', 'viewport meta missing'); else if (/user-scalable\s*=\s*(no|0)|maximum-scale\s*=\s*1(\.0)?(\D|$)/i.test(r.viewport)) add('high', 'ZOOM_BLOCKED', 'viewport blocks pinch zoom (WCAG 1.4.4)');
  const imgs = r.images || [];
  const broken = imgs.filter((i) => i.broken).length; if (broken) add('high', 'BROKEN_IMAGES', `${broken} broken image(s)`);
  const noAlt = imgs.filter((i) => i.alt === null).length; if (noAlt) add('medium', 'IMG_NO_ALT', `${noAlt} image(s) without alt attribute`);
  const noDim = imgs.filter((i) => !i.w || !i.h).length; if (noDim) add('low', 'IMG_NO_DIMENSIONS', `${noDim} image(s) without width/height (layout shift)`);
  const eager = imgs.filter((i) => i.below && !i.lazy).length; if (eager) add('low', 'IMG_NOT_LAZY', `${eager} below-the-fold image(s) not lazy-loaded`);
  if (r.console?.length) add('high', 'CONSOLE_ERRORS', `${r.console.length} JS/console error(s): ${r.console[0]}`);
  const f4 = (r.failed || []).filter((x) => x.status >= 400 || x.error); if (f4.length) add('high', 'FAILED_REQUESTS', `${f4.length} failed request(s), e.g. ${f4[0].url}`);
  if (r.mixed) add('high', 'MIXED_CONTENT', `${r.mixed} http resource(s) on https page`);
  if (r.axe) { const c = r.axe.filter((a) => a.impact === 'critical').length, s = r.axe.filter((a) => a.impact === 'serious').length; if (c) add('high', 'A11Y_CRITICAL', `${c} critical accessibility rule(s): ${r.axe.filter((a) => a.impact === 'critical').map((a) => a.id).join(', ')}`); if (s) add('medium', 'A11Y_SERIOUS', `${s} serious accessibility rule(s): ${r.axe.filter((a) => a.impact === 'serious').map((a) => a.id).join(', ')}`); }
  if (r.unlabeledInputs) add('medium', 'FORM_NO_LABEL', `${r.unlabeledInputs} form control(s) without a label`);
  if (!r.skipLink) add('low', 'NO_SKIP_LINK', 'no skip-to-content link detected');
  const h = r.headers || {};
  if (isHttps && !h['strict-transport-security']) add('medium', 'NO_HSTS', 'Strict-Transport-Security missing');
  if (!h['x-content-type-options']) add('medium', 'NO_NOSNIFF', 'X-Content-Type-Options missing');
  if (!h['x-frame-options'] && !/frame-ancestors/i.test(h['content-security-policy'] || '')) add('medium', 'NO_FRAME_PROTECTION', 'no X-Frame-Options or CSP frame-ancestors');
  if (!h['content-security-policy']) add('medium', 'NO_CSP', 'Content-Security-Policy missing');
  else if (/unsafe-eval/.test(h['content-security-policy'])) add('medium', 'CSP_UNSAFE_EVAL', "CSP allows 'unsafe-eval'");
  if (!h['referrer-policy']) add('low', 'NO_REFERRER_POLICY', 'Referrer-Policy missing');
  if (h['x-powered-by'] || /\d/.test(h['server'] || '')) add('low', 'INFO_DISCLOSURE', `server banner: ${h['x-powered-by'] || h['server']}`);
  const badCookies = (r.cookies || []).filter((c) => (isHttps && !c.secure) || !c.httpOnly); if (badCookies.length) add('medium', 'COOKIE_FLAGS', `${badCookies.length} cookie(s) missing Secure/HttpOnly: ${badCookies.map((c) => c.name).slice(0, 4).join(', ')}`);
  if (r.ms > 4000) add('medium', 'SLOW_LOAD', `${r.ms} ms to load`);
  if (!(r.og?.title && r.og?.image)) add('low', 'NO_OG', 'Open Graph title/image missing');
  if (!r.jsonld?.length) add('low', 'NO_JSONLD', 'no structured data');
  if (r.jsonld?.includes('INVALID')) add('medium', 'JSONLD_INVALID', 'invalid JSON-LD block');
  if (/noindex/i.test(r.robots || '')) add('low', 'NOINDEX', 'page is noindex (confirm intended)');
  return f;
}

// ------------------------------------------------------------------ crawl
async function sitemapUrls(ctx, origin) {
  const out = [];
  const get = async (u, depth) => {
    try { const r = await ctx.request.get(u, { timeout: 15000 }); if (!r.ok()) return; const t = await r.text();
      for (const m of t.matchAll(/<loc>\s*([^<\s]+)\s*<\/loc>/g)) { const loc = m[1].trim(); if (/sitemap/i.test(loc) && /\.xml/i.test(loc) && depth < 2 && /<sitemapindex/i.test(t)) await get(loc, depth + 1); else out.push(loc); } } catch { /* no sitemap */ }
  };
  await get(`${origin}/sitemap.xml`, 0);
  return out;
}
async function crawl(ctx, start, o, vps, outDir, label) {
  const list = o.urls ? [...new Set(fs.readFileSync(o.urls, 'utf8').split(/\r?\n/).map((x) => x.trim()).filter(Boolean).map((x) => norm(new URL(x, start).href)))] : null;
  if (list) { const other = list.filter((u) => !sameOrigin(u, start)); if (other.length) throw new Error(`--urls holds addresses of another site: ${other.slice(0, 3).join(', ')}`); }
  const max = list ? list.length : Number(o['max-pages']) || 25, delay = Number(o.delay ?? 300); const seen = new Set(), queue = [], results = [];
  const startN = norm(start); for (const u of list || [startN]) { queue.push(u); seen.add(u); }
  if (o.sitemap && !list) for (const u of await sitemapUrls(ctx, new URL(start).origin)) { const n = norm(u); if (n && sameOrigin(n, start) && !seen.has(n) && !SKIP_EXT.test(n)) { seen.add(n); queue.push(n); } }
  while (queue.length && results.length < max) {
    const u = queue.shift(); process.stderr.write(`  [${results.length + 1}/${max}] ${u}\n`);
    const r = await collect(ctx, u, o, vps, outDir, label); results.push(r);
    if (!list) for (const l of r.links || []) { const n = norm(l); if (n && sameOrigin(n, start) && !seen.has(n) && !SKIP_EXT.test(n) && !/^(mailto|tel|javascript):/i.test(l)) { seen.add(n); queue.push(n); } }
    await sleep(delay);
  }
  return { results, unvisited: queue.length };
}
async function checkLinks(ctx, results, start) {
  const all = [...new Set(results.flatMap((r) => (r.links || []).map(norm).filter((l) => l && sameOrigin(l, start))))].slice(0, 300);
  const bad = [];
  for (const l of all) { try { let r = await ctx.request.fetch(l, { method: 'HEAD', timeout: 15000, maxRedirects: 5 }); if (r.status() === 405 || r.status() === 501) r = await ctx.request.get(l, { timeout: 15000, maxRedirects: 5 }); if (r.status() >= 400) bad.push({ url: l, status: r.status() }); } catch (e) { bad.push({ url: l, status: `error: ${String(e.message).slice(0, 60)}` }); } await sleep(80); }
  return { checked: all.length, bad };
}

// ------------------------------------------------------------------ reports
const SEV = { high: 0, medium: 1, low: 2 };
function smokeReport(start, crawlRes, linkRes, outDir, o) {
  const isHttps = start.startsWith('https:'); const all = []; const rows = [];
  for (const r of crawlRes.results) { const fs_ = findings(r, isHttps); r.findings = fs_; fs_.forEach((x) => all.push({ ...x, url: r.url })); }
  const by = {}; for (const x of all) (by[x.code] ||= { sev: x.sev, msg: x.msg, urls: [] }).urls.push(x.url);
  const sevCount = (s) => all.filter((x) => x.sev === s).length;
  const L = [`# Web QA smoke report`, '', `- Target: ${start}`, `- Pages checked: ${crawlRes.results.length} (not visited because of --max-pages: ${crawlRes.unvisited})`, `- Mode: passive read-only (GET/HEAD only; no forms submitted, no clicks, no login)`,
    `- Findings: **${sevCount('high')} high**, ${sevCount('medium')} medium, ${sevCount('low')} low`, `- Verdict: ${sevCount('high') ? '**NOT CLEAN: high-severity findings present**' : 'no high-severity findings (this is a smoke check, not a penetration test or full audit)'}`, ''];
  L.push('## Findings by type', '', '| Sev | Code | Pages | Example | Detail |', '|---|---|---|---|---|');
  for (const [code, v] of Object.entries(by).sort((a, b) => SEV[a[1].sev] - SEV[b[1].sev] || b[1].urls.length - a[1].urls.length)) L.push(`| ${v.sev} | ${code} | ${v.urls.length} | ${v.urls[0]} | ${v.msg} |`);
  L.push('', '## Pages', '', '| URL | Status | ms | Title | H1 | Imgs (broken/no-alt) | Console err | Failed req | A11y crit/serious | High |', '|---|---|---|---|---|---|---|---|---|---|');
  for (const r of crawlRes.results) { const h1 = (r.headings || []).filter((h) => h[0] === 'H1').length; const im = r.images || []; const ax = r.axe ? `${r.axe.filter((a) => a.impact === 'critical').length}/${r.axe.filter((a) => a.impact === 'serious').length}` : 'n/a';
    L.push(`| ${r.url} | ${r.status} | ${r.ms ?? ''} | ${(r.title || '').slice(0, 40).replace(/\|/g, '/')} | ${h1} | ${im.filter((i) => i.broken).length}/${im.filter((i) => i.alt === null).length} | ${r.console?.length ?? 0} | ${(r.failed || []).length} | ${ax} | ${r.findings.filter((x) => x.sev === 'high').length} |`); }
  if (linkRes) { L.push('', '## Internal link check', '', `Checked ${linkRes.checked} unique internal links; broken: ${linkRes.bad.length}`); linkRes.bad.slice(0, 40).forEach((b) => L.push(`- ${b.status}  ${b.url}`)); }
  const h = crawlRes.results[0]?.headers || {}; L.push('', '## Security headers (first page)', '', '| Header | Value |', '|---|---|');
  for (const k of SECURITY_HEADERS) L.push(`| ${k} | ${h[k] ? String(h[k]).slice(0, 90).replace(/\|/g, '/') : '**missing**'} |`);
  L.push('', `Raw data: ${path.join(outDir, 'report.json')}${o['no-screenshots'] ? '' : `; screenshots: ${path.join(outDir, 'screens')}`}`);
  fs.writeFileSync(path.join(outDir, 'report.md'), L.join('\n') + '\n');
  fs.writeFileSync(path.join(outDir, 'report.json'), JSON.stringify({ start, crawlRes, linkRes }, null, 1));
  return sevCount('high');
}

const subst = (s, ...origins) => { let t = s == null ? s : String(s); if (t) for (const og of origins) t = t.split(og).join('{origin}'); return t; };
function pngDiff(fa, fb, thr, diffFile) {
  const A = PNG.sync.read(fs.readFileSync(fa)), B = PNG.sync.read(fs.readFileSync(fb));
  const w = Math.min(A.width, B.width), h = Math.min(A.height, B.height);
  const crop = (P) => { const out = new PNG({ width: w, height: h }); PNG.bitblt(P, out, 0, 0, w, h, 0, 0); return out; };
  const a = crop(A), b = crop(B), d = new PNG({ width: w, height: h });
  const n = pixelmatch(a.data, b.data, d.data, w, h, { threshold: thr });
  fs.mkdirSync(path.dirname(diffFile), { recursive: true }); fs.writeFileSync(diffFile, PNG.sync.write(d));
  return { pct: +(100 * n / (w * h)).toFixed(2), heightA: A.height, heightB: B.height, diffFile };
}
function compareReport(A, B, pathsList, ra, rb, outDir, o) {
  const oa = new URL(A).origin, ob = new URL(B).origin; const rows = []; let high = 0;
  const L = [`# Web QA compare report`, '', `- A: ${A}`, `- B: ${B}`, `- Pages compared: ${pathsList.length}`, `- Mode: passive read-only (GET only)`, ''];
  const detail = [];
  pathsList.forEach((p, i) => {
    const a = ra[i], b = rb[i]; const diffs = []; const add = (sev, field, va, vb) => { diffs.push({ sev, field, va, vb }); if (sev === 'high') high++; };
    if (a.status !== b.status) add('high', 'status', a.status, b.status);
    if (a.errors.length || b.errors.length) { if (a.errors.length !== b.errors.length) add('high', 'navigation', a.errors[0] || 'ok', b.errors[0] || 'ok'); }
    const eq = (f, sev, get = (x) => x[f]) => { const va = subst(get(a), oa, ob), vb = subst(get(b), oa, ob); if (JSON.stringify(va) !== JSON.stringify(vb)) add(sev, f, va, vb); };
    eq('title', 'high'); eq('description', 'medium'); eq('canonical', 'high'); eq('robots', 'medium'); eq('lang', 'medium'); eq('dir', 'medium');
    eq('h1', 'high', (x) => (x.headings || []).filter((h) => h[0] === 'H1').map((h) => h[1]));
    eq('headingOutline', 'low', (x) => (x.headings || []).map((h) => h[0]).join(''));
    eq('hreflang', 'medium', (x) => (x.hreflang || []).map(([l, u]) => `${l}=${u}`));
    eq('og', 'low', (x) => ({ t: x.og?.title, i: subst(x.og?.image, oa, ob), u: subst(x.og?.url, oa, ob) }));
    eq('jsonld', 'low', (x) => (x.jsonld || []).join(','));
    const cnt = (f, sev, get) => { const va = get(a), vb = get(b); if (va !== vb) add(sev, f, va, vb); };
    cnt('images', 'low', (x) => (x.images || []).length); cnt('brokenImages', 'high', (x) => (x.images || []).filter((i) => i.broken).length);
    cnt('links', 'low', (x) => (x.links || []).length); cnt('consoleErrors', 'high', (x) => (x.console || []).length); cnt('failedRequests', 'medium', (x) => (x.failed || []).length);
    if (a.words && b.words && Math.abs(a.words - b.words) / Math.max(a.words, b.words) > 0.15) add('medium', 'wordCount', a.words, b.words);
    for (const k of SECURITY_HEADERS) { const va = a.headers?.[k] ? 'set' : 'missing', vb = b.headers?.[k] ? 'set' : 'missing'; if (va !== vb) add('medium', `header:${k}`, va, vb); }
    if (!o['no-screenshots']) for (const sa of a.shots || []) { const sb = (b.shots || []).find((s) => s.w === sa.w); if (!sb) continue; try { const d = pngDiff(sa.file, sb.file, Number(o.threshold) || 0.1, path.join(outDir, 'diffs', `${slug(p)}-${sa.w}.png`)); const sev = d.pct > 5 ? 'high' : d.pct > 1 ? 'medium' : null; if (sev) add(sev, `visual@${sa.w}px`, `${d.pct}% pixels differ`, `heights ${d.heightA} vs ${d.heightB}`); else if (d.pct > 0) diffs.push({ sev: 'info', field: `visual@${sa.w}px`, va: `${d.pct}% differ`, vb: '' }); } catch (e) { diffs.push({ sev: 'info', field: `visual@${sa.w}px`, va: 'not compared', vb: String(e.message).slice(0, 60) }); } }
    const real = diffs.filter((d) => d.sev !== 'info');
    rows.push(`| ${p} | ${a.status} / ${b.status} | ${real.filter((d) => d.sev === 'high').length} | ${real.filter((d) => d.sev === 'medium').length} | ${real.filter((d) => d.sev === 'low').length} |`);
    if (diffs.length) { detail.push(`### ${p}`, '', '| Sev | Field | A | B |', '|---|---|---|---|'); for (const d of diffs.sort((x, y) => (SEV[x.sev] ?? 3) - (SEV[y.sev] ?? 3))) detail.push(`| ${d.sev} | ${d.field} | ${String(JSON.stringify(d.va) ?? '').slice(0, 90).replace(/\|/g, '/')} | ${String(JSON.stringify(d.vb) ?? '').slice(0, 90).replace(/\|/g, '/')} |`); detail.push(''); }
  });
  L.push(`- Result: ${high ? `**${high} high-severity difference(s)**` : 'no high-severity differences'}`, '', '## Summary', '', '| Path | Status A/B | High | Medium | Low |', '|---|---|---|---|---|', ...rows, '', '## Differences', '', ...(detail.length ? detail : ['None.']), '', `Raw data: ${path.join(outDir, 'compare.json')}; screenshots in screens/, pixel-diff images in diffs/. Hosts are normalised to {origin} before comparing.`);
  fs.writeFileSync(path.join(outDir, 'report.md'), L.join('\n') + '\n');
  fs.writeFileSync(path.join(outDir, 'compare.json'), JSON.stringify({ A, B, pathsList, ra, rb }, null, 1));
  return high;
}

// ------------------------------------------------------------------ main
async function main() {
  const { pos, o } = parseArgs(process.argv.slice(2)); const cmd = pos[0];
  if (!['smoke', 'compare'].includes(cmd) || !pos[1] || (cmd === 'compare' && !pos[2])) { console.error('usage: webqa.mjs smoke <url> | compare <urlA> <urlB>   (see header for options)'); process.exit(2); }
  const vps = vpList(o.viewports); const outDir = path.resolve(o.out || path.join(process.cwd(), '.work', 'webqa', `${cmd}-${stamp()}`)); fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext({ ignoreHTTPSErrors: !!o.insecure, userAgent: 'webqa-passive-check/1.0', viewport: { width: vps[0].w, height: vps[0].h } });
  let high = 0;
  try {
    if (cmd === 'smoke') {
      console.error(`webqa smoke ${pos[1]} (passive, read-only)`);
      const c = await crawl(ctx, pos[1], o, vps, outDir, ''); const lr = o['check-links'] ? await checkLinks(ctx, c.results, pos[1]) : null;
      high = smokeReport(pos[1], c, lr, outDir, o);
    } else {
      const [A, B] = [pos[1], pos[2]]; console.error(`webqa compare ${A} vs ${B} (passive, read-only)`);
      let pathsList;
      if (o.paths) pathsList = String(o.paths).split(',').map((s) => s.trim()).filter(Boolean).map((s) => (s.startsWith('/') ? s : '/' + s));
      else { const c = await crawl(ctx, A, { ...o, 'no-screenshots': true, 'no-axe': true }, vps, outDir, 'tmp'); pathsList = c.results.filter((r) => r.status && r.status < 400).map((r) => { const u = new URL(r.finalUrl || r.url); return u.pathname + u.search; }); pathsList = [...new Set(pathsList)]; }
      pathsList = pathsList.slice(0, Number(o['max-pages']) || 25);
      const ra = [], rb = []; const oa = new URL(A).origin, ob = new URL(B).origin;
      for (const p of pathsList) { console.error(`  ${p}`); ra.push(await collect(ctx, oa + p, { ...o, 'no-axe': true }, vps, outDir, 'A')); await sleep(Number(o.delay ?? 300)); rb.push(await collect(ctx, ob + p, { ...o, 'no-axe': true }, vps, outDir, 'B')); await sleep(Number(o.delay ?? 300)); }
      high = compareReport(A, B, pathsList, ra, rb, outDir, o);
    }
  } finally { await browser.close(); }
  console.log(`report: ${path.join(outDir, 'report.md')}`); console.log(high ? `RESULT: ${high} high-severity finding(s)` : 'RESULT: no high-severity findings');
  process.exit(high ? 1 : 0);
}
main().catch((e) => { console.error('webqa error:', e.message); process.exit(2); });
