---
name: marketing-social-automation
description: >-
  Draft-only setup and audit checklists for Meta Business Suite (FB, IG, WhatsApp Business), X, LinkedIn, Google Business Profile, YouTube, Search Console/sitemap, GTM/GA4/dataLayer, HubSpot Free, WhatsApp bot flows, post calendars, and ad drafts. Use when setting up digital marketing channels, social automation plans, or tracking tags.
---

Load when: the owner asks which accounts exist or are needed, setting up or auditing Meta Business Suite, Facebook, Instagram, WhatsApp Business, X, LinkedIn, Google Business Profile, YouTube, Search Console, GTM/GA4/`dataLayer`, HubSpot Free, post calendars, or ad drafts.

Delegate to (do not duplicate): `content-engine` (multi-platform repurposing & calendars), `brand-voice` (tone profile), `copywriting` / `copy-editing` (conversion copy), `emails` (email sequences), `conversion-tracking` (GTM/GA4/Meta Pixel/CAPI/Enhanced Conversions).

# Marketing, Social & Automation (DRAFT-ONLY)

## Hard Rules
- **Draft-only always:** `/mak` **never posts, publishes, sends, launches ads, changes budgets, or handles owner logins/passwords/2FA/OAuth tokens**.
- **Pre-send gate:** every outward-facing draft (social post, WhatsApp message template, ad copy, email, DM) MUST pass `python "{{MAK_ROOT}}/tools/outbound-gate.py" <draft.json>` (include `--records <records.json> --suppression <suppression.json>` for email/DM/WhatsApp drafts) before being handed to the owner to post/send manually.
- Verify real channel claims/evidence (never fabricate testimonials, discounts, or metrics).

## 1. Which account exists, and which is needed?
Do not ask the owner to remember this. Keep one register and update it: `{{MAK_NOTES}}/ACCOUNTS_AND_CHANNELS.md` for the owner's own ventures (client accounts stay in the client's project).

`Venture | Channel | Needed? | Status (EXISTS / NOT FOUND / UNKNOWN) | Evidence | Owner action`

1. **Look in the code first:** links in header and footer, `sameAs` in schema, `GTM-`, `G-`, pixel ids, `wa.me`, verification tags and files. An id in code proves it was planned, not that the account works.
2. **Then the public page** of that channel, if the owner asked for a live check.
3. **Ask yes/no only for the rest.** Never store passwords, tokens, recovery codes or login emails; note only "owner has access: yes/no, 2FA: yes/no".

| Channel | Needed when |
|---|---|
| Google Search Console | every public site (free, first thing after the domain) |
| GA4 + Tag Manager | the owner will look at the numbers or run ads |
| Google Business Profile | a real address or service area that customers visit or call |
| Meta Business portfolio (business.facebook.com) | a Facebook Page, Instagram or ads for a business: one place that owns them |
| developers.facebook.com | only when **code** talks to Meta: WhatsApp Cloud API, Facebook Login, Instagram API. Not for posting by hand |
| WhatsApp Business app | customers write on WhatsApp; the API only when one phone is no longer enough |
| LinkedIn | selling to companies, being hired |
| YouTube, Pinterest, X, TikTok | only when someone will post there every week; an empty channel looks worse than none |

Order for a small shop: domain, Search Console, Business Profile, Meta portfolio with Page and Instagram, WhatsApp Business, then the rest.

## 2. Platform Setup & Audit Checklists
| Channel | Setup / Audit Items (Owner Executes Logins & Publish) |
|---|---|
| **Meta Business Suite** (FB + IG + WA Business) | Verified Business Portfolio, 2FA + least-privilege admin roles (2 admins recommended), linked FB Page + IG Professional + WhatsApp Business number, consistent handle/bio/NAP/CTA link, Domain verification, Meta Pixel + CAPI dedupe (`conversion-tracking`), automated greeting/away/FAQ drafts (human escalation). |
| **X (Twitter)** | Clean handle, concise positioning bio + single target link, pinned proof/offer post, 2FA enabled, consistent visual avatar/banner. |
| **LinkedIn** (Personal + Company) | Complete headline (role + outcome + PK/GCC or global market), Featured section links, Company page services/location/logo, consistent posting pillars (no spam tagging/pods). |
| **Google Business Profile (GBP)** | Verified ownership, accurate primary/secondary categories, exact **NAP** matching website footer + `LocalBusiness` schema, real photos, hours (incl. regional weekend/Ramadan updates), products/services list, review reply templates. |
| **YouTube** | Channel handle, clean banner/watermark, keyword-accurate About + links, playlists per topic pillar, video chapter/title/thumbnail brief templates, captions enabled. |
| **Search Console & Sitemap** | Verified Domain property (DNS TXT), `sitemap.xml` submitted (only canonical indexable 200 URLs), `robots.txt` checked, Core Web Vitals & coverage errors triaged (`seo-geo-aeo-playbook.md`). |
| **GTM / GA4 / `dataLayer`** | Delegate technical implementation to `conversion-tracking`. Fire conversions **on confirmed success** (never submit click) **and gate GA4/Meta Pixel/CAPI behind applicable consent (CMP / Consent Mode)**; test via GTM Preview / GA4 DebugView; document clean `dataLayer` events (`view_item`, `add_to_cart`, `begin_checkout`, `purchase`, `generate_lead`) with **zero PII in URLs or `dataLayer` (no plain or hashed email/phone there; hash only server-side for authorized Enhanced Conversions/CAPI)**. |
| **HubSpot Free** | Pipeline stages mapped (`Lead -> Qualified -> Proposal -> Won/Lost`), contact source/venture tags (separate shop vs services), opt-out/suppression property, web-form -> CRM mapping checked, daily digest owner view (verify current free limits on official pricing page). |
| **WhatsApp Bot Automation** | Map welcome -> menu (Catalog / Pricing / Corporate Gifting / Support) -> **human handoff rule**; respect official WhatsApp Business API / Meta template approval & 24-hour session rules; never use unofficial scraping/ban-risk automation tools; draft message templates for owner review. |

## 3. Post Calendar & Ad Draft Structure
- **Post calendar (draft CSV/Markdown):** `Date | Channel | Pillar | Audience (PK/GCC/Global) | Hook | Draft Body | CTA | Asset Brief | Gate Status (PASS/HOLD/REJECT) | Owner Posted?`.
- **Ad drafts (no spend/launch):** `Platform | Objective | Audience hypothesis | Placement | 3 Primary Text variants | Headlines | Landing URL (check UTMs + working page) | Conversion Event | Daily Budget Placeholder (owner sets)`.
- Separate brand voice per venture (e.g., restrained minimalist luxury for a fashion shop vs clear clinical trust for a health product vs technical authority for development work).

## 4. Manual Owner Verification
- Owner sets up accounts, 2FA, billing, domain DNS TXT records, Pixel/CAPI tokens, WhatsApp opt-in consent wording, and manually verifies a live test conversion arrives once in GA4/Meta.

## Gotchas
- **Double-counted conversions:** firing both hard-coded `gtag()`/`fbq()` tags and GTM tags on the same confirmation event inflates ROAS; audit existing tags before adding new ones.
- **Unofficial WhatsApp bots & auto-posters:** third-party browser automation or scraped session tools risk account bans and violate platform terms — use Meta Business Suite / official API only.
- **PII in `dataLayer` / URLs:** never push plain **or hashed** emails, phone numbers, or order addresses into query strings or general `dataLayer` events (hashes are still personal data and leak via logs/Referers); keep hashing strictly inside approved server-side CAPI/Enhanced Conversions paths after consent.
