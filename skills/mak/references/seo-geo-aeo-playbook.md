---
name: seo-geo-aeo-playbook
description: >-
  Diagnostic and execution playbook for traditional SEO, technical SEO, local SEO/GBP, GEO (AI search visibility), and AEO (featured snippets/PAA). Use when a site is not ranking, diagnosing traffic drops, auditing keywords/backlinks/canonicals, planning topical maps, researching Pakistan/GCC or Roman-Urdu queries, or verifying FAQ/HowTo rich-result eligibility.
---

Load when: the user asks why a site is not ranking, wants keyword/topical-map/backlink/local SEO work, targets Pakistan/GCC or Roman-Urdu search, or asks about GEO/AEO/AI citations or FAQ/HowTo schema.

Delegate to (do not duplicate): `seo` (implementation & CWV), `seo-audit` (technical/indexing diagnosis), `schema` (JSON-LD validation), `programmatic-seo` (template pages at scale), `conversion-tracking` (GSC/GA4/GTM attribution).

# SEO / GEO / AEO Playbook

## 1. "Not Ranking" Diagnosis Order
1. **Indexed?** Check `site:<domain>` manually + Google Search Console (GSC) *Page indexing* report (`noindex`, `robots.txt` block, soft 404, canonical pointing elsewhere, redirect loop, crawl budget).
2. **Matched intent?** Inspect top 5 organic results manually — format (PDP vs guide vs category), depth, language, region, brand strength.
3. **Technics & speed:** PageSpeed Insights (mobile first), Core Web Vitals (LCP/INP/CLS), HTTPS/non-www canonical consistency, mobile usability, JS rendering of critical text.
4. **Content & internal links:** thin/duplicate copy, missing H1/title match, orphan pages (0 internal links), weak topical cluster support.
5. **Authority & trust:** referring domains, brand mentions, E-E-A-T signals (real author/company details, policies, contact info).
6. **Recent change:** domain/CMS migration, dropped redirects, URL slug changes, Google core/spam update timing.

## 2. GSC + PageSpeed Workflow (Free, Measured)
- Pull from GSC: Queries/Pages with high impressions + low CTR (title/meta opportunity), positions 5–20 ("striking distance"), coverage exclusions, sitemap status, Core Web Vitals field data (CrUX) vs lab data.
- Run PageSpeed Insights on **home, key category, top PDP/landing page, blog post** (mobile & desktop). Record exact scores + date; re-test after fixes.

## 3. Keyword Audit & Manual Top-5 SERP Check
Classify each target query before writing:
- **Easy:** weak/forum/outdated top-5 pages, exact intent mismatch, low-authority niche sites ranking.
- **Medium:** mixed mid-tier brands and specialized guides; winnable with superior depth, original data/media, and clean structure.
- **Hard:** dominant marketplaces, Wikipedia, major brands, or heavy paid/local-pack crowding — target long-tail or comparison/angle queries first.
- Manually review the **top 5 SERP results** for every priority keyword: page type, word/section coverage, media/tables, PAA questions, and missing angles.

## 4. Free DR Proxies & Honest Labeling
Always label metrics explicitly as **MEASURED** (first-party verified) vs **ESTIMATED** (third-party proxy):
- **Open PageRank** (free API/lookup): **ESTIMATED** domain authority proxy.
- **Ahrefs Webmaster Tools** (verified **owned** sites only): **MEASURED/THIRD-PARTY** crawl + backlinks to *your own* site (cannot inspect competitors free).
- **Bing Webmaster Tools** (verified **owned** sites): **MEASURED** Bing search + crawl/SEO reports.
- **Honest limit:** *competitor backlink profiles have no true free equivalent.* Never fabricate DR, traffic, or search-volume numbers; label missing data `CAN'T VERIFY`.

## 5. Topical Map, Content & Technical Audits
- **Topical map:** `Pillar page` -> `Supporting clusters` -> `Glossary / definitions` -> bidirectional descriptive internal links (no orphan pages; avoid keyword cannibalization).
- **Content / duplicate / canonical audit:** merge or `noindex` thin near-duplicates; verify self-referencing canonicals, pagination, URL query parameters (`?sort=`, `?utm_`), `hreflang` reciprocity (e.g., EN/AR for GCC).
- **On-page + technical:** unique `<title>` (front-load topic) & meta description, single `<h1>`, logical heading tree, descriptive image `alt`, clean slugs, XML sitemap (only indexable 200 URLs), `robots.txt`, 301 chains flattened, zero broken internal links.
- **Backlink audit (owned sites):** inspect anchor diversity, spammy scraped domains, broken backlinks pointing to 404s (reclaim via 301), unlinked brand mentions. Disavow only with verified manual-action or severe spam evidence.

## 6. GEO (AI Search) & AEO (Snippets / PAA)
- **Answer-first structure:** 40–60 word direct answer right under each question heading, followed by bullets/table/evidence.
- **Entity SEO & E-E-A-T:** clear brand/entity description, consistent About/Contact/Shipping/Returns/Privacy pages, real author bios, original photos/specs/pricing clarity, external citations for statistics.
- **AI-citation tracking (free):** maintain a fixed set of **10–20 target prompts** tested monthly across accessible AI assistants (same wording, logged date, cited URL yes/no, competitor named). Mark results as directional snapshots, not deterministic rankings.
- **AEO:** target People Also Ask (PAA) headings, definition boxes, numbered steps, and concise comparison tables.
- **Rich-result eligibility rule:** **verify current Google Search Central documentation before promising FAQ or HowTo rich results** (Google restricted FAQ rich results primarily to authoritative gov/health sites and deprecated HowTo rich results — re-verify live before quoting!). Validate eligible schema (`Product`, `Offer`, `Organization`, `BreadcrumbList`, `LocalBusiness`, `Article`) via `schema` skill + Google Rich Results Test.

## 7. Pakistan / GCC & Roman-Urdu Research + Local SEO / GBP
- Research English + regional variants (e.g., "jacket" vs "leather jacket Karachi/Pakistan/Dubai/Riyadh/UAE/KSA", wholesale/OEM/corporate-gifting terms, delivery/COD phrases, Arabic intent for GCC where applicable).
- **Roman-Urdu queries:** test real phrasing via autocomplete, GSC queries, and WhatsApp/customer questions (never rely solely on machine translation).
- **Local SEO & Google Business Profile (GBP):** verified owner claim, accurate primary + secondary categories, consistent **NAP** (Name, Address, Phone) matching site footer + `LocalBusiness` schema, real storefront/workshop photos, hours (incl. Ramadan/weekend norms), services/products list, Q&A, review response cadence (draft replies for owner).

## Gotchas
- Never promise rankings, traffic timelines, or FAQ/HowTo rich results without verifying live Google eligibility docs.
- GSC `site:` counts and PageSpeed *lab* scores are proxies — always pair with real GSC Coverage & CrUX field data when available.
- Duplicate product pages across colors/sizes/UTM params destroy crawl efficiency; enforce canonical tags and exclude filtered URLs from sitemaps.
