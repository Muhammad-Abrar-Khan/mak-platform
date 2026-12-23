---
name: lessons
description: >-
  Append-only owner correction ledger for /mak. Use before starting UI, styling, product card, favicon, product-image, or Next.js/Vercel hosting work to avoid repeating previously corrected mistakes, and when proposing a new confirmed lesson.
---

# /mak Lessons Ledger (Append-Only)

Rules:
- **Propose-then-write:** never silently append to this file. Show the exact single-line lesson (`date | scope | rule | why`) and append only after explicit owner confirmation.
- **No secrets or client confidential data:** store reusable engineering/design rules only (never tokens, credentials, private URLs, or personal data).
- **Append-only:** do not rewrite or delete prior confirmed lessons; if a rule is superseded, append a new entry marked `SUPERSEDES #N`.

## Confirmed Lessons

| # | Date | Scope | Rule |
|---:|---|---|---|
| 1 | 2026-12-21 | CSS / Layout | Remove excess margin/padding via **global design tokens**, not per-component patches. |
| 2 | 2026-12-21 | UI / Visual | Keep a **minimalist, uncluttered look** — remove redundant badges, chips, pills, and stacked borders. |
| 3 | 2026-12-21 | Branding / SEO | Ship a **crisp, high-contrast favicon** legible at 16px and 32px on both light and dark browser tabs. |
| 4 | 2026-12-21 | E-commerce Cards | Leave **no blank gap** on price-less product cards; render aligned fallback text (e.g., "Price on request") so card rows stay even. |
| 5 | 2026-12-21 | Product Media | **Never crop jackets or bags** in listing/PDP frames — use `object-contain` inside a consistent studio frame. |
| 6 | 2026-12-21 | Product Media | **No third-party logos** or watermarks in product images (flag as `THIRD_PARTY_LOGO` / `WEB_SOURCED_RISK`). |
| 7 | 2026-12-21 | PDP Gallery | **Every PDP gallery image must show the exact same product** (matching SKU, color, hardware, and cut). |
| 8 | 2026-12-21 | Next.js / Hosting | **Watch Vercel image-optimization limits** (Hobby: 5,000 transforms/mo, non-commercial ToS — see `performance-playbook.md`). |
| 9 | 2026-12-21 | Workspace Hygiene | **No duplicate sibling folders or stray `.tmp` files** (`*-old`, `*-v2`, `*-backup`, `*-ticket`, `*-verify-*`, dated copies). Isolate work via Git branches (`feat/<slug>`, `fix/<ticket>`, per git approval rules) or in-place edits only; scratch files stay in OS temp or a gitignored folder and are cleaned up when done. |
| 10 | 2026-12-23 | Product Media | Product pictures look like **real studio photos** (sharp, premium, own design), never drawings. Pictures of other shops are not copied. |
| 11 | 2026-12-23 | Product Media | **No mark of anyone in any picture**, also no invented labels or letters in generated pictures (extends #6). |
| 12 | 2026-12-23 | Lists | **Load on scroll instead of a "load more" button**; back button returns to the same place, all items stay in the HTML. |
| 13 | 2026-12-23 | Loading | **Skeleton only where something is slow**; everything that is ready shows at once. No full-screen loader. |
| 14 | 2026-12-23 | Motion | **One good 3D animation that does a job** is welcome: still picture first, lazy loaded, reduced motion respected. |
| 15 | 2026-12-23 | Positioning | The first screen says **whom the business serves** (B2B or private buyers). |
| 16 | 2026-12-23 | Prices | If a product comes in several materials, show **each price with its material** on the card and the product page. |
| 17 | 2026-12-23 | Work Style | New wishes during running work **join the list**; the earlier work goes on and is reported too. |

## Gotchas
- Do not mix project-specific one-off content edits or client secrets into this global ledger.
- Never apply a new rule from a single ambiguous comment — confirm with the owner first, then append.
