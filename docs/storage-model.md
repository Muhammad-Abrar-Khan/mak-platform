# Storage model (C: drive and AI tools)

Run `python tools/storage-audit.py` for a current, measured report in `reports/storage/`. Cleanup is explicit and reversible-by-regeneration:

```
python tools/storage-audit.py --list
python tools/storage-audit.py --clean temp,npm-cache,pip-cache --older-than 14          # dry run
python tools/storage-audit.py --clean temp,npm-cache,pip-cache --older-than 14 --apply  # deletes (allowlisted paths only)
```

| Risk class | Meaning | Examples |
|---|---|---|
| SAFE | regenerates, nothing lost | temp, npm/pip cache, VS Code caches, HyperFrames cache |
| REDOWNLOAD | large, fetched again on demand | Playwright browsers, Codex runtimes, Whisper models, Antigravity browser model |
| HISTORY | your conversations/work history | Claude transcripts, Antigravity conversations/brain |
| KEEP | logins/config: never auto-cleaned | Antigravity browser profile `Default`, VS Code `User` |

Moving growth to another drive (each is a setting change you decide): `npm config set cache E:\cache\npm`; env `PIP_CACHE_DIR=E:\cache\pip`; env `PLAYWRIGHT_BROWSERS_PATH=E:\cache\pw`; user env `TEMP`/`TMP` to `E:\Temp` (affects all apps, reboot); Docker Desktop > Settings > Resources > Advanced > Disk image location; Claude Code `cleanupPeriodDays` in settings.json makes Claude prune old transcripts itself. For tools without a setting, a directory junction (`mklink /J`) after moving the folder works but test the tool first.
HyperFrames outputs live in your project folders; its tool cache is `~/.cache/hyperframes`.
