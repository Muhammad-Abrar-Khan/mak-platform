#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak-setup: first run on a new machine. Asks a few questions and saves the answers in local/profile.json.

  python tools/mak-setup.py                          # interview in the terminal
  python tools/mak-setup.py --questions              # the questions as JSON, for an AI tool that asks them in the chat
  python tools/mak-setup.py --set key=value ...      # save answers without an interview
  python tools/mak-setup.py --show                   # current answers

local/ is ignored by git, so the answers stay on this machine. Nothing is sent anywhere and no AI tool is changed:
that happens only in the next step, `python tools/sync.py --dry-run` and then `--apply`.
Exit codes: 0 = saved or shown, 2 = an answer cannot be used.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mak_local  # noqa: E402


def save(values):
    for key in mak_local.PATH_KEYS:
        try:
            Path(values[key]).mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise ValueError(f"{key}: cannot create {values[key]} ({e.strerror})") from None
    path = mak_local.profile_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(values, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    tool = mak_local.ROOT.as_posix() + "/tools"
    print(f"saved: {path}\n\nNext:\n  python \"{tool}/sync.py\" --dry-run      # shows what would change in Claude Code and Antigravity\n"
          f"  python \"{tool}/sync.py\" --apply\n  python \"{tool}/mak-everywhere.py\" --apply   # Codex, Copilot, Cline, Continue, OpenCode, Rovo Dev, if present\n"
          "Then open a new session in any project and write your task.")


def interview(values):
    print("mak setup: Enter keeps the value in [brackets].\n")
    for key, question, _ in mak_local.QUESTIONS:
        while True:
            answer = input(f"{question}\n  [{values[key]}] > ").strip()
            if not answer:
                break
            try:
                values[key] = mak_local.clean(key, answer)
                break
            except ValueError as e:
                print(f"  {e}")
    return values


def main(argv=None):
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--questions", action="store_true")
    mode.add_argument("--show", action="store_true")
    mode.add_argument("--set", nargs="+", metavar="key=value")
    a = ap.parse_args(argv)
    if sys.version_info < (3, 12):
        print("error: mak needs Python 3.12 or newer, this is " + sys.version.split()[0])
        return 2
    if a.questions:
        print(json.dumps([{"key": k, "question": q, "default": d} for k, q, d in mak_local.QUESTIONS], indent=1, ensure_ascii=False))
        return 0
    try:
        values = mak_local.load()
        if a.show:
            print(json.dumps({"configured": mak_local.configured(), **values}, indent=1, ensure_ascii=False))
            return 0
        if a.set:
            for pair in a.set:
                key, eq, value = pair.partition("=")
                if not eq or key not in mak_local.KEYS:
                    raise ValueError(f"unknown setting '{key}'; use: {', '.join(mak_local.KEYS)}")
                if value.strip():
                    values[key] = mak_local.clean(key, value)
        else:
            values = interview(values)
        save(values)
    except ValueError as e:
        print(f"error: {e}")
        return 2
    except (EOFError, KeyboardInterrupt):
        print("\nstopped: nothing was saved. An AI tool can use --questions and --set instead.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
