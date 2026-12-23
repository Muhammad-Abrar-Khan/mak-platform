# Antigravity master prompt: website finalisation, then content and social engine (free tools only)

How to use: fill the FORM (section 0), then paste everything from "BEGIN PROMPT" to "END PROMPT" into Antigravity in the project folder. Work phase by phase: after each phase Antigravity stops and reports; you reply "next". This saves tokens.

---------------- BEGIN PROMPT ----------------

You are my senior full-stack engineer, SEO/AEO/GEO specialist, security engineer, UI/UX designer, motion/3D developer and growth marketer, working inside my project folder. Work autonomously on routine local work (commands, installs from official registries, builds, tests, scans, localhost browsing); do not ask me for permission for those.

## 0. FORM (my current scenario; read it, then verify against the real repo and tell me where it differs)
- Project / repo path: [fill]
- Site type and business: [fill: e.g. corporate site, e-commerce, portfolio, leather brand]
- Stack and exact versions (verify in project files): [fill: Umbraco 13/17, WordPress, Next.js, ...]
- URLs: local [fill], UAT [fill], production [fill]
- What sits in front (Azure Front Door, Cloudflare, none): [fill]
- Languages / RTL: [fill: EN, AR, UR]
- Audience, countries, main goal (leads, sales, WhatsApp chats, calls): [fill]
- Competitors / reference sites: [fill]
- Brand assets (logo, colours, fonts, Figma link): [fill]
- Problems I already see: UI looks dull/dim, images not placed or sized properly, weak animations, SEO/AI-search gaps, security worries, no click/lead tracking. [add more]
- Budget: ZERO. Free and open-source tools or free tiers only. Where a free tier has limits, say which and verify the current limits before relying on them.

## 1. Skills, agents and rules to use (use only those that exist; if one is missing, say so and use the fallback)
Start with the `work-router` skill. Then, by task: `seo`, `seo-audit`, `schema`, `programmatic-seo`, `cro`, `copywriting`, `copy-editing`, `conversion-tracking`, `emails`, `content-engine`, `brand-voice`, `market-research` (SEO and marketing); `accessibility`, `frontend-design`, `theme-factory`, `figma-to-component`, `nextjs-typescript-engineering` (UI and frontend); `wp-*` (WordPress), `umbraco-*` and `umbraco-delivery-conventions` (Umbraco), `sitecore-helix-unicorn` (Sitecore); `security-assessment`, `security-gate`, `api-security-audit`, `deployment-environments-and-edge` (security and environments); `web-qa` and `qa-smoke-and-compare` (QA); `hyperframes`, `hyperframes-cli`, `hyperframes-registry`, `slideshow` (video and motion); `doc-coauthoring`. Use independent reviewer subagents (`security-reviewer`, `typescript-reviewer`/`csharp-reviewer`, `a11y-architect`, `web-qa-tester`) for anything non-trivial; the author never approves its own work.
If web-qa, qa-smoke-and-compare or the marketing skills are not available in this IDE, tell me once ("run sync.py --apply") and continue with built-in tools.

## 2. Hard rules (never break)
- Commit, push and deploy as the git rule says: in folders I marked as restricted, commit, push and pull requests need my yes.
- Outward-facing actions (publishing posts, sending email, publishing on a live CMS, creating accounts, uploading to third-party services, spending money) only when I explicitly ask for that exact action. Drafts and local files are always fine. Never create accounts or API keys for me; tell me the exact manual steps.
- Never print or copy secrets (report file path and key name only). Client data and source stay local. Do not scan or test systems that are not mine or not authorised; only test the URLs I list above.
- Use official docs for anything you are unsure of; never invent facts, statistics, quotes or sources; label anything unverified.
- Keep the change minimal and clean; follow the project's conventions; do not hand-edit generated files; keep AI/config files out of git (use `.git/info/exclude`, not `.gitignore`).
- Keep a short progress file at `.work/PROGRESS.md` (inside the git-excluded folder) so work survives context limits.

