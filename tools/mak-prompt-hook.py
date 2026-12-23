#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UserPromptSubmit hook for Claude Code: starts /mak by itself. Prints a short reminder, never blocks, never asks.

Quiet for short messages, slash commands, notifications and prompts that contain "no-mak" or "direct only".
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mak_local  # noqa: E402

TEXT = """/mak is on for this request. Before you answer or plan (questions about a project too), unless it is a trivial one-line question or already done in this conversation:
1. Read {{MAK_ROOT}}/skills/mak/SKILL.md and follow it.
2. Run: python "{{MAK_ROOT}}/tools/mak-registry.py" project "<cwd>"  and  python "{{MAK_ROOT}}/tools/mak-registry.py" route "<the request in English>"; load the modules it names.
3. Look up open work and known facts in {{MAK_NOTES}}/tasks before asking for anything.
4. Run: python "{{MAK_ROOT}}/tools/mak-project.py" show "<project folder>"  and go on from its last entry; run its `log` when the work is done.
Reply short and easy to scan: done, problem and fix, what is left. Do not ask for permission; work until everything is complete."""


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        prompt = json.loads(sys.stdin.buffer.read(4_000_000).decode("utf-8", "replace")).get("prompt") or ""
    except (ValueError, AttributeError):
        return 0
    p = str(prompt).strip()
    if len(p) >= 25 and not p.startswith(("/", "<", "!")) and not re.search(r"\bno-mak\b|\bdirect only\b", p, re.I):
        try:
            print(mak_local.render(TEXT) if mak_local.configured() else f"{mak_local.setup_hint()}\n{mak_local.render(TEXT)}")
        except ValueError as e:
            print(f"mak: {e}. Tell the owner; until it is fixed ask before every commit and push.\n{TEXT.replace('{{MAK_ROOT}}', mak_local.ROOT.as_posix())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
