# Architecture

**mak** is structured into 8 clear layers so rules, skills, agents, and deterministic safety checks stay maintainable and host-agnostic:

| Layer | Purpose | Location |
|---|---|---|
| **A. Global core** | Short, always-on policy rules and managed `CLAUDE.md` / `GEMINI.md` instruction blocks | `rules/`, `hosts/` |
| **B. Project context** | Each project's own instructions & optional local onboarding (`onboard-project.py`) | Target repo + `templates/` |
| **C. Skills** | Reusable domain instructions loaded on demand via description matching or `/mak` | `skills/`, `references/*/skills/` |
| **D. Agents** | Isolated, single-purpose subagents with scoped responsibilities | `agents/`, `references/*/agents/` |
| **E. Workflows** | Multi-step skills that orchestrate exploration, planning, review, and verification | `workflows/` |
| **F. Routing & registry** | Deterministic BM25 + rerank router, SHA-256 index, and CMS/framework fingerprinting | `tools/mak-registry.py`, `router/`, `registry/` |
| **G. Deterministic gates** | Permission rules, `PreToolUse` safety gate, secret scan, outbound policy gate, CI | `tools/git-safety-gate.py`, `tools/mak_secretscan.py`, `tools/outbound-gate.py`, `tools/policy-check.py` |
| **H. Knowledge & decisions** | Reference rubrics, `/mak` playbooks, capability map, and ADRs | `skills/engineering-rubrics/`, `skills/mak/references/`, `docs/adr/`, `docs/CAPABILITY-MAP.md` |

## Design Principles

- **Single source of truth:** This repository is canonical; host configs (`~/.claude/`, `~/.gemini/`) receive hash-tracked generated copies via `tools/sync.py`.
- **Zero-dependency core:** Core CLI tooling uses only the Python standard library.
- **Untrusted external code:** Third-party components are vendored only after review, pinned by commit SHA, and tracked in `registry/approved-sources.json` and `SOURCE.json`. External installers are never executed by the platform.
- **Verify with evidence:** Separate `INSTALLED`, `CONFIGURED`, `TESTED`, and `VERIFIED` states—never assume something works because a file exists.

## Current Inventory

Verified via repository files and `tools/mak-registry.py check`:

- **18 core skills** (`skills/`)
- **7 workflow skills** (`workflows/`)
- **13 custom agents** (`agents/`)
- **7 global rules** (`rules/`)
- **Vendored external references** (`references/`): ECC (`v2.2.3`, MIT), Anthropic Skills (Apache-2.0), Security-Gate-Skill (MIT), plus additional tracked reference packs (**99 core items indexed** in total)
- **Capability map:** 164 specializations across 15 domains — 56 covered, 65 partial, 43 gaps (**54% weighted**). See [`CAPABILITY-MAP.md`](CAPABILITY-MAP.md) and [`mak/README.md`](mak/README.md).