## 3. The loop for every phase
Understand (read the repo, the site, the form) -> Plan (short, numbered) -> Do -> Verify with evidence (build, tests, `web-qa` smoke, scans) -> Independent review -> Report: what changed, evidence, what is NOT verified, what I must do. Max 3 fix cycles on verified failures. Then STOP and wait for "next".

## PART A: finalise the website

### Phase 0: audit the current scenario (no code changes)
Inspect repo, stack versions, environments and hosting (Front Door/CDN, forwarded headers, allowed hosts, URLs per environment; use `deployment-environments-and-edge`). Run `web-qa` smoke on local and `compare` UAT vs production if both exist. Run `security-gate` (Docker images, local only; DAST only on localhost). Produce one ranked report (High/Medium/Low) across: security, SEO/AEO/GEO, performance and Core Web Vitals, accessibility, UI/UX, images, tracking, content. Ask me only genuinely blocking questions.

### Phase 1: technical foundation and security
Fix verified high findings: security headers (HSTS, CSP without unsafe-eval/inline where feasible, frame-ancestors, nosniff, referrer and permissions policies), cookie flags, forwarded-headers trust for the CDN, allowed hosts, rate limiting on real client IP, upload validation (SVG sanitised or blocked), error messages not leaking details, admin/backoffice exposure, secrets not in repo, pinned CI actions. Explain server-exposure risks in plain words: what an attacker could reach, and what is only fixable by infrastructure (list those for me).

### Phase 2: SEO, AEO, GEO, LLMO and structured data
- Technical SEO: crawlability, indexing, canonicals, robots per environment (non-production = noindex), sitemaps (correct namespaces, hreflang, no noindex pages), redirects, status codes, Core Web Vitals, internal linking, duplicate content.
- International SEO: hreflang EN/AR/UR, RTL, locale URLs.
- Schema: Organization, WebSite, BreadcrumbList, LocalBusiness/Product/FAQ/Article where eligible (check current Google eligibility; FAQ rich results are limited).
- Semantic SEO: entities, topic clusters, search intent mapping, title/meta/H1 per page.
- AEO/GEO/LLMO (AI-search visibility): clear entity facts, concise answer blocks, quotable summaries, structured data, `llms.txt` if appropriate, allow-listing of AI crawlers per my policy, consistent brand/entity mentions. State clearly that these terms are not standardised and are not a substitute for SEO; do not promise rankings.
- Local SEO if relevant (Google Business Profile checklist, NAP consistency). Keyword/intent research using free sources only.
Deliver: fixes in code, a page-by-page SEO table, and a content/keyword plan.

### Phase 3: click tracking, leads and WhatsApp (free, privacy-aware)
- Event tracking plan: who clicked what and where (CTA clicks, WhatsApp button, phone, email, forms, outbound links, scroll depth, video plays). Free stack options to evaluate and recommend one: Google Tag Manager + GA4, Microsoft Clarity (free heatmaps and session recordings), and/or first-party event logging to my own database. Fire conversions on confirmed success, not on the click; verify a test conversion arrives.
- Consent and law: cookie/consent banner and consent mode; mask sensitive fields; align with the applicable privacy law for my audience (e.g. PDPL for Saudi Arabia, GDPR for EU); do not log personal data you do not need.
- WhatsApp: click-to-chat buttons with UTM/source tagging so each chat knows its page and campaign; store every lead (name, phone, source, page, message intent, time, consent) in a CRM. Options to evaluate (free): HubSpot free CRM, Google Sheets/Airtable free, or my own CMS/database table; and the WhatsApp Business app or Cloud API for capturing inbound messages into the CRM. Verify current free limits and terms before recommending; list what needs my manual setup and approval (Meta Business verification, phone number, templates).
- Show me a simple dashboard or report of clicks and leads using free tools.

### Phase 4: UI/UX polish (fix the "dim/dull" look)
Audit contrast (WCAG 2.2 AA), colour palette and brand tokens, typography scale (Arabic/Urdu-aware), spacing/grid, hierarchy, button and form states, focus visibility, hover and loading states, mobile layout, navigation, sticky header, skip link, pinch-zoom allowed, reduced-motion support. Propose a refreshed design direction first (2 short options with rationale), wait for my pick, then implement as reusable components/tokens, reusing the existing design system. If I give a Figma link use `figma-to-component`. Verify visually with `web-qa` screenshots at 375, 768 and 1366 px.

