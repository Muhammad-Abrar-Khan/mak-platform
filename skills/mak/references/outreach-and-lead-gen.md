---
name: outreach-and-lead-gen
description: >-
  Draft-only B2B outreach and lead-generation pipeline for /mak for product sales (corporate gifting, wholesale, OEM) and software dev services. Use when finding buyers, profiling public company signals, verifying contact status, drafting personalized cold emails, checking send windows, or planning suppression/deliverability hygiene.
---

Load when: finding corporate-gifting, wholesale, OEM, or dev-service prospects; profiling public company sites; drafting Email 1/follow-ups; verifying deliverability/suppression/send-window rules; or asked about Sellbird.

Delegate to (do not duplicate): `emails` (sequence structure), `copywriting` / `copy-editing` (tightening prose), `market-research` (ICP & segment research).

# Outreach & Lead Gen (DRAFT-ONLY, Evidence-Gated)

**Hard boundary:** `/mak` **drafts only**. Every single draft passes `tools/outbound-gate.py`, requires individual owner approval (no batch approve-all), and is **sent manually by the owner**.

## 1. Staged Pipeline (Patterns Only — Zero Model Waste)
1. **Discover:** list matching target companies (corporate gifting / HR / procurement / wholesale / OEM for product sales; agencies / SMBs / CMS sites needing engineering help for dev services) from public directories or owner-provided lists.
2. **Profile (deterministic, zero model call):** fetch/read only the company's **own public pages** (respecting terms/robots; never scrape behind logins or CAPTCHAs). Store concrete **signals** with exact `source_url` + `observed_date` (e.g., gifting page, Careers page, slow mobile page, outdated copyright/CMS stack, missing schema).
3. **Decision-maker (public site only):** record at most **2 decision-makers named on the company's own site** (role + name + source URL). No speculative scraping.
4. **Address status check:** classify each email as `verified` | `risky` | `guess` | `invalid`. **Draft ONLY for deliverable (`verified`) records** matching the authoritative recipient record (`outbound-gate.py` enforces `deliverable: true`).
5. **Draft:** write plain-text Email 1 following Section 2.
6. **Deterministic gate:** run `python "{{MAK_ROOT}}/tools/outbound-gate.py" <draft.json> --records <records.json> --suppression <suppression.json>`. Rejections (`REJECT`, exit 1) must be fixed; holds (`HOLD`, exit 3) require individual owner review.
7. **Individual owner approval & manual send:** owner reviews one draft at a time (if ever using token minting, owner runs `tools/mak-approve.py` personally — agent never invokes it) and sends manually from their mail client.

## 2. Draft Formula & Policy Defaults (`config/outbound-policy.json`)
Every Email 1 draft MUST follow:
1. **One verified fact** linked directly to a stored observation + `source_url`. **No evidence = NO draft. Never invent facts, compliments, or metrics.**
2. **Its likely business cost** (concise, grounded, non-hyped).
3. **One free micro-offer phrased as a yes/no question** (e.g., send a 3-point note, sample mockup list, or quick diagnostic PDF only if they reply yes).

Defaults enforced by `config/outbound-policy.json` (read-only reference):
- Plain text only (`plain_text_only: true`), zero HTML tags, zero unfilled placeholders (`{{...}}`, `[NAME]`, `TODO`).
- **Email 1:** **30–50 words**, **0 links**, subject **2–5 words** lowercase (WARN on mismatch). Where recipient-country law requires a plain-text opt-out line or physical postal address (e.g., CAN-SPAM), confirm whether compliance footer words count toward the cap in `outbound-gate.py` so the body stays compliant and link-free.
- Banned cliché phrases rejected automatically (e.g., *"hope this finds you"*, *"reaching out"*, *"just wanted to"*, *"worth a quick chat"*, *"i'd love to"*, *"quick question"*).

## 3. Send Windows, Suppression & Data Privacy
- **Send window:** recipient-country **local office hours** (e.g., 09:00–17:00), respecting **configurable weekend days per country** (do not assume Sat–Sun globally — e.g., GCC jurisdictions vary between Fri–Sat and Sat–Sun; verify current local workweek before scheduling).
- **Suppression / opt-out list:** maintain an authoritative append-only opt-out file (email + domain + date + reason). Immediately add anyone who replies "no/unsubscribe/remove". Never re-draft suppressed contacts.
- **Data boundary:** **real contact data lives in a gitignored folder outside the repo** (e.g., owner-managed local directory). Never print real names, emails, or phone numbers in global files, git repos, chat logs, or derived reports — report **counts only** (`verified: N, suppressed: M`).
- **Legal flags (flag, do not give legal advice):** recipient-country rules apply (e.g., GDPR/PECR legitimate-interest & opt-out, CAN-SPAM physical address + opt-out, Pakistan PECA/local commercial rules, GCC PDPL/telecom rules) — **owner verifies compliance** with counsel/official guidance before sending.

## 4. Sellbird Compliance Boundary (AGPL-3.0, Patterns Only)
Do **NOT** install, vendor, fork, or depend on `ethanplusai/sellbird` (AGPL-3.0 from v0.4.0+; zero text/code copied). If the owner ever explicitly asks to adopt it separately, output a **setup plan + risk list only**:
- **License risk:** AGPL-3.0 copyleft obligations if modified and offered as a hosted service; CLA on contributions.
- **Provider-terms risk:** unattended loops running through consumer Claude Pro/Max or ChatGPT CLI subscriptions sit in a grey/violative zone of provider terms (official API keys are expected for automated wrappers/products).
- **Deliverability plan:** dedicated **secondary sending domain** (never primary root domain), **SPF + DKIM + DMARC** DNS checks, blacklist/bounce monitoring, **2–4 week warmup ramp** starting low (treat daily cap as ceiling, not quota).

## Gotchas
- Never pass a guessed or catch-all (`risky`) email into drafting as deliverable — bounces ruin domain reputation fast.
- Zero-link rule on Email 1 helps both policy compliance and spam-filter survival; wait for a positive reply before sharing portfolios/catalogs.
- Putting even synthetic placeholder emails in `outbound-gate.py` without `--records` and `--suppression` leaves real enforcement incomplete; always point to the authoritative external files.
