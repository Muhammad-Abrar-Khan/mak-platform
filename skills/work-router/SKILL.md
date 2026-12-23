---
name: work-router
description: >-
  Start-here router for ANY new task or project in any domain: client CMS sites (Umbraco, Sitecore, WordPress, Shopify), web apps (.NET, Next.js), security and deployment questions, design and UI, SEO, content and marketing, social and video, documents and book writing, research, export and trade business, automation, portfolio and personal projects. Maps the request to the right skills, agents, workflows and safety gates, and says what to ask first. Use at the beginning of every non-trivial task, when unsure which skill or agent to use, or when the user asks how to approach a job.
---

# Work Router

## The loop (use for every non-trivial job)
1. **Understand:** restate the goal and success criteria; read the project's own files first; ask for what is missing (environments and URLs, who deploys, CDN/WAF in front, versions, audience, language).
2. **Plan:** small verifiable steps (agent `planner`; `principal-architect` only for design decisions).
3. **Do:** domain skill/agent below. Smallest correct change.
4. **Verify:** build/tests/scanners, evidence not claims (`verification-loop`).
5. **Independent review:** someone other than the author (`independent-code-review`, `security-reviewer`, `database-reviewer`, `typescript-reviewer`, `csharp-reviewer`, `a11y-architect`).
6. **Report:** what changed, how verified, what is not verified, what the user must do. Repeat steps 3-5 at most 3 times on *verified* failures.
Simple one-file tasks: skip the loop and just do it. Git and deploy: see Gates.

## Pick by intent
| The user wants... | Use |
|---|---|
| New or existing **Umbraco** site (13 or 17) | `umbraco-delivery-conventions`, `cms-content-modeling`, agent `umbraco-specialist`; v17 backoffice extensions: `umbraco-version-guard` first, then `umbraco-backoffice`, `umbraco-dashboard`, `umbraco-property-editor-ui`, `umbraco-review-checks`. Umbraco 13 backoffice (AngularJS) is NOT covered by the v17 skills |
| **Sitecore** 10.x (Unicorn or SCS) | `sitecore-helix-unicorn`, agent `sitecore-specialist`; never apply ASP.NET Core patterns to net48 |
| **WordPress** client site | `wordpress-router` then `wp-project-triage`; plugins `wp-plugin-development`; blocks `wp-block-development`; themes `wp-block-themes`; REST `wp-rest-api`; ops `wp-wpcli-and-ops`; speed `wp-performance`; static analysis `wp-phpstan`. WooCommerce: no skill yet. Skills target WordPress 7+; check the site's version. Only run wp-cli against local/staging |
| Shopify | not installed (vendor telemetry must be sanitized first); use official docs |
| Whole new site start to end | `feature-delivery` + domain skill + `figma-to-component` (if a design exists) + `seo` + `accessibility` + `deployment-environments-and-edge` + `release-readiness` |
| .NET backend, EF/SQL | `dotnet-enterprise-engineering`, `dotnet-patterns`, `csharp-testing`, `database-engineering`, `postgres-patterns`, `database-migrations`, agents `dotnet-backend-architect`, `database-reviewer` |
| Next.js / React / TypeScript, portfolio | `nextjs-typescript-engineering`, `frontend-design`, `theme-factory`, `seo`, `accessibility`, agent `typescript-reviewer` |
| **Sheet, checklist or ticket list** (SEO, UAT, QA) | `mak` module `audit-sheet-ledger` and `tools/mak-ledger.py`: every row gets a status and proof |
| Bug, failing test | `bugfix-and-debugging`, `debugging-and-root-cause`, `tdd-workflow` |
| Unfamiliar repo | `repository-onboarding`, agent `code-explorer` |
| **Security** check or "can a hacker get in" | `security-assessment` (review procedure), `security-gate` (Docker scanner: secrets, SAST, SCA, containers, optional local DAST), `api-security-audit`, `devsecops`, agent `security-reviewer` |
| **Works locally, fails on UAT/prod**, new domain, Azure Front Door/CDN, go-live | `deployment-environments-and-edge`, `release-readiness` |
| Performance | `backend-performance`, `seo` (Core Web Vitals), `wp-performance`, agent `performance-reviewer` |
| **QA: smoke test a link or localhost, compare two URLs** (UAT vs prod, old vs new, local vs live) | `qa-smoke-and-compare`, `web-qa` (crawl, a11y, headers, broken links/images, pixel diff), agent `web-qa-tester`; interactive flows on local/staging: `webapp-testing` |
| UI from Figma | `figma-to-component` (needs Figma MCP; sign-in is manual) |
| **SEO** and digital marketing copy | `seo`, `content-engine` (multi-platform drafts), `article-writing`, `brand-voice`, `market-research` |
| **Social posts** | draft with `content-engine`; the user posts by hand or explicitly approves a named action (no social-publishing tool is installed by design) |
| **Video / reels / titles** | `mak` module `video-and-media-production` with `content-engine`, `copywriting`, `brand-voice`. The host-installed video skills (`hyperframes*`, `remotion-to-hyperframes`, `slideshow`, `media-use`, `brag*`) are not reviewed: use one only when the owner names it |
| Photo / graphic design, brand | Figma (via `figma-to-component`/MCP), `frontend-design`, `theme-factory`; no photo-editing skill exists |
| Reports, proposals, decks, book chapters | `doc-coauthoring`, `theme-factory`; Claude's built-in docx/pdf/pptx/xlsx skills when present |
| **Research**, Seerah, lectures | `mak` module `seerah-research-and-dawah` (sources and rules), `research-ops`, `scientific-thinking-literature-review`, `deep-research` (needs search MCPs), `doc-coauthoring`; follow `external-actions` rule: every quote and source cited, nothing invented |
| **Export / trade business** | `customs-trade-compliance` (HS codes, Incoterms; US-centric examples, verify for your countries), `logistics-exception-management`, `inventory-demand-planning`, `market-research` |
| **Duplicate/migrated content** | `cms-content-modeling` (source-to-target map), keep canonical/hreflang intent, flag SEO duplicate risk; migration scripts only against local/staging |
| Automation workflows | design first (triggers, inputs, outputs, failure handling, approvals); Claude `/schedule` and `/loop`, Antigravity `automation` skill; anything that posts, sends or spends needs approval each time |
| Architecture decisions | `principal-architect`, `architecture-decision-records`, `api-design` |
| Context or token problems | `context-budget`, `strategic-compact`, `token-budget-advisor` |
| Checklists/rubrics for a topic | `engineering-rubrics` (loads one reference file on demand) |

## MCP and tools (few on purpose)
Figma (design context; sign-in is manual). `gh` CLI preferred over a GitHub MCP. Context7 and Umbraco Developer MCP need the owner's approval (data leaves the machine / needs a local dev instance, never production). Do not add MCP servers without asking.

## Gates (always)
- Commit, push and deploy as the git rule says: without asking, but {{MAK_ASK_WHERE}} commit, push and pull requests need the owner's yes. No permission questions; work until everything is complete.
- Messages to real people, posts, ads, purchases, new accounts: prepare completely and list as a manual step unless the owner ordered that exact one.
- Never print secrets (report path and key name). Client data stays local. Do not scan or test systems you are not authorized to test.
- Say plainly what was and was not verified.
