#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak_local: the owner's own settings, kept out of git.

Tracked files hold placeholders such as {{MAK_ROOT}}. The values come from local/profile.json, which
tools/mak-setup.py writes after asking the owner. Without a profile the careful defaults below apply.
"""
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / "local"
OVERLAY = LOCAL / "overlay"
EVERYWHERE, NOWHERE = "everywhere", "nowhere"

# key, question, default. The order is the order of the interview.
QUESTIONS = [
    ("owner", "Your name (used only on this machine)", "the owner"),
    ("languages", "Which language(s) should replies use?", "the language the owner writes in"),
    ("stack", "Your main technologies, e.g. '.NET 8, Next.js, SQL'", "detect it in the project files"),
    ("projects", "What do you work on? One line, e.g. 'client sites and my own shop'", "the owner's projects"),
    ("ask_before_commit", "Where must the AI ask before commit, push or a pull request? A folder path, 'everywhere' or 'nowhere'", EVERYWHERE),
    ("notes_dir", "Folder for private notes: open tasks, accounts, names", (LOCAL / "notes").as_posix()),
    ("history_dir", "Folder for the shared file per project", (Path.home() / ".mak" / "history").as_posix()),
    ("scratch_dir", "Folder for temporary work files", (Path.home() / ".mak" / "scratch").as_posix()),
    ("private_words", "Words that must never be published, separated by commas: clients, employer, repo names, domains", ""),
]
KEYS = [k for k, _, _ in QUESTIONS]
PATH_KEYS = {"notes_dir", "history_dir", "scratch_dir"}


def profile_path():
    return Path(os.environ.get("MAK_PROFILE") or LOCAL / "profile.json")


def configured():
    return profile_path().is_file()


def clean(key, value):
    """One line of plain text. Raises ValueError for a value that cannot be used."""
    value = " ".join(str(value).split())
    if "{{" in value or "`" in value:
        raise ValueError(f"{key}: backticks and {{{{ are not allowed")
    if key == "ask_before_commit":
        if value.lower() in (EVERYWHERE, NOWHERE):
            return value.lower()
        value = _absolute(key, value)
        if len(Path(value).parts) < 2:
            raise ValueError(f"{key}: a whole drive is not a folder; write '{EVERYWHERE}' instead")
    elif key in PATH_KEYS:
        value = _absolute(key, value)
    return value


def _absolute(key, value):
    p = Path(value.strip("\"'")).expanduser()
    if not p.is_absolute():
        raise ValueError(f"{key}: give a full path")
    return Path(os.path.normpath(p)).as_posix().rstrip("/") or "/"


def load():
    """Profile merged over the defaults. A broken file raises ValueError: guessing would hide it."""
    values = {k: default for k, _, default in QUESTIONS}
    if configured():
        try:
            data = json.loads(profile_path().read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            raise ValueError(f"cannot read {profile_path()}, repair or delete it: {e}") from None
        if not isinstance(data, dict):
            raise ValueError(f"{profile_path()} must hold a JSON object")
        values.update({k: clean(k, v) for k, v in data.items() if k in values and str(v).strip()})
    return values


def load_or_exit():
    try:
        return load()
    except ValueError as e:
        print(f"error: {e}")
        sys.exit(2)


def ask_where(value):
    if value == EVERYWHERE:
        return "in every folder"
    if value == NOWHERE:
        return "in folders the owner marks as restricted (none now)"
    return f"inside `{value}/`"


def placeholders():
    v, exe = load(), Path(sys.executable).as_posix()
    return {"MAK_ROOT": ROOT.as_posix(), "MAK_OWNER": v["owner"], "MAK_LANGUAGES": v["languages"], "MAK_STACK": v["stack"],
            "MAK_PROJECTS": v["projects"], "MAK_ASK_WHERE": ask_where(v["ask_before_commit"]), "MAK_NOTES": v["notes_dir"],
            "MAK_HISTORY": v["history_dir"], "MAK_SCRATCH": v["scratch_dir"],
            "MAK_PYTHON": f'"{exe}"' if " " in exe else exe}


def render(text):
    if not shutil.which("python"):
        text = text.replace('python "{{MAK_ROOT}}', 'python3 "{{MAK_ROOT}}')
    for name, value in placeholders().items():
        text = text.replace("{{" + name + "}}", value)
    return text


def render_json(value):
    """Fill the strings of parsed JSON, so that quotes in a value cannot break the file."""
    if isinstance(value, dict):
        return {k: render_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [render_json(v) for v in value]
    return render(value) if isinstance(value, str) else value


def render_bytes(data):
    """Render a file; files without a placeholder come back byte for byte."""
    if b"{{MAK_" not in data:
        return data
    return render(data.decode("utf-8")).encode("utf-8")


def setup_hint():
    return (f"SETUP NEEDED: this copy of mak has no profile yet. Ask the owner these questions, then run: "
            f"python \"{ROOT.as_posix()}/tools/mak-setup.py\" --set key=value ... (it lists them with --questions). Until then: ask before every commit and push.")