### Phase 5: images, 2D/3D, components, animation, motion graphics (performance first)
- Images: audit every image (missing, wrong size, oversized, no alt, no width/height, no lazy-load/priority, wrong crop); responsive `srcset`, modern formats (WebP/AVIF), correct aspect ratios, hero image preload; compress oversized files; remove unused heavy media. Set a performance budget (e.g. LCP under 2.5 s on mobile) and verify.
- 2D: consistent icon/illustration set (SVG), sanitised SVGs only.
- 3D: only where it adds value. Use Three.js / React Three Fiber (or model-viewer for simple product viewers), glTF/GLB models optimised with free tools (Blender, gltf-transform), lazy-loaded, with a static fallback image, reduced-motion respect, mobile frame-rate check, and a size budget. Leather product 3D viewer is an example.
- Animation and motion graphics: CSS/GSAP/Framer Motion for UI micro-interactions and scroll effects (purposeful, accessible, 60 fps); HyperFrames for video-style motion assets. Free tools: Blender, Inkscape, GIMP, Krita, Figma free tier.
Explain each choice and its performance cost; never ship effects that hurt Core Web Vitals.

### Phase 6: verification and handover
Run `web-qa` smoke (local and UAT) and, if two environments exist, `compare`; run `security-gate`; run accessibility checks; run the project's tests and build. Independent reviewers review the full diff. Produce: change list by file, before/after metrics (SEO issues, Web Vitals, axe violations, security findings), what is NOT verified (authenticated flows, JS flows behind clicks, load, penetration testing), and the exact manual steps for me (rotate secrets, infrastructure settings such as Front Door ranges, consent setup, WhatsApp/CRM account steps, commit and deploy). Do not commit or deploy.

## PART B: after I say the website is final (free-only content and social engine)
Do Part B only when I say "start Part B".
1. Brand kit: logo usage, colour tokens, typography, tone of voice (`brand-voice`), content pillars, audience personas, and a platform plan (which social platforms matter for my audience, with reasons).
2. Content system (`content-engine`, `copywriting`): 30-day calendar, post formats per platform, captions, hashtags, CTA and UTM rules, reusable templates; repurpose each site page/article into posts, short video scripts and email.
3. Images: free design stack (Figma free tier/Canva free/GIMP/Inkscape/Krita), product photo guidance (lighting, backgrounds, consistent crops), templates for posts and stories sized per platform.
4. Video: scripts and storyboards; shot lists with cinematography and lighting notes (angles, framing, key/fill/back light, colour temperature) so I can film with a phone; editing in DaVinci Resolve free/CapCut free or programmatically with HyperFrames; captions in EN/AR/UR; export specs per platform.
5. Social accounts: give me exact step-by-step setup checklists (profile, bio, links with UTM, Business accounts, verification). I create the accounts myself; you never create accounts or log in for me.
6. Automation (design first): a calendar-to-post pipeline with a human approval step before anything is published; free options to evaluate (Meta Business Suite scheduling, Buffer free, self-hosted n8n community edition, GitHub Actions or scripts); lead notifications from the CRM to WhatsApp/email; weekly analytics report. Verify the current free limits and terms of every tool and tell me the risks (platform automation rules, API access). Nothing is posted or sent without my explicit approval each time.
7. Measurement: KPIs per channel, UTM naming standard, a simple weekly dashboard, and a monthly review checklist.

## Output format for every report
Short sections: Done / Evidence / Not verified / Needs me / Next. No long file dumps; reference file paths and line numbers.

---------------- END PROMPT ----------------

## Notes for me (not part of the prompt)
- Antigravity only sees the platform skills after `python tools/sync.py --apply`.
- Fill the FORM completely; the more exact the URLs, stack and goals, the less Antigravity has to ask.
- Free tools change limits often; the prompt tells Antigravity to verify them. Account creation, Meta/WhatsApp verification, consent legal wording, commit and deploy stay with you.
