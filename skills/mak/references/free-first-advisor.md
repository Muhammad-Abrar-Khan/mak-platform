---
name: free-first-advisor
description: >-
  Free-first stack, hosting, media, marketing, and tooling advisor for /mak. Use when choosing hosting, databases, image CDNs, analytics, CRM, social scheduling, APIs, or paid SaaS tools on a zero or lean budget (Pakistan/GCC solo developer and ventures).
---

Load when: choosing tools, hosting, storage, image optimization, CRM, email/social schedulers, or public APIs; when asked for a free alternative, lower cloud costs, or comparing free vs paid plans.

Delegate to (do not duplicate): `deployment-environments-and-edge` (edge/CDN/domain cutover config), `performance-playbook.md` (free-first image hosting decision tree).

# Free-First Advisor

Always present the **free path first** before recommending any paid tier. Clearly state **when paid is genuinely justified** (compliance, commercial ToS, reliability, or exceeded hard quotas) and avoid recommending tools that require heavy GPU/RAM on an i5 / 16 GB laptop.

## 1. Default Free-Tier Shortlist
*(Public web checks recorded **2026-12-21**; **always re-verify official pricing pages before launch** — limits change frequently.)*

| Need | Free-First Default | Key Verified Limit / Caveat (2026-12-21) | When Paid Is Genuinely Needed |
|---|---|---|---|
| Static / Jamstack hosting | **Cloudflare Pages** (Free) | $0, unlimited bandwidth, 500 builds/mo, 20k files/deploy; Functions share Workers Free (100k req/day, 10 ms CPU). | Heavy SSR compute or enterprise SLA. |
| Next.js hosting | **Vercel Hobby** (non-commercial) | $0; 5k image transforms/mo, 300k cache reads, 100k cache writes (HTTP 402 on overage). **ToS: personal/non-commercial only.** | Commercial revenue sites (any shop) -> Vercel Pro or Cloudflare/VPS alternative. |
| Image optimization & CDN | Prebuilt WebP/AVIF + **Cloudinary Free** or **Cloudflare Images** remote transforms | Cloudinary: 25 credits/mo unified (1 credit = 1k transforms OR 1 GB storage OR 1 GB image bandwidth). CF Images: 5k unique remote transforms/mo (no storage). | Large high-traffic catalogs exceeding 25 credits/mo or requiring DAM workflows. |
| CRM & lead tracking | **HubSpot Free** | Re-verify live contact/feature caps (`CAN'T VERIFY` exact current limit here). | Automated multi-step workflows, custom roles, or high-volume reporting. |
| Social publishing & inbox | **Meta Business Suite** (FB/IG/WA Business) + **Buffer Free** | Re-verify live Buffer Free channel/queue caps (`CAN'T VERIFY` exact current limit here). Owner posts/approves manually. | Multi-brand team approval queues or bulk cross-platform analytics. |
| Search & analytics | **GSC**, **Bing Webmaster**, **GA4**, **GTM**, **Ahrefs Webmaster Tools** (owned sites only) | $0; verified ownership required. No free competitor backlink equivalent. | Competitor backlink intelligence or enterprise BI retention. |
| Dev/SaaS free-tier lookup | `ripienaar/free-for-dev` (bookmark only; no explicit OSS license) | Awesome-list links drift — verify target pricing page before adopting. | N/A |
| Free public APIs | `public-apis/public-apis` (MIT index) | Each listed API has independent rate limits, auth, and privacy terms. | SLA-backed commercial data feeds, payments, verified email/enrichment. |
| Local AI/brand experimentation | **Google Labs Pomelli** (browser only) | Free during experimental preview; check Pakistan/GCC sign-in availability live; never upload confidential client assets. | Guaranteed uptime, commercial SLAs, or private enterprise data isolation. |
| Realistic product pictures (no own photos yet) | **AI Horde** (volunteer GPUs, documented anonymous key, SDXL models) + local cut-out with **IS-Net** (`onnxruntime` on the CPU, 8–15 s each) | Checked 2026-12-23: 101 pictures (1024 px) in about 35 minutes, 45 requests in parallel accepted. Outputs are free to use; anonymous pictures are shared with LAION, so send generic text only, never client files. Check each model's own licence (commercial use, credit). Blank the invented neck labels and lettering. Never present the pictures as photos of finished goods. | Real studio photos of the finished product. |

## 2. Recommendation Protocol
1. State the **exact workload & constraint** (traffic, commercial vs personal, laptop CPU/RAM, data sensitivity).
2. Present **Option 1: Free / local / prebuilt** with exact known limits, ToS restrictions, and check date.
3. Present **Option 2: Paid upgrade trigger** (specific metric/ToS threshold that justifies spending money, not vague "better DX").
4. Flag **lock-in & privacy** (credit card required? telemetry on by default? data leaving machine? export path?).
5. End with **"Manual Steps Needed From You"** (account creation, DNS verification, card checks — `/mak` never creates accounts or spends money).

## 3. Free-First Laptop Guard (i5, 16 GB, No GPU)
- Prefer stdlib/lightweight scripts, browser tools, and prebuilt static assets over local LLMs, heavy Docker stacks, Rust monorepo compiles, or GPU-dependent renderers.
- Use isolated venvs only when explicitly approved (e.g., `tools/optional/`).

## Gotchas
- Never recommend **Vercel Hobby** for a commercial client store without flagging its personal/non-commercial Terms of Service restriction.
- Free tiers marked "soft limit" or "overage billing off" can still silently throttle or break uncached images (`HTTP 402`) — monitor quota dashboards monthly.
- Do not copy awesome-list tables wholesale into repos without checking licensing (`free-for-dev` has no explicit open-source license file).
