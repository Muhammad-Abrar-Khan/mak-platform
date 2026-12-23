# mak: instructions for an AI tool that opens this folder

If `local/profile.json` is missing, this copy is not set up yet. Do this first, before any other work here:

1. Run `python tools/mak-setup.py --questions` (use `python3` where `python` does not exist).
2. Ask the owner these questions in the chat, in the language they write. Show the default of each one and let them skip any. Do not guess answers and do not search the computer for them.
3. Save: `python tools/mak-setup.py --set key=value key="value with spaces" ...`
4. Run `python tools/sync.py --dry-run`, tell the owner in a few lines what would change in Claude Code and Antigravity, and wait for a yes. Then run it with `--apply`. For Codex, Copilot, Cline, Continue, OpenCode and Rovo Dev: `python tools/mak-everywhere.py --status`, then `--apply`.
5. Tell the owner to open a new session in one of their projects and write a task.

## Rules for work in this folder
- Private facts (names of clients, folders of this machine, findings about real projects) belong in `local/`, which git ignores. Tracked files use placeholders such as `{{MAK_ROOT}}`; the list is in `tools/mak_local.py`.
- Notes that a skill needs only on this machine go to `local/overlay/skills/<skill>/...`; `tools/sync.py` installs them with the skill.
- Before a commit: `git add` the files, then `python tools/mak-share.py check`, and the tests in `tools/tests/`.
- To publish: `python tools/mak-share.py snapshot <branch>`. Never push a branch to a public repository when `check --history <branch>` finds something.
