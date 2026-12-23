# Synchronization

`tools/sync.py` publishes the canonical repository into **Claude Code** and **Google Antigravity** safely and idempotently.

## Usage

```bash
python tools/sync.py --dry-run    # preview changes (default habit)
python tools/sync.py --apply      # apply changes with backups
python tools/sync.py --verify     # SHA-256 drift check (exit 1 on drift)
python tools/sync.py --status     # summary table
```

Optional filters:

- `--host all|claude|antigravity`
- `--only rules,instructions,safety,skills,agents`
- `--remove [--host ...] [--only safety] [--from-backup <dir>]`

## Destinations

- **Claude Code:** `~/.claude/{rules,skills,agents}`, managed block in `~/.claude/CLAUDE.md`, and merged rules/hooks in `~/.claude/settings.json`.
- **Google Antigravity:** `~/.gemini/config/skills`, agent plugin `~/.gemini/config/plugins/ai-engineering-platform`, managed block in `~/.gemini/GEMINI.md`, and merged hooks in `~/.gemini/config/hooks.json`.

## Your own values

Tracked files hold placeholders such as `{{MAK_ROOT}}`. `sync.py` fills them from `local/profile.json` while installing. Files under `local/overlay/skills/<skill>/` are installed together with that skill. Without a profile `--apply` stops and asks for the setup.

## Safety & Ownership Rules

- **Hash-tracked ownership:** `registry/installed-components.json` records the SHA-256 hash, source, and timestamp of every installed file. Only owned, unmodified files are updated; anything else is reported as `CONFLICT` and skipped.
- **No auto-delete:** `sync.py` never deletes files automatically. Pruning removed components is manual.
- **Atomic & idempotent writes:** Files are written via temp file + `os.replace`. Re-running `--apply` with no changes is a no-op.
- **Backup-first replacements:** Every replaced file is copied to `<AI_PLATFORM_BACKUPS>/sync-<timestamp>/` first. Override the default (`.backups`, ignored by git) using the `AI_PLATFORM_BACKUPS` environment variable.

## Rollback

1. Restore the original file from the timestamped `sync-<timestamp>/` directory inside your backup root (`AI_PLATFORM_BACKUPS`).
2. Or remove the platform-owned file and re-run `python tools/sync.py --verify` (which will report it missing).
3. For safety hooks specifically, you can also run `python tools/sync.py --remove --only safety`.
