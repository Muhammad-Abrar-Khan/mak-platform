---
name: feature-delivery
description: >-
  End-to-end workflow for delivering a non-trivial feature: requirements, repository exploration, architecture, tests, implementation, independent review and verification. Invoke when asked to build or extend a feature, endpoint or module. Follows the owner's git rule.
---

# Feature Delivery

0. **Triage:** if the change is one file and obvious, just do it; skip this workflow.
1. **Requirements:** restate goal and acceptance criteria; list assumptions; ask about gaps.
2. **Explore** (agent `code-explorer`, read-only): layout, conventions, versions, build/test commands. Reuse `docs/ai/` repository map if present.
3. **Architecture/plan** (`planner`; `principal-architect` only for cross-cutting decisions): steps, files, tests, risks.
4. **Tests first** (`qa-tdd-engineer`, skill `tdd-workflow`).
5. **Implement** with the domain agent (`dotnet-backend-architect`, `umbraco-specialist`, `sitecore-specialist`) or directly.
6. **Independent review** by agents that did not write the code: `csharp-reviewer` or `typescript-reviewer`; `security-reviewer` if auth/data/API/config changed; `database-reviewer` if data access changed; `performance-reviewer` if latency matters.
7. **Verify:** build, tests, analyzers. Report results verbatim; fix verified defects and re-review.
8. **Handover:** summary, files changed, how verified, known limits. Commit, push and deploy as the git rule says: without asking, but {{MAK_ASK_WHERE}} commit, push and pull requests need the owner's yes.
