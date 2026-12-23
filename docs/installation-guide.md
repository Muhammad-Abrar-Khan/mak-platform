# Installation Guide

> The short way is in the [README](../README.md#start-in-5-minutes). This page has the details.

This guide walks a new user through installing **mak** into **Claude Code** and/or **Google Antigravity** safely.

## Prerequisites

- **Python 3.12+** (core tooling uses the standard library only—no `pip install` needed)
- **Git**
- **Claude Code** (`~/.claude/`) and/or **Google Antigravity** (`~/.gemini/`)
- *(Optional)* **Docker Desktop** for containerized scanners used by `security-gate`
- *(Optional)* **Node.js 18+** for `tools/webqa`

## Step-by-Step Setup

### 1. Clone the repository

```bash
git clone https://github.com/Muhammad-Abrar-Khan/mak-platform.git
cd mak-platform
```

### 2. Answer the setup questions

Open the folder in your AI tool and write **"set up mak"**: it reads `AGENTS.md` and asks you in the chat. Or run the interview yourself:

```bash
python tools/mak-setup.py
```

It asks for your name, reply language, technologies, kind of work, where the AI must ask before commit and push, three folders (notes, shared project files, temporary files) and words that must never be published. Enter keeps the default. The answers are saved in `local/profile.json`; git ignores `local/`, and nothing is sent anywhere. Until the setup is done, `sync.py --apply` refuses to run and the safety gate asks before every commit and push.

### 3. Run read-only checks

Verify the registry index, capability map, and local environment without modifying anything:

```bash
python tools/mak-registry.py check
python tools/build-capability-map.py --check
```

### 4. Choose a backup location (recommended on macOS/Linux)

`tools/sync.py` backs up every file it replaces. The default is `.backups` inside the repository, ignored by git. Override it anytime with `AI_PLATFORM_BACKUPS`:

```bash
# macOS / Linux
export AI_PLATFORM_BACKUPS="$HOME/.ai-platform-backups"

# Windows PowerShell
$env:AI_PLATFORM_BACKUPS = "$env:USERPROFILE\.ai-platform-backups"
```

### 5. Back up existing host configs

Pass `--out` explicitly on macOS/Linux (otherwise `backup-config.py` defaults to `.backups`):

```bash
# macOS / Linux
python tools/backup-config.py --out "$AI_PLATFORM_BACKUPS"

# Windows PowerShell
python tools/backup-config.py --out $env:AI_PLATFORM_BACKUPS
```

### 6. Preview sync changes (dry run)

Always inspect what would be created, updated, merged, or flagged as a conflict before applying:

```bash
python tools/sync.py --dry-run
```

You can scope to a single host or subset of components:

```bash
python tools/sync.py --dry-run --host claude --only rules,instructions,skills,agents
python tools/sync.py --dry-run --host antigravity --only skills
```

### 7. Apply and verify

Once you have reviewed the dry-run output:

```bash
python tools/sync.py --apply
python tools/sync.py --verify
python tools/verify-installation.py
```

> **Important:** Review any merge diffs for `settings.json` (Claude Code) or `hooks.json` (Antigravity) before running an unscoped `--apply`.

### 8. Optional tools

- **Local CLI security tools:** `python tools/install-security-tools.py --apply` installs `semgrep` and `pre-commit` into isolated Python venvs (`~/.ai-platform/venvs`) and downloads the `gitleaks` release archive to `~/.local/bin`. (Containerized scanners for `security-gate` use Docker separately.)
- **External vendored components:** `python tools/vendor-external.py` re-vendors from pinned clones placed under `references/_candidates/<name>` (always review license, scripts, and diffs before applying).
- **MCP servers:** Authenticate any MCP servers you choose to enable manually via your host UI/CLI (e.g., `/mcp`). Do not commit credentials.

## Uninstall / Rollback

- To revert a specific replaced file, restore it from your timestamped `sync-<time>` backup directory under `AI_PLATFORM_BACKUPS`.
- To remove platform-managed safety hooks cleanly:
  ```bash
  python tools/sync.py --remove --only safety
  ```
- See [`synchronization.md`](synchronization.md) for ownership tracking and conflict rules.

## Troubleshooting

- **`SETUP NEEDED`:** `local/profile.json` is missing. Run `python tools/mak-setup.py`.
- **`CONFLICT` reported by `sync.py`:** A destination file exists and does not match the recorded hash (it was created or edited outside this platform). `sync.py` skips it on purpose so your changes are never overwritten. Diff the file, reconcile manually, or remove it before re-running.
- **Python not found in hooks:** Ensure `python` is on your `PATH`. See [`security-model.md`](security-model.md) for hook failure modes.
- **Tests fail on `test_mak_registry.py` under `unittest discover`:** `tools/tests/test_mak_registry.py` is a standalone script; run `python tools/tests/test_mak_registry.py` directly.
