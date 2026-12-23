# Skill Lint Report (Report-Only)

- Skills checked: **82**
- Errors: **0** | Failures: **3** | Warnings: **105**
- Gotchas ranking source: `static_proxy (work-router refs; no telemetry yet)`

## Issue Counts by Code
| Code | Count |
|---|---|
| `missing_gotchas` | 80 |
| `desc_not_trigger_style` | 13 |
| `injection:credential_path_ref` | 9 |
| `lines_near_limit` | 3 |
| `lines_over_limit` | 2 |
| `injection:prompt_injection` | 1 |

## Top 10 Refactor Candidates
| Skill | Path | Lines | Fails | Warns | Codes |
|---|---|---:|---:|---:|---|
| `backend-patterns` | `references/ecc/skills/backend-patterns/SKILL.md` | 562 | 1 | 2 | injection:credential_path_ref, lines_over_limit, missing_gotchas |
| `api-design` | `references/ecc/skills/api-design/SKILL.md` | 524 | 1 | 1 | lines_over_limit, missing_gotchas |
| `market-research` | `references/ecc/skills/market-research/SKILL.md` | 87 | 1 | 1 | injection:prompt_injection, missing_gotchas |
| `seo-audit` | `references/marketingskills/skills/seo-audit/SKILL.md` | 497 | 0 | 2 | lines_near_limit, missing_gotchas |
| `copy-editing` | `references/marketingskills/skills/copy-editing/SKILL.md` | 491 | 0 | 2 | lines_near_limit, missing_gotchas |
| `database-migrations` | `references/ecc/skills/database-migrations/SKILL.md` | 430 | 0 | 2 | lines_near_limit, missing_gotchas |
| `copywriting` | `references/marketingskills/skills/copywriting/SKILL.md` | 343 | 0 | 1 | missing_gotchas |
| `emails` | `references/marketingskills/skills/emails/SKILL.md` | 342 | 0 | 1 | missing_gotchas |
| `e2e-testing` | `references/ecc/skills/e2e-testing/SKILL.md` | 327 | 0 | 8 | injection:credential_path_ref, missing_gotchas |
| `csharp-testing` | `references/ecc/skills/csharp-testing/SKILL.md` | 322 | 0 | 1 | missing_gotchas |

## Top 15 Most-Used Skills Missing `## Gotchas`
| # | Skill | Provenance | Usage Score |
|---:|---|---|---:|
| 1 | `figma-to-component` | `core` | 3 |
| 2 | `content-engine` | `third_party` | 3 |
| 3 | `theme-factory` | `third_party` | 3 |
| 4 | `deployment-environments-and-edge` | `core` | 2 |
| 5 | `cms-content-modeling` | `core` | 2 |
| 6 | `release-readiness` | `core` | 2 |
| 7 | `wp-performance` | `third_party` | 2 |
| 8 | `brand-voice` | `third_party` | 2 |
| 9 | `market-research` | `third_party` | 2 |
| 10 | `frontend-design` | `third_party` | 2 |
| 11 | `umbraco-delivery-conventions` | `core` | 1 |
| 12 | `web-qa` | `core` | 1 |
| 13 | `sitecore-helix-unicorn` | `core` | 1 |
| 14 | `dotnet-enterprise-engineering` | `core` | 1 |
| 15 | `api-security-audit` | `core` | 1 |

## Hard Failures & Errors
- **[FAIL]** `references/ecc/skills/api-design/SKILL.md` — `lines_over_limit`: 524 lines (>500)
- **[FAIL]** `references/ecc/skills/backend-patterns/SKILL.md` — `lines_over_limit`: 562 lines (>500)
- **[FAIL]** `references/ecc/skills/market-research/SKILL.md` — `injection:prompt_injection`: line 33: prompt-injection directive pattern
