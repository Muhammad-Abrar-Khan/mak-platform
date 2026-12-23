# /mak: current status (2026-12-22)

Labels: IMPLEMENTED (code exists) · TESTED (automated test ran) · VERIFIED (observed in the real environment) · UNVERIFIED · NOT IMPLEMENTED.

## What /mak is
A skill (`skills/mak/`) that tells the model to turn the request into a numbered list, read the project, ask the router, load at most 3 skills plus the matching modules, do the work, prove it, get an independent review and report. The deterministic parts are the Python tools below. Everything else is instruction text, not enforcement.

| Part | Status |
|---|---|
| `tools/mak-registry.py` `build` / `route` / `route --file` / `check` / `project` | IMPLEMENTED, TESTED |
| `skills/mak` with 15 modules | IMPLEMENTED; installed in Claude Code and Antigravity by `tools/sync.py` |
| `tools/mak-ledger.py`: every row of a sheet or ticket list gets a status and proof | IMPLEMENTED, TESTED |
| `tools/mak-project-report.py`: required checks per page type, `PASS` only with a command, file or URL | IMPLEMENTED, TESTED |
| `tools/mak-everywhere.py`: the same entry rule for Codex, Copilot, Cline, Continue, Rovo Dev | IMPLEMENTED, TESTED; how well each tool obeys it is UNVERIFIED |
| `tools/git-hooks/no-ai-attribution.sh`: removes AI co-author lines from commit messages | IMPLEMENTED, TESTED; active only after it is added to the global git config |
| Live run of `/mak` in Antigravity | UNVERIFIED |
| Automatic installation of external skills | NOT IMPLEMENTED, by design |
| Permission enforcement | host settings and `tools/git-safety-gate.py`; partial safeguards, see `docs/security-model.md` |

## What the router prints
| Output | Exit | Meaning |
|---|---|---|
| `CONFIDENT` | 0 | load these skills (at most 3) and the modules below them |
| `proceed with module` | 3 | no single skill fits, but a module does. Work with it; this is not a gap |
| module menu | 3 | no keyword matched: choose by meaning |
| `GAP: ...` | 0 or 3 | no skill covers this platform (React Native/Expo, Flutter, app stores, Shopify, WooCommerce, 3D scenes, other CMSs). Printed beside a match when only a part is not covered |
| `ERROR` | 2 | empty request, or Hindi/Urdu letters: restate it in English as a numbered list |

`other modules, if the MEANING fits one better` is always printed, because the router compares words and not meaning.

How a skill becomes `CONFIDENT`: a curated phrase from `router/aliases.json`, a distinctive word of its name, or enough of the task's words (2 words and half of them, or 3 words and a third). Everyday words never count. Host-installed skills that nobody reviewed are `UNTRUSTED` and never recommended; when the task names one, the router only says so.

## How good is it? (measured on 2026-12-22)
`tests/routing_unseen.json` holds 70 requests in English, Roman Urdu and a mix. An independent agent wrote them without seeing the vocabulary. First run, nothing tuned afterwards:

| | Old router | New router, keywords only | Small model choosing from the new router's output |
|---|---|---|---|
| right module | 2/34 | 20/34 | 34/34 |
| right skill in the top 3 | 9/12 | 8/12 | 11/12 |
| platform gap announced | 0/6 | 5/6 | 5/6 |
| no module for everyday questions | 17/18 | 15/18 | 18/18 |
| first `CONFIDENT` skill is wrong | 17/29 | 3/15 | not measured |

- One run with one small model; treat the last column as an indication.
- Lists that the vocabulary was written with: tuning 20/20, modules 25/25. The owner's hold-out: 18/20 in the top 3. It is a smoke test and must never be tuned against.
- When the unseen list has been used for tuning it proves nothing any more: have a new one written.

## Changing the vocabulary
Edit `router/aliases.json`: `term_synonyms`, `known_gaps`, `mak_modules` (`menu`, `trigger_phrases`, `strong_keywords`, `keywords`, `negative_terms`, `delegated_skills`). Then run `python tools/mak-registry.py build` and the tests. `route` refreshes `registry/skill-index.json` by itself when a skill file changed.

## Installing
```bash
python tools/sync.py --dry-run --only skills
python tools/sync.py --apply --only skills
python tools/sync.py --verify
python tools/mak-everywhere.py --status      # then --apply; --remove takes it out again
```
Without `--only`, `--apply` also rewrites host settings and hooks. Read the dry run first.

## Tests
```bash
python tools/tests/test_mak_registry.py          # router and index
python tests/test_routing_eval.py                # tuning lists and hold-out
python tools/tests/test_mak_routing_unseen.py    # unseen list, gaps, untrusted skills, other scripts, lists
python tools/tests/test_mak_phase_b.py           # modules
python tools/tests/test_mak_ledger.py
python tools/tests/test_mak_project_report.py
python tools/tests/test_mak_everywhere.py
python tools/tests/test_git_hooks.py
```
