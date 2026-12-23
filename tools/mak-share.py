#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak-share: publish mak without private facts.

  python tools/mak-share.py check                 # the files git would commit now
  python tools/mak-share.py check --history REF   # every version of every file, path, message, author and tag in REF
  python tools/mak-share.py snapshot BRANCH       # HEAD's files as a branch without the private history

It looks for the private words and folders in local/profile.json, for home folders of a real user and for secrets.
A hit is printed as file and line with the rule, never with the text. Deleting a file does not remove it from the history:
push the snapshot branch to a public repository, never a branch whose history fails the check. It never pushes.
Exit codes: 0 = clean, 1 = something private found, 2 = refused or error.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mak_local  # noqa: E402
import mak_secretscan  # noqa: E402

HOME_DIR = re.compile(r"(?:[a-z]:/users|(?<![\w.~])/home)/(?!<|%|\$|\{|you\b|your|user\b|username|name\b|example|demo\b|jane\b|public\b|runner\b|me\b|x\b)[\w.-]+", re.I)
MAC_HOME = re.compile(r"(?<![\w.])(?:/mnt)?(?:/[a-z])?/Users/(?!<|you\b|your|user\b|username|name\b|example|demo\b|shared\b)[\w.-]+")  # capital U: /users/ is common in web addresses
SECRETS_SKIP = ("tools/tests/", "references/")  # invented secrets for the scanner's own tests; vendored examples
CHECKSUM = re.compile(r"\"integrity\": \"sha\d+-|\"_candidates/")  # long, but public: package checksums, folder names of vendored sources
MAX_BLOB = 5_000_000


def git(*args, data=None):
    p = subprocess.run(["git", "-C", os.environ.get("MAK_SHARE_REPO") or str(mak_local.ROOT), *args], input=data, capture_output=True)
    if p.returncode:
        raise OSError(f"git {args[0]}: {p.stderr.decode('utf-8', 'replace').strip()}")
    return p.stdout


def norm(text):
    return re.sub(r"/+", "/", text.replace("\\", "/")).lower()


def rules():
    """Name, pattern and whether it reads the raw line. The name never shows the word itself."""
    v = mak_local.load()
    out = [("home folder of a user", HOME_DIR, False), ("home folder of a user", MAC_HOME, True)]
    words = [w.strip() for w in v["private_words"].split(",") if w.strip()]
    for i, w in enumerate(words, 1):
        word = re.escape(norm(w))
        # long words also count inside a longer name (AcmebankApp), short ones only at its start (ABCService)
        label = f"private word {i}" + (" (short)" if len(w) < 5 else "")
        out.append((label, re.compile(word if len(w) >= 5 else r"(?<![a-z0-9])" + word + r"(?![a-z0-9])"), False))
        if len(w) < 5:
            out.append((label, re.compile(r"(?<![A-Za-z0-9])" + re.escape(w.upper()) + r"(?=[A-Z][a-z])"), True))
    defaults = {k: d for k, _, d in mak_local.QUESTIONS}
    for key in ("ask_before_commit", "notes_dir", "history_dir", "scratch_dir"):
        if v[key] != defaults[key] and "/" in v[key]:
            out.append((f"your {key}", re.compile(re.escape(norm(v[key])) + r"(?![a-z0-9])"), False))
    return out, len(words)


def scan(name, text, checks, secrets=True):
    if name.startswith("references/"):  # vendored public text with paths of its own authors
        checks = [c for c in checks if c[0] != "home folder of a user"]
    hits = [(name, 0, rule) for rule, rx, raw in checks if rx.search(name if raw else norm(name))]
    for n, line in enumerate(text.splitlines(), 1):
        low = norm(line)
        hits += [(name, n, rule) for rule, rx, raw in checks if rx.search(line if raw else low)]
    if secrets and not name.startswith(SECRETS_SKIP):
        lines = text.splitlines()
        for f in mak_secretscan.scan_text(text, name)[0]:
            n, rule = f.get("line", 0), str(f.get("rule") or f.get("kind"))
            if not (rule == "high_entropy_string" and 0 < n <= len(lines) and CHECKSUM.search(lines[n - 1])):
                hits.append((name, n, "secret: " + rule))
    return hits


def blobs(pairs):
    """Yield (path, text, binary) for (sha, path) pairs, all through one git process."""
    pairs = list(pairs)
    raw, pos = git("cat-file", "--batch", data="".join(f"{s}\n" for s, _ in pairs).encode()), 0
    for sha, path in pairs:
        end = raw.index(b"\n", pos)
        size = int(raw[pos:end].split()[2])
        body = raw[end + 1:end + 1 + size]
        pos = end + 1 + size + 1
        if size > MAX_BLOB:
            raise OSError(f"{path} is too large to check")
        binary = b"\0" in body
        yield path, body.replace(b"\0", b"").decode("utf-8", "replace"), binary  # without the zeros UTF-16 text reads like plain text


