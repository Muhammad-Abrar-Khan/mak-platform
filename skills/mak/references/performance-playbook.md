---
name: performance-playbook
description: >-
  Frontend, backend, RUM, slow-phone testing, and free-first image-hosting playbook for /mak. Use when a site is slow on mobile, diagnosing Core Web Vitals (LCP/INP/CLS), N+1 queries, caching, CDN/compression, or hitting Vercel Hobby image-optimization limits.
---

Load when: a site or endpoint is slow (especially on budget mobile), diagnosing LCP/INP/CLS or high DB latency, trimming JS/deps, or deciding how to host/optimize images on a free-first budget.

Delegate to (do not duplicate): `backend-performance` (N+1/DB/profiling), `wp-performance` (WordPress), `nextjs-typescript-engineering` (RSC/ISR/App Router), `performance-reviewer` (independent review).

# Performance Playbook

**Measure first:** `Measure -> locate bottleneck -> estimate benefit/risk -> smallest change -> re-measure.` The lists below are diagnostic checklists, **not** blind to-do lists.

## 1. Frontend Checklist
- **Images & media:** serve pre-sized WebP/AVIF, explicit `width`/`height` or `aspect-ratio` (`CLS = 0`), `loading="lazy"` below the fold, eager + `fetchpriority="high"` on the single LCP hero only.
- **Loading UX:** skeletons matching final dimensions (avoid layout jump), optimistic UI only for safe reversible actions with rollback.
- **Only the slow part waits:** headings, texts, filters and everything that is ready show at once; a skeleton stands only where something is still loading, in its final size. No full-screen loader and no logo animation before the page. A picture that has not arrived has a quiet skeleton behind it, never an empty box.
- **Long lists load on scroll, without a "load more" button:** next items about 800 px before the end, skeleton cards while they come, footer reachable, the back button returns to the same place, a new filter starts at the top, and all items are in the HTML (or on linked pages) for search engines and visitors without JavaScript.
- **JavaScript & rendering:** code/route splitting, dynamic import heavy libs (charts, Three.js, editors), list virtualization for long tables/catalogs, remove unused deps & dead code, memoize only measured hot renders.
- **Where the page is rendered:** static or ISR for pages that are the same for everyone (home, products, articles), server rendering for per-user or always-fresh pages, client rendering only for the interactive part. Use the edge runtime only when the data is also near the user; edge code far from its database is slower.
- **Fonts & third-party:** self-host subsetted WOFF2 (`font-display: swap`), `<= 2` font families, defer/lazy-load analytics, chat widgets, pixels, and embeds (`next/script` `lazyOnload` or consent-gated).
- **Networking & requests:** debounce search/filter inputs, deduplicate concurrent API calls, parallelize independent fetches (`Promise.all`), HTTP cache headers (`immutable` on hashed assets), CDN edge caching, Brotli/gzip compression.

## 2. Backend & Data Checklist
- **Database:** eliminate N+1 queries, add missing composite/covering indexes (verify via execution plan), select only needed columns (never `SELECT *` on wide rows), paginate/cursor large lists, bound query timeouts.
- **Concurrency & caching:** connection pooling, short-TTL in-memory or **Redis** cache (only when DB load justifies operating Redis), background queues for slow emails/webhooks/exports.
- **Resilience & AI:** explicit timeouts + bounded retries with backoff/jitter, stream AI tokens instead of buffering full responses, avoid sync-over-async in `.NET` (`backend-performance`).
- **Topology & telemetry:** co-locate app & DB in the same region, add load balancing only when horizontally scaling, instrument **OpenTelemetry** traces/metrics on critical endpoints.

## 3. RUM & Slow-Phone Testing
- **Lab vs field:** separate PageSpeed/Lighthouse *lab* runs from Real-User Monitoring (CrUX / GSC CWV report / lightweight `web-vitals` beacon sending LCP/INP/CLS without PII).
- **Budget-phone test profile** (matches owner laptop/audience reality): DevTools / Playwright mobile viewport `390x844`, **4x CPU slowdown**, **Slow 3G or Fast 3G** network, cold cache, `0` console/network errors. Re-test warm cache separately.
- Targets: mobile Lighthouse **>= 90**, `LCP <= 2.5s`, `INP <= 200ms`, `CLS <= 0.1`.

## 4. Free-First Image-Hosting Decision Tree
*(Limits checked via web summary on **2026-12-21** — re-verify official pricing pages before production launch; commercial ToS matters!)*

1. **Static/small catalog (`<= 20,000` files) with predictable sizes?**
   - **Prebuild WebP/AVIF locally** (e.g., 400 / 800 / 1200px) and serve from repo/CDN with `unoptimized: true` in Next.js -> **$0, zero runtime transform quota burn**.
2. **Hosting on Vercel Hobby?**
   - Limits: **5,000 image transforms/mo**, **300,000 cache reads/mo** (8 KB units), **100,000 cache writes/mo** (8 KB units); overage returns `HTTP 402` (broken uncached images, no surprise bill).
   - **Critical ToS check:** Vercel Hobby restricts usage to **personal / non-commercial projects only** — commercial stores (any shop) need Vercel Pro OR Cloudflare Pages / alternate host.
   - **Before moving to Cloudinary, check whether the optimizer is still in use:** search the live HTML for `/_next/image`. The dashboard counts the last 30 days, so the number stays high for weeks after the fix.
   - **Versioned picture addresses** (`?v=<hash>` or a hash in the name) with `max-age=31536000, immutable`; without a version one day at most.
3. **Need dynamic crops/transforms beyond prebuilt files (free tier)?**
   - **Cloudinary Free:** **25 credits/mo** unified pool (1 credit = 1,000 transforms OR 1 GB storage OR 1 GB image bandwidth; soft limit/throttle). Set `f_auto,q_auto` and lock allowed widths so bots cannot burn credits via random query params.
   - **Cloudflare Pages Free + Cloudflare Images remote transforms:** Pages gives **$0 unlimited bandwidth, 500 builds/mo, 20,000 files/deploy** (no native Next image optimizer). Cloudflare Images Free gives **5,000 unique remote transforms/mo** (storage not included on free tier; paid overage ~$0.50 / 1k unique transforms).
4. **Already using Sanity CDN?**
   - Sanity serves images via its CDN with URL params (`w`, `q`, `auto=format`) — check your Sanity project's exact current free-tier bandwidth/API quota on `sanity.io/pricing` (`CAN'T VERIFY` exact live limit here) and avoid double-optimizing Sanity URLs through Vercel's `/_next/image`.

## Gotchas
- Double-optimizing external CDN images (e.g., Sanity/Cloudinary URLs routed through Vercel `/_next/image`) silently burns both quotas and slows LCP.
- Unbounded `sizes` or `deviceSizes` arrays multiply unique transforms per photo (`1 photo x 8 widths x 2 formats = 16 transforms`). Keep `deviceSizes` lean.
- Running Lighthouse once on warm desktop wifi hides Slow-3G mobile regressions; always record device/throttle profile + before/after numbers.
