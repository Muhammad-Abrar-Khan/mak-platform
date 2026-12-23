---
name: qa-smoke-and-compare
description: >-
  End-to-end QA workflow when the user provides a website link or localhost address and asks to smoke test, check everything, verify a deployment or migration, or compare two URLs (UAT vs production, old vs new, local vs live). Runs the web-qa tool, triages findings, investigates failures, proposes fixes and re-verifies. Never deploys, commits or pushes.
---

# QA: smoke and compare

1. **Inputs:** URL (or two URLs) and what "done" means. Ask only if missing: is it localhost, staging or production; any pages that must be covered (`--paths`); any dynamic parts to ignore (`--ignore-selector`); staging access method (never passwords in commands).
2. **Smoke:** run `web-qa` smoke with `--check-links --sitemap` and sensible `--max-pages` (small for client production). Collect `report.md`.
3. **Compare (if two URLs):** run `web-qa` compare with the same viewports; confirm environment noise is excluded.
4. **Triage:** group findings: broken (4xx/5xx, console errors, broken images/links), SEO (title, description, canonical, h1, hreflang, robots), accessibility (axe), security headers and cookies, performance (load time), visual diffs. Rank by user impact.
5. **Investigate high findings:** reproduce on the page; for interactive flows on local/staging use `webapp-testing` (login, forms, search, checkout) and log the steps; check `deployment-environments-and-edge` when the difference is environment-related (host, proxy, CORS, CSP, cookies).
6. **Fix plan:** minimal repo changes via the matching domain skill; independent review for non-trivial changes (`web-qa-tester` for verification, `a11y-architect` for accessibility, `security-reviewer` for headers/cookies).
7. **Re-verify:** rerun the same commands; report before/after counts and anything still open or not covered (authenticated areas, JS flows, load, penetration testing).
8. **Hand over:** short summary, report paths, what the user should look at manually. No deploy, no commit, no push.
