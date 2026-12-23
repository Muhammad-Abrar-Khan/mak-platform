---
name: web-qa
description: >-
  Browser-based QA of a website at a URL or localhost: smoke crawl (status codes, titles, meta, canonical, h1, broken images and links, console and network errors, accessibility with axe, security headers, cookies, timing, screenshots at several viewports) and side-by-side comparison of two URLs (UAT vs production, old vs new site, local vs live) with pixel diffs. Use when the user gives a link or localhost address and asks to smoke test, check everything, compare two sites, verify a migration or deployment, or find broken pages and issues.
---

# Web QA (smoke and compare)

Tool: `node "{{MAK_ROOT}}/tools/webqa/webqa.mjs"` (Playwright + axe-core + pixelmatch, pinned; Chromium already installed). It is **passive and read-only**: GET/HEAD only, no form submits, no clicks, no logins, cookie values never shown. Reports go to `<cwd>\.work\webqa\<mode>-<time>\` (check with `git check-ignore .work`; add `.work/` to `.git/info/exclude` if it prints nothing) unless `--out` is given.

## Run it
```
# one site: crawl up to 25 pages, 2 viewports, axe, screenshots
node "{{MAK_ROOT}}/tools/webqa/webqa.mjs" smoke https://example.com --max-pages 25 --check-links --sitemap
# localhost (self-signed https: add --insecure)
node ...\webqa.mjs smoke http://localhost:5000 --max-pages 15
# compare two URLs: pages found by crawling A are fetched on B and diffed
node ...\webqa.mjs compare https://uat.example.com https://www.example.com --max-pages 20 --ignore-selector ".cookie-banner,#chat"
# compare chosen paths only
node ...\webqa.mjs compare http://localhost:5000 https://uat.example.com --paths /,/about,/contact
```
Options: `--viewports 375x812,768x1024,1366x900`, `--delay 300` (ms between pages), `--no-screenshots`, `--no-axe`, `--threshold 0.1` (pixel sensitivity), `--timeout 30000`. Exit code 1 means high-severity findings.

## Read the result honestly
1. Open `report.md`: findings by type (high/medium/low), per-page table, security-header table, link check, and for compare a per-path diff table plus pixel-diff images in `diffs/`.
2. **Triage:** real defects (404/5xx, console errors, broken images, missing h1/title/canonical, zoom blocked, critical a11y, mixed content) versus environment noise (host-specific URLs, dynamic banners, ads, timestamps, cookie popups; use `--ignore-selector`). Hosts are already normalised to `{origin}` in compare.
3. Explain each high finding with evidence (URL, selector or header) and the likely fix. Do not claim the site is "fully tested".
4. Interactive flows (login, forms, checkout, search) are NOT covered by the crawler. For those on local/staging use the `webapp-testing` skill (Playwright scripts) and write the steps down.
5. After fixes, rerun the same command and show before/after counts.

## What this does not do (say it)
Not a penetration test or DAST; no load testing; no authenticated areas; no JS flows behind clicks; screenshots differ naturally between environments with different data. For deeper security use `security-gate` (local DAST on localhost only). For performance numbers beyond load time use Lighthouse/Web Vitals tooling when available.

## Safety
- Only test URLs the user gave. The crawler is browser-like (one page at a time, delay between pages), but keep `--max-pages` small on client production sites and never run it against third-party sites.
- No auto-fixes on live systems; fixes happen in the repo and are reviewed; never deploy.
- If a site is behind staging authentication, ask the user how to supply access (do not put passwords in commands or reports).
