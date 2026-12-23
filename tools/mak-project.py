#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak-project: one shared memory file per project, and scratch folders that clean themselves up.

  python tools/mak-project.py show    <folder>
  python tools/mak-project.py log     <folder> --tool NAME --done TEXT [--now TEXT] [--next TEXT] [--plan TEXT] [--closed TEXT] [--flow "A --> B"]
  python tools/mak-project.py scratch <folder>          # prints a new work folder
  python tools/mak-project.py finish  <scratch folder>  # deletes it
  python tools/mak-project.py sweep                     # deletes scratch folders unused for 2 days

--now, --next, --plan, --closed and --flow can be repeated. --closed removes the one Now, Next or Planned line that matches its text.
Everything else in the file, also what people add by hand, stays as it is; only the Log keeps its last 12 entries.
Both folders are chosen in tools/mak-setup.py. Exit codes: 0 = ok, 1 = nothing found, 2 = refused or error.
"""
import argparse
import contextlib
import hashlib
import os
import re
import shutil
import stat
import sys
import tempfile
import time
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mak_local  # noqa: E402
import mak_secretscan  # noqa: E402

SETTINGS = mak_local.load_or_exit()
HISTORY = Path(os.environ.get("MAK_HISTORY_DIR") or SETTINGS["history_dir"])
SCRATCH = Path(os.environ.get("MAK_SCRATCH_DIR") or SETTINGS["scratch_dir"])
MARKER = ".mak-scratch"
SECTIONS = ("Now", "Next", "Planned", "Log")
LOG_LINES = 12
SWEEP_DAYS = 2
PARENTS = {"projects"} | ({Path(SETTINGS["ask_before_commit"]).name.lower()} if "/" in SETTINGS["ask_before_commit"] else set())
SECRET_WORDS = [re.compile(x) for x in (
    r"(?i)(?:password|passwd|pwd|[_-]pass|secret|token|api[_-]?key)[\"']?\s*(?:is\s|[:=])\s*(?=\S*[\d!@#$%^&*])\S{6,}",
    r"(?i)bearer\s+\S{16,}",
    r"\b(?=\w*\d)(?=\w*[a-z])(?=\w*[A-Z])\w{24,}\b")]


def project_root(folder):
    p = Path(folder).resolve()
    if not p.is_dir():
        raise OSError(f"no such folder: {p}")
    chain = [p, *p.parents]
    outside_in = list(reversed(chain))
    for parent, child in zip(outside_in, outside_in[1:]):
        if parent.name.lower() in PARENTS:
            return child
    for d in chain:
        if (d / ".git").exists():
            return d
    return None if p == Path(p.anchor) or p == Path.home().resolve() else p


def read(path):
    try:
        return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError:
        raise OSError(f"{path} is not UTF-8 text; save it as UTF-8, nothing was changed") from None


def memory_path(root):
    name = re.sub(r'[<>:"/\\|?*]', "-", root.name)
    key = os.path.normcase(str(root))
    first = HISTORY / f"{name}.md"
    owner = re.search(r"^Folder: `(.+)`$", read(first), re.M) if first.is_file() else None
    if owner is None or os.path.normcase(owner.group(1)) == key:
        return first
    return HISTORY / f"{name}-{hashlib.sha256(key.encode()).hexdigest()[:8]}.md"


def template(root):
    head = [f"# {root.name}", "", f"Folder: `{root}`", "Updated: ", "", "## Flow", "```mermaid", "flowchart LR", "```"]
    return head + [x for s in SECTIONS for x in ("", f"## {s}")]


def section(lines, name):
    """Start and end of a section, without its heading. A missing section is added at the end."""
    if f"## {name}" not in lines:
        lines += ["", f"## {name}"]
    start = lines.index(f"## {name}") + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    while end > start and not lines[end - 1].strip():
        end -= 1
    return start, end


def add(lines, name, new):
    for text in new:
        text = " ".join(text.split())
        start, end = section(lines, name)
        if name == "Flow":
            fences = [i for i in range(start, end) if lines[i].startswith("```")]
            end = fences[1] if len(fences) > 1 else end
            text = f"  {text}"
        else:
            text = f"- {text}"
        if text.strip() and text not in lines[start:end]:
            lines.insert(end, text)


def close(lines, wanted):
    open_items = [i for s in ("Now", "Next", "Planned") for i in range(*section(lines, s)) if lines[i].startswith("- ")]
    low = wanted.strip().lower()
    hits = [i for i in open_items if lines[i][2:].strip().lower() == low] or [i for i in open_items if low and low in lines[i].lower()]
    if len(hits) == 1:
        print(f"closed: {lines.pop(hits[0])[2:]}")
    else:
        print(f"not closed, {len(hits)} lines match: {wanted}")


@contextlib.contextmanager
def lock():
    with open(HISTORY / ".lock", "a+b") as f:
        for attempt in range(200):
            try:
                f.seek(0)
                if os.name == "nt":
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if attempt == 199:
                    raise OSError("another tool is writing; nothing was changed, try again") from None
                time.sleep(0.05)
        try:
            yield
        finally:
            f.seek(0)
            if os.name == "nt":
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def save(path, text):
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes(text.encode("utf-8"))
        for attempt in range(100):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 99:
                    raise
                time.sleep(0.05)
    finally:
        tmp.unlink(missing_ok=True)


def holds_secret(text):
    findings, errors = mak_secretscan.scan_text(text)
    return bool(findings or errors or any(p.search(text) for p in SECRET_WORDS))


def log(root, a):
    if holds_secret("\n".join([a.tool, a.done, *a.now, *a.next, *a.plan, *a.flow])):
        print("refused: the text looks like it holds a password or key; name the place, not the value")
        return 2
    HISTORY.mkdir(parents=True, exist_ok=True)
    with lock():
        path = memory_path(root)
        lines = read(path).splitlines() if path.is_file() else template(root)
        if not any(x.startswith("Folder: `") for x in lines):
            lines[1:1] = ["", f"Folder: `{root}`"]
        stamp = time.strftime("%Y-%m-%d %H:%M")
        head = next((i for i, x in enumerate(lines) if x.startswith("## ")), len(lines))
        for i in [i for i in range(head) if lines[i].startswith("Updated:")][:1]:
            lines[i] = f"Updated: {stamp}"
        for text in a.closed:
            close(lines, text)
        for name, new in (("Flow", a.flow), ("Now", a.now), ("Next", a.next), ("Planned", a.plan), ("Log", [f"{stamp} {a.tool}: {a.done}"])):
            add(lines, name, new)
        entries = [i for i in range(*section(lines, "Log")) if re.match(r"- \d{4}-\d\d-\d\d \d\d:\d\d ", lines[i])]
        for i in reversed(entries[:-LOG_LINES]):
            del lines[i]
        save(path, "\n".join(lines) + "\n")
    print(path)
    return 0


def own_scratch(p):
    return p.parent.resolve() == SCRATCH.resolve() and p.is_dir() and not p.is_symlink() and not p.is_junction() and (p / MARKER).is_file()


def newest(p):
    latest = p.stat().st_mtime
    for base, dirs, files in os.walk(p):
        for n in dirs + files:
            try:
                latest = max(latest, os.lstat(os.path.join(base, n)).st_mtime)
            except OSError:
                return time.time()
    return latest


def writable(func, path, _):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def remove(p):
    """The marker goes last, so that a failed removal can be repeated."""
    for child in p.iterdir():
        if child.is_junction():
            child.rmdir()
        elif child.is_dir() and not child.is_symlink():
            shutil.rmtree(child, onexc=writable)
        elif child.name != MARKER:
            if not child.is_symlink():
                child.chmod(stat.S_IWRITE)
            child.unlink()
    shutil.rmtree(p, onexc=writable)


def sweep():
    count = 0
    for p in SCRATCH.iterdir() if SCRATCH.is_dir() else []:
        if own_scratch(p) and time.time() - newest(p) > SWEEP_DAYS * 86400:
            with contextlib.suppress(OSError):
                remove(p)
                count += 1
    return count


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("show", "log", "scratch", "finish"):
        s = sub.add_parser(name)
        s.add_argument("folder")
        if name == "log":
            s.add_argument("--tool", required=True)
            s.add_argument("--done", required=True)
            for opt in ("--now", "--next", "--plan", "--closed", "--flow"):
                s.add_argument(opt, action="append", default=[])
    sub.add_parser("sweep")
    a = ap.parse_args(argv)
    if a.cmd == "sweep":
        print(f"removed {sweep()} old scratch folder(s)")
        return 0
    if a.cmd == "finish":
        p = Path(a.folder)
        if not own_scratch(p):
            print("refused: not a scratch folder made by this tool")
            return 2
        remove(p)
        print("removed")
        return 0
    root = project_root(a.folder)
    if a.cmd == "scratch":
        sweep()
        SCRATCH.mkdir(parents=True, exist_ok=True)
        name = re.sub(r"[^A-Za-z0-9-]+", "-", root.name if root else "general")
        p = Path(tempfile.mkdtemp(prefix=f"{name}-", dir=SCRATCH))
        (p / MARKER).touch()
        print(p)
        return 0
    if root is None:
        print("no project here: name the project folder")
        return 1
    if a.cmd == "log":
        return log(root, a)
    path = memory_path(root)
    if not path.is_file():
        print(f"no project file yet; the first `log` creates {path}")
        return 1
    print(f"{path}\n\n{read(path)}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as e:
        print(f"error: {e}")
        sys.exit(2)
