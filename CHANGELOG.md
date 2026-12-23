# Changelog

All notable changes to **mak** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) where applicable.

## [Unreleased]

### Added
- README as a complete guide: start, what to write, daily use, changes, update, removal, problems.
- Own `doc-coauthoring` skill instead of the vendored one, which has no licence file. The roadmap.sh checklists are links now; own copies stay in `local/`.
- Setup for a new user: `tools/mak-setup.py` asks nine questions (in the terminal, or an AI tool asks them through `AGENTS.md`). Answers, private notes and findings about real projects live in `local/`, which git ignores. Tracked files hold placeholders that `sync.py` fills.
- `tools/mak-share.py`: finds private words, folders and secrets in the files or the whole history, and makes a branch without the private history. It never pushes.
- The gate reads where to ask from the profile; without a readable profile it asks everywhere.
- `tools/mak-project.py`: one shared Markdown file per project for all AI tools (flow, now, next, planned, log), and work folders that are removed after use. Hand-written text in the file is kept.
- OpenCode gets the /mak entry rule. Rules for short replies and few, English-only comments.
- **Owner policy:** outside the office folder work ends with a commit; push, pull request, merge and deploy wait for the owner's word. Deleting for good needs one list and one yes.
- `storage-audit.py` never lists Claude's memory, counts new files and folders as new even when their dates are old, and keeps what it cannot read.
- `/mak` starts by itself: `tools/mak-prompt-hook.py` (UserPromptSubmit hook, installed by `tools/sync.py`). Two new Claude sessions that never mentioned it followed it.
- The gate asks only when a commit, push or pull request really runs in the office folder; text that only mentions one no longer asks. Secret files stay blocked without a question, also inside pipes and here-documents. Two independent reviews; the fixes after the second one are covered by tests, not by a third review.
- Router: `route --file` for lists of asks, explicit `GAP` lines for platforms no skill covers, "proceed with module" when a module loads without a core skill, a module menu when nothing matches, and an "other modules" line on every answer. Requests in Hindi or Urdu letters get "restate it in English" instead of a false gap.
- `tools/mak-ledger.py` (every row of a sheet or ticket list gets a status and proof), `tools/mak-project-report.py` (required checks per page type; `PASS` needs a command, file or URL), `tools/mak-everywhere.py` (the /mak entry rule for Codex, Copilot, Cline, Continue and Rovo Dev), `tools/git-hooks/no-ai-attribution.sh`.
- **Owner policy 2026-12-23:** the gate asks only for commit, push and pull requests inside the office folder; nothing else asks anywhere. The `permissions.ask` rules were retired. Secret files stay silently blocked.
- Fixes after three independent reviews: evidence rule, ledger (headings, same names, formulas, dates, parallel updates, own columns), commit hook (human names), other-tools installer, `webqa --urls` with full JSON-LD, `crop-check.js`.
- `mak-image-audit.py` finds edited product photos (rubbed-out buttons, logos, leftover lines), writes close-up sheets and no longer needs OpenCV.
- Modules `audit-sheet-ledger`, `seerah-research-and-dawah` and a rewritten `website-workflow`.
- `tests/routing_unseen.json`: 70 requests in English and Roman Urdu written without sight of the vocabulary, with the first-run scores.
- Revamped root `README.md` with architecture diagram, quick-start guide, component inventory, everyday CLI reference, testing guide, and adaptation instructions for external users.
- Added GitHub community & quality standards: `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `CHANGELOG.md`, PR template, issue templates, and GitHub Actions CI workflow (`.github/workflows/ci.yml`).

### Changed
- A skill is `CONFIDENT` only with real evidence (a curated phrase, a distinctive name word, or enough of the task's words). On the unseen list the first confident skill is now wrong in 3 of 15 cases instead of 17 of 29.
- Host-installed skills that nobody reviewed (HyperFrames family and similar) are never recommended and no longer count as `COVERED` in the capability map.
- Expanded `docs/installation-guide.md` and `docs/synchronization.md` with clearer cross-platform steps and rollback instructions.

### Fixed
- `test_git_safety_gate_v2.py` no longer assumes a Windows drive letter on other systems.
- `test_seo_crawl_guards_and_missing_deps` no longer depends on working DNS: a failed lookup was reported as `ERROR`.
- ECC count in the README and the adoption register (26 skills, 4 agents).

## [0.1.0] - 2026-12-15

### Added
- `/mak` v2 universal task orchestrator skill (`skills/mak/`) and modular reference playbooks.
- Deterministic two-stage BM25 + rerank router (`tools/mak-registry.py`) with index freshness checks, confidence thresholds, and CMS/framework project fingerprinting.
- Defense-in-depth safety tooling: `tools/git-safety-gate.py`, `tools/mak_secretscan.py`, `tools/outbound-gate.py`, `tools/policy-check.py`, `tools/mak-approve.py`.
- Skill quality & lifecycle tools: `tools/skill-lint.py`, `tools/skill-telemetry.py`, `tools/skill-evolve.py`.
- Safe host synchronization (`tools/sync.py`) for Claude Code and Google Antigravity with SHA-256 ownership tracking, atomic writes, and backup-first updates.
- Capability map generator (`tools/build-capability-map.py`) tracking 164 specializations across 15 domains.
- Core library of 17 custom skills, 7 workflows, 13 custom agents, 7 global rules, and pinned third-party vendored references.
- Comprehensive unit, routing, and security regression test suite under `tools/tests/`.
