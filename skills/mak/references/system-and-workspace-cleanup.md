---
name: system-and-workspace-cleanup
description: >-
  Reusable read-only-first Windows developer-machine cache/bloat audit and workspace-hygiene workflow for /mak. Use when auditing disk space, cleaning dev/AI caches, checking stale folders or duplicate repo copies, or generating safe PowerShell cleanup commands without touching critical configs or active repos.
---

Load when: the user asks to free disk space, clean dev/AI caches (`.nuget`, `.cache`, `.gemini`, `.codex`, `.claude`, `.rembg`, `.docker`, etc.), check repo bloat, or audit workspace clutter on Windows.

# System & Workspace Cleanup (Read-Only First)

**Hard rule:** audit first, then delete only what the owner agreed to. Never run or recommend third-party "PC cleaner" apps.

## 0. Tool
1. `python "{{MAK_ROOT}}/tools/storage-audit.py"` measures caches and AI-tool data (Claude, Codex, Antigravity, npm, pip, VS Code, Docker). `--list` shows the ids.
2. `--clean <ids> --older-than 3` is a dry run. Read its list. Add `--apply` after the owner's yes; each run writes a log.
3. `HISTORY` ids are conversations: first put what matters into the project file (`mak-project.py log`), use `--older-than 30` or more, and name them in the question.
4. Ask once, with one list: item, size, what is lost. One yes covers exactly that list.
5. **Recycle Bin:** list it by size first. Emptying it is its own yes, because it can hold the only copy of something. Name recordings, chats, client folders and anything called private.
6. Measure free space before and after and report both. Docker's disk file does not shrink by itself after a prune.
7. Slow laptop: also check startup apps, free memory and several AI tools open together. Disable, do not uninstall.

## 1. Hard-Protected `KEEP` List (Never Delete or Read Values)
- Credentials & identity: `~\.ssh`, `~\.gitconfig`, `~\.claude.json*`, `~\.env*`, `*.pem`, `*.key`, token/credential stores.
- Active work & safety: all active Git repos, `{{MAK_ROOT}}`, its `.backups` folder (rollback snapshots), `~\.docker` (when using `security-gate`), active Python venvs (`~\.venvs`, `~\.ai-platform\venvs`), and host-managed skill mirrors (`tools/sync.py` owns them).
- Never print secrets, token values, or client/employer repo paths inside cleanup reports.

## 2. Read-Only Audit Workflow
1. Measure **size, file count, error count, and last-write date** without following symlinks (`os.lstat` / `followlinks=False`). Record `ACCESS_DENIED` honestly — never treat unreadable paths as `0` bytes.
2. Drill one level down on any folder `> 20–50 MB` so large caches inside active homes (e.g., browser profiles, runtime caches, `.tmp`) are separated from active configs/history.
3. Classify every entry into one of 3 buckets:
   - **`SAFE-TO-DELETE`:** empty folders (0 files, stale) or strictly re-downloadable caches/temp dirs with no user history or offline dependency (e.g., unused model weights, `.tmp` dirs when app is closed).
   - **`REVIEW`:** large caches/profiles that may hold offline feeds, saved crawl DBs, login sessions, or conversation history (e.g., `.nuget\packages`, browser profiles, IDE snapshots, `~\.claude\projects`, old `ScreamingFrog` DBs).
   - **`KEEP`:** anything in Section 1 or actively modified/required.
4. Check `Get-PSDrive C | Select-Object Used,Free` guidance so the owner can measure before/after.
5. For paths the tool does not know, output exact PowerShell commands using `-LiteralPath` (never wildcards against `%USERPROFILE%`), split clearly into **100% Safe Cache Cleanup** vs **Review Before Deleting** (commented out by default so blind pasting cannot erase history/offline caches).

## 3. Workspace Hygiene Rules (Every Repo)
- **Zero duplicate sibling folders:** NEVER create `*-old`, `*-v2`, `*-backup`, `*-ticket`, `*-verify-*`, or dated copies beside a repository. Isolate changes **only** via Git branches (`feat/<slug>`, `fix/<ticket>`, subject to git approval rules) or in-place edits.
- **No stray scratch files:** temporary scripts/data belong in the folder printed by `mak-project.py scratch <cwd>` and are removed with `finish`.
- **Legacy loose root artifacts:** archive outside repos into a dedicated local backup folder (never commit inventories of personal/employer repos or local paths to Git).
- **Close apps first:** note which running app (Antigravity, Codex, Claude, Docker, Screaming Frog) must be closed before clearing its cache/profile.

## 4. Reporting Template
`Path | Size | Files | Last Write | Category (SAFE-TO-DELETE / REVIEW / KEEP) | Rationale | Owner Action`.
Always end with **"Manual Steps Needed From You"** listing: apps to close, offline/private feed checks (e.g., Sitecore NuGet feeds), venv checks before pruning, and exact commands.

## Gotchas
- Never delete `C:\Users\<user>\.claude\skills\mak` or `.gemini\config\skills\mak` manually — `tools/sync.py` tracks those mirrors in `registry/installed-components.json`.
- Running `dotnet nuget locals all --clear` wipes offline/private-feed packages; prefer `http-cache --clear` first when unsure whether private client feeds are reachable.
- Windows `Remove-Item -Recurse` fails silently or hits long-path errors if apps lock files; close processes first and check `-ErrorAction` output.
