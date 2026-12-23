#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak-everywhere: switch /mak on in the other AI tools on this machine.

Claude Code and Antigravity are served by tools/sync.py. This tool covers the ones that only read a
global instruction file: Codex, Copilot (VS Code and CLI), Cline, Continue, OpenCode and Rovo Dev.

  python tools/mak-everywhere.py --status     # writes nothing
  python tools/mak-everywhere.py --apply      # add or update the managed block, only for tools that are present
  python tools/mak-everywhere.py --remove     # take the block out again

Only the text between the two markers is ever changed. A file that belongs to someone else, or has
broken markers, is reported as CONFLICT and left alone.
Exit codes: 0 = every tool that is present is in sync, 1 = something is missing or old, 2 = a conflict or an error.

Limit: these tools have no safety gate. The block is an instruction, not enforcement.
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mak_local  # noqa: E402

HOME = Path(os.environ.get("USERPROFILE") or Path.home())
BEGIN = "<!-- BEGIN MAK (managed by tools/mak-everywhere.py) -->"
END = "<!-- END MAK -->"

# name, folder that shows the tool is present, instruction file, front matter (only for files that are ours alone)
TARGETS = [
    ("Codex", ".codex", ".codex/AGENTS.md", None),
    ("Copilot in VS Code", ".copilot", ".copilot/instructions/mak.instructions.md", "---\napplyTo: '**'\n---\n"),
    ("Copilot CLI", ".copilot", ".copilot/copilot-instructions.md", None),
    ("Cline", ".cline", ".cline/rules/mak.md", ""),
    ("Continue", ".continue", ".continue/rules/mak.md", "---\nname: mak\nalwaysApply: true\n---\n"),
    ("OpenCode", ".config/opencode", ".config/opencode/AGENTS.md", None),
    ("Rovo Dev", ".rovodev", ".rovodev/AGENTS.md", None),
]

TEXT = """# How to work on this machine (/mak)

Owner: {{MAK_OWNER}}. Reply language: {{MAK_LANGUAGES}}.

1. /mak is always on. For every non-trivial request in any folder, first read `{{MAK_ROOT}}/skills/mak/SKILL.md` and follow it, even when nobody typed `/mak`. Leave it out only for one-line questions or when the owner writes `no-mak`.
2. Find the right skill with these commands, then read the files they name (paths are relative to `{{MAK_ROOT}}`):
   - `python "{{MAK_ROOT}}/tools/mak-registry.py" project "<current folder>"`
   - `python "{{MAK_ROOT}}/tools/mak-registry.py" route "<the task in English>"`
3. Do not ask for permission: decide, keep going until everything is complete, then report. The one exception: {{MAK_ASK_WHERE}}, ask before commit, push or a pull request. Elsewhere commit when the work is complete, with green tests and no secrets; push, pull request, merge and deploy only when the owner says so. Before anything is deleted for good that this task did not create: show one complete list and wait for one yes. Messages, posts, purchases and new accounts: prepare them and list them. Never destroy changes you did not make.
4. Commit messages, pull requests and code comments carry no tool names and no co-author lines. The author is the one git selects for the folder; do not change it.
5. Never open or print secrets (env files, keys, tokens, connection strings). Client code and data stay on this machine.
6. Work in the existing folder: no copies, no "-v2" or "-backup" folders, no stray temp files beside a project. Working files go to the folder printed by `python "{{MAK_ROOT}}/tools/mak-project.py" scratch "<current folder>"`; run `finish <that folder>` when done.
7. All AI tools share one file per project. Before the work: `python "{{MAK_ROOT}}/tools/mak-project.py" show "<current folder>"` and go on from its last entry. After it: `log` with `--tool`, `--done`, `--next` and `--plan`.
8. Few comments in code, English only, never Urdu or Roman Urdu.
9. Reply short and easy to scan: done, problem and fix, what is left. Say PASS or "done" only with proof (a command and its result, a file or a URL), otherwise CAN'T VERIFY. End with "Manual Steps Needed From You".

This tool has no safety gate, so rule 3 holds only if you follow it.
"""


def block():
    return f"{BEGIN}\n{mak_local.render(TEXT)}{END}\n"


def plan(home, target, remove=False):
    """Return (state, path, new_text). new_text is None when nothing has to be written; '' means delete our own file."""
    name, folder, rel, front = target
    path = home / rel
    if not (home / folder).is_dir():
        return "NOT INSTALLED", path, None
    old = ""
    if path.exists():
        path = path.resolve()  # follow a link instead of replacing it
        try:
            old = path.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as e:
            return f"CONFLICT (cannot read it as UTF-8 text: {type(e).__name__})", path, None
    begins, ends = old.count(BEGIN), old.count(END)
    if (begins, ends) not in ((0, 0), (1, 1)) or (begins and old.index(BEGIN) > old.index(END)):
        return "CONFLICT (broken markers)", path, None
    if front is not None and not begins and old.strip("\ufeff \t\r\n"):
        return "CONFLICT (the file exists and is not ours)", path, None

    eol = "\r\n" if "\r\n" in old else "\n"
    if begins:  # everything outside the markers stays exactly as it is, line endings included
        head, rest = old.split(BEGIN, 1)
        tail = rest.split(END, 1)[1]
        tail = tail[2:] if tail.startswith("\r\n") else tail.removeprefix("\n")
    elif front is not None:
        head, tail = front, ""
    else:
        head, tail = old, ""
        if old.strip("\ufeff \t\r\n"):
            head += eol if old.endswith("\n") else eol + eol
    if remove:
        if not begins:
            return "ABSENT", path, None
        if head.endswith(eol + eol):
            head = head[:-len(eol)]  # the blank line that --apply added
        kept = head + tail
        only_ours = not kept.strip("\ufeff \t\r\n") or (front is not None and kept.split() == front.split())
        return "REMOVE", path, "" if only_ours else kept
    new = head + block().replace("\n", eol) + tail
    if new == old:
        return "IN SYNC", path, None
    return ("UPDATE" if begins else "ADD"), path, new


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".mak-tmp")
    try:
        tmp.write_bytes(text.encode("utf-8"))
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def main(argv=None, home=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    for m in ("--status", "--apply", "--remove"):
        mode.add_argument(m, action="store_true")
    a = ap.parse_args(argv)
    home = Path(home or HOME)
    mak_local.load_or_exit()
    if a.apply and not mak_local.configured():
        print(mak_local.setup_hint())
        return 2
    code = 0
    for t in TARGETS:
        state, path, new = plan(home, t, remove=a.remove)
        if state.startswith("CONFLICT"):
            code = 2
        elif new is not None:
            if a.status:
                code = max(code, 1)
            else:
                try:
                    if new:
                        write(path, new)
                    elif t[3] is not None:
                        path.unlink()
                    else:
                        path.write_bytes(b"")  # the file was there before us or may be expected by the tool: leave it empty
                    state += " done"
                except OSError as e:
                    state, code = f"ERROR ({type(e).__name__}: {e.strerror})", 2
        print(f"  {t[0]:20} {state:16} {path}")
        override = home / ".codex" / "AGENTS.override.md"
        if t[0] == "Codex" and override.exists() and override.stat().st_size:
            print(f"  {'':20} note: {override} exists, and Codex reads it instead of AGENTS.md")
    print("Claude Code and Antigravity: python tools/sync.py --status")
    return code


if __name__ == "__main__":
    sys.exit(main())