def tree(ref=None):
    out = git("ls-files", "-s", "-z") if ref is None else git("ls-tree", "-r", "-z", ref)
    for row in out.decode("utf-8", "replace").split("\0"):
        if row:
            meta, path = row.split("\t", 1)
            mode, *rest = meta.split()
            if mode != "160000":
                yield (rest[0] if ref is None else rest[1]), path


def history(ref):
    seen = set()
    for commit in git("rev-list", ref).decode().split():
        for pair in tree(commit):
            if pair not in seen:
                seen.add(pair)
                yield pair


def check(ref=None, whole_history=False):
    checks, words = rules()
    hits, unread = [], set()
    for path, text, binary in blobs(history(ref) if whole_history else tree(ref)):
        # three or four letters turn up by chance in compressed data
        hits += scan(path, text, [c for c in checks if not c[0].endswith("(short)")] if binary else checks, secrets=not binary)
        if binary:
            unread.add(path)
    if whole_history:
        for row in git("log", "--format=%H%x00%an <%ae>, %cn <%ce>%n%B%x01", ref).decode("utf-8", "replace").split("\x01"):
            if "\0" in row:
                sha, body = row.strip().split("\0", 1)
                hits += scan(f"commit {sha[:9]}", body, checks)
        for tag in git("for-each-ref", "refs/tags", "--merged", ref, "--format=%(refname:short)").decode("utf-8", "replace").split():
            hits += scan(f"tag {tag}", git("for-each-ref", f"refs/tags/{tag}", "--format=%(taggername) %(taggeremail)%0a%(contents)").decode("utf-8", "replace"), checks)
    hits = list(dict.fromkeys(hits))
    for name, line, rule in hits[:60]:
        print(f"  {name}{':' + str(line) if line else ''}  {rule}")
    if len(hits) > 60:
        print(f"  ... and {len(hits) - 60} more")
    print(f"{'FOUND ' + str(len(hits)) if hits else 'CLEAN'}: checked against {words} private words, your folders and secret patterns")
    if unread:
        print(f"note: only plain text inside these binary files was read, look at them yourself: {', '.join(sorted(unread)[:20])}")
    if not words:
        print("note: no private words are set, so names of clients cannot be found: python tools/mak-setup.py --set private_words=\"...\"")
    return 1 if hits else 0


def branch_exists(branch):
    try:
        return git("rev-parse", "--verify", "-q", f"refs/heads/{branch}").decode().strip()
    except OSError:
        return ""


def snapshot(branch, message, email=None):
    git("check-ref-format", "--branch", branch)
    if git("status", "--porcelain", "--untracked-files=no").strip():
        print("refused: commit your changes first; the snapshot is made from HEAD")
        return 2
    old = branch_exists(branch)
    if old and git("rev-list", "--max-parents=0", old).split() and set(git("rev-list", "--max-parents=0", old).split()) & set(git("rev-list", "--max-parents=0", "HEAD").split()):
        print(f"refused: '{branch}' shares its history with HEAD; choose another name")
        return 2
    checks, words = rules()
    if not words:
        print("refused: no private words are set, so the check would prove little: python tools/mak-setup.py --set private_words=\"client, employer, email\"")
        return 2
    if check("HEAD"):
        print("refused: remove the lines above first")
        return 2
    if old and check(old, whole_history=True):
        print(f"refused: the history of '{branch}' is not clean; choose another name")
        return 2
    if old and git("rev-parse", old + "^{tree}") == git("rev-parse", "HEAD^{tree}"):
        print(f"'{branch}' is already up to date")
        return 0
    if scan("message", message, checks):
        print("refused: the message holds something private")
        return 2
    if email:
        os.environ["GIT_AUTHOR_EMAIL"] = os.environ["GIT_COMMITTER_EMAIL"] = email
    who = re.sub(r" \d+ [+-]\d+$", "", git("var", "GIT_AUTHOR_IDENT").decode("utf-8", "replace").strip())
    if scan("author", who, checks) or scan("committer", git("var", "GIT_COMMITTER_IDENT").decode("utf-8", "replace"), checks):
        print("refused: your git name or email is one of your private words; add --email with your GitHub noreply address")
        return 2
    new = git("commit-tree", "HEAD^{tree}", *(["-p", old] if old else []), "-m", message).decode().strip()
    git("update-ref", f"refs/heads/{branch}", new, old or "0" * 40)
    print(f"'{branch}' is ready at {new[:9]}; everyone will see the author {who}\npublish it to an EMPTY or already clean repository: git push <remote> {branch}:main")
    return 0


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--history", metavar="REF")
    s = sub.add_parser("snapshot")
    s.add_argument("branch")
    s.add_argument("--message", default="Update mak")
    s.add_argument("--email", help="author address to publish instead of the one in your git settings")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        return check(a.history, whole_history=bool(a.history))
    return snapshot(a.branch, a.message, a.email)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as e:
        print(f"error: {e}")
        sys.exit(2)
