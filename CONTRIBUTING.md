# Contributing to mak

Thanks for your interest in improving **mak**! This guide covers repository conventions, how to add or update skills/agents/workflows, and the checks to run before opening a pull request.

## Principles

1. **Smallest correct change:** Keep edits focused and avoid unrelated refactors.
2. **Evidence over claims:** Every behavior change needs automated tests or documented verification output.
3. **Neutral, host-agnostic format:** Author skills, workflows, and agents once in neutral Markdown (`skills/`, `workflows/`, `agents/`). Do not hand-edit generated host files under `~/.claude/` or `~/.gemini/`.
4. **Safety first:** Never commit secrets, personal data, client data, or unreviewed third-party installers. External components must be pinned and reviewed before vendoring.
5. **Git rule:** see `rules/global-git-safety.md`.

## Repository Layout

| Path | What belongs here |
|---|---|
| `skills/<name>/SKILL.md` | Custom reusable skills (keep `SKILL.md` concise; `<= 500` lines, `mak` `<= 200` lines) |
| `workflows/<name>/SKILL.md` | Multi-step orchestration skills that coordinate agents |
| `agents/<name>.md` | Isolated, single-purpose subagent definitions |
| `rules/*.md` | Short, always-on global engineering and safety rules |
| `tools/*.py` | Zero-dependency Python standard-library CLI utilities |
| `tools/tests/test_*.py` | Unit and regression tests |
| `references/<source>/` | Pinned, reviewed third-party components (must include `SOURCE.json`) |
| `docs/` | Architecture, installation, security, sync, ADRs, and guides |

## Adding a Skill, Workflow, or Agent

1. **Check for overlap first:**
   ```bash
   python tools/mak-registry.py route "<your capability>"
   ```
2. **Use lowercase-hyphen naming:** Folder name must match `name:` in YAML frontmatter (e.g., `skills/my-skill/SKILL.md` has `name: my-skill`).
3. **Include clean YAML frontmatter:**
   - `name`: lowercase-hyphen identifier
   - `description`: trigger-style phrasing (`<= 1,024` chars, no XML tags, no tab indentation, no duplicate keys)
4. **Keep `SKILL.md` lean:** Move deep checklists and templates into `references/*.md` inside the skill folder.
5. **Add a `## Gotchas` section** for non-obvious pitfalls.
6. **Rebuild/check the index and capability map** (if applicable):
   ```bash
   python tools/mak-registry.py build
   python tools/mak-registry.py check
   python tools/build-capability-map.py --check
   ```

## Vendoring Third-Party Components

Never run third-party installers or blindly copy skills into `references/`.

1. Inspect license, scripts, network calls, telemetry, and prompt-injection risks.
2. Record the review and pinned commit SHA in `registry/approved-sources.json` and `references/<source>/SOURCE.json`.
3. Use `tools/vendor-external.py` to vendor from a pinned clone.
4. Run `python tools/skill-lint.py --summary` and `python tools/mak-registry.py check`.

## Local Checks Before Opening a PR

Run all of the following from the repository root:

```bash
# Registry & routing tests (standalone runner, 51 checks)
python tools/tests/test_mak_registry.py

# Unit & security regression tests (excluding standalone script)
python -c "import pathlib, unittest, sys; loader = unittest.TestLoader(); suite = unittest.TestSuite(); [suite.addTests(loader.discover('tools/tests', pattern=p.name)) for p in sorted(pathlib.Path('tools/tests').glob('test_*.py')) if p.name != 'test_mak_registry.py']; res = unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(0 if res.wasSuccessful() else 1)"

# Index freshness, duplicates & frontmatter checks
python tools/mak-registry.py check

# Capability map integrity
python tools/build-capability-map.py --check

# Skill lint & injection scan (report-only)
python tools/skill-lint.py --summary
```

If you changed `tools/sync.py`, also preview with:

```bash
python tools/sync.py --dry-run
```

## Pull Request Process

1. Create a feature branch (`feat/<slug>` or `fix/<slug>`).
2. Keep PRs focused and fill out `.github/PULL_REQUEST_TEMPLATE.md`.
3. Report exact test/check results (including any failures or unverified items).
4. Ensure no secrets, machine-specific absolute paths, or client data are included in the diff.
