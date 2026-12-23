#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak_evidence: one shared rule for "is this real evidence?" (used by mak-project-report.py and mak-ledger.py).

Evidence is a command, a file or a URL that another person can re-check:
  file     a path that exists on disk and is not empty (optional :line suffix)
  command  a known program followed by something that looks like an argument, at the start of the text,
           after "$ " / "> ", or inside `backticks`; a named script file must exist
  url      an absolute http(s) URL; a bare home page also needs a note of what was seen there
Prose that merely mentions a tool ("I looked at the git and it seems fine") is not evidence.
Read-only: never runs the command and never opens the URL.
"""
import re
from pathlib import Path

PLATFORM_ROOT = Path(__file__).resolve().parent.parent

URL_RE = re.compile(r"https?://[^\s`'\"<>|)\]]+", re.I)
QUOTED_RE = re.compile(r"`([^`]+)`|\"([^\"]+)\"|'([^']+)'")
LINE_SUFFIX_RE = re.compile(r"(?::\d+(?:[-:]\d+)*|#L\d+(?:-L?\d+)?)$")
PATH_TOKEN_RE = re.compile(r"(?:[A-Za-z]:[\\/]|\.{0,2}[\\/])?[^\s`'\"<>|*?,;()\[\]]+")
FILE_EXT_RE = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,9}$")

PROGRAMS = {
    "python", "python3", "py", "node", "npm", "npx", "pnpm", "yarn", "bun", "deno", "dotnet", "msbuild", "git", "gh",
    "curl", "wget", "pytest", "pwsh", "powershell", "docker", "lighthouse", "axe", "playwright", "semgrep", "gitleaks",
    "trivy", "osv-scanner", "sqlcmd", "psql", "php", "composer", "wp", "bash", "sh", "rg", "grep", "findstr", "ffmpeg",
    "ffprobe", "tsc", "vitest", "jest", "eslint", "nslookup", "dig", "openssl", "cargo", "go", "mvn", "gradle", "ruff", "mypy", "invoke-webrequest", "invoke-restmethod", "get-content", "get-childitem", "select-string", "test-path",
}
SUBCOMMANDS = {
    "run", "test", "build", "ci", "install", "audit", "exec", "start", "lint", "check", "scan", "status", "diff", "log",
    "show", "ls-files", "ls-tree", "rev-parse", "branch", "blame", "restore", "publish", "pack", "list", "why", "outdated",
    "inspect", "logs", "ps", "compose", "pr", "issue", "api", "repo", "vet", "fmt", "typecheck", "tsc", "vitest", "jest",
    "eslint", "next", "playwright", "lighthouse", "validate", "verify",
}
SCRIPT_EXT = (".py", ".js", ".mjs", ".cjs", ".ts", ".ps1", ".sh", ".php")
ARG_SHAPE_RE = re.compile(r"^-{1,2}\w|[\\/]|^\.|\.\w+$|=|:|^<|^\"|^'")


# a command that did not run or did not succeed proves nothing
FAILED_RE = re.compile(
    r"\b(?:not|never|n't|wasn't|didn't|yet to) (?:been )?(?:run|ran|executed|tested|checked|done)\b|(?:was|were|is|got) skipped\b|\bnot checked\b|(?:->|=>|:)\s*(?:FAIL|failed|error(?=\s*(?:[:.]|$|\d|[A-Z]{2,}\d)))\b|\bcrashed\b|\b(?:test|build|lint|check)s? failed\b|\berror [A-Z]{2,}\d+"
    r"|\b(?:exit(?:ed)?|exit code|return code|rc)(?: with)?(?: code)?\s*[:=]?\s*-?[1-9]\d*\b"
    r"|(?<![\d.])[1-9]\d* (?:errors?|failed|failures?|failing|violations?)\b|\btraceback\b", re.I)
PROSE = {"was", "is", "were", "are", "looks", "look", "looked", "seems", "seemed", "went", "not", "and", "works", "worked", "passes", "passed", "ok", "fine", "good"}
CREDENTIAL_RE = re.compile(r"://[^\s/@:]+:[^\s/@]+@|(?:^|\s)(?:-u|--user|--password|--proxy-user)[ =]\S+:\S+|\bauthorization:\s*(?:basic|bearer)\s+\S+", re.I)


def _roots(roots):
    out = []
    here = Path.cwd()
    # the platform's own files must not count as proof for another project
    inside = here == PLATFORM_ROOT or PLATFORM_ROOT in here.parents
    for r in list(roots or []) + ([] if roots and inside else [here]):
        try:
            p = Path(r).resolve()
        except (OSError, ValueError):
            continue
        if p not in out:
            out.append(p)
    return out


def _on_disk(raw, roots):
    """Return (exists_and_not_empty, exists) for a file path tried as absolute, then under each root.
    Folders do not count, and network paths (//host/x) are never touched: opening one would contact that host."""
    s = LINE_SUFFIX_RE.sub("", raw.strip().rstrip(".,;:"))
    if not s or re.match(r"[\\/]{2}", s):
        return False, False
    try:
        p = Path(s)
        cands = [p] if p.is_absolute() else [r / p for r in roots]
        for c in cands:
            if c.is_file():
                return c.stat().st_size > 0, True
    except (OSError, ValueError):
        pass
    return False, False


def _looks_like_path(tok):
    t = LINE_SUFFIX_RE.sub("", tok.rstrip(".,;:"))
    if not re.search(r"\w", t) or URL_RE.match(t):
        return False
    return bool(re.match(r"^[A-Za-z]:[\\/]", t) or FILE_EXT_RE.search(t) or t.count("/") + t.count("\\") >= 1)


def _command(segment, roots):
    """Return (is_command, problem) for one text segment that should start with a program."""
    s = re.sub(r"^\s*(?:PS [^>]*>|[$>#])\s*", "", segment.strip())
    s = re.sub(r"^(?:[A-Z_][A-Z0-9_]*=\S+\s+)+", "", s)
    toks = s.split()
    if len(toks) < 2:
        return False, ""
    prog = re.sub(r"\.(?:exe|cmd|bat)$", "", toks[0].replace("\\", "/").rsplit("/", 1)[-1].lower())
    if prog not in PROGRAMS:
        return False, ""
    arg = toks[1]
    if not (arg.lower() in SUBCOMMANDS or ARG_SHAPE_RE.search(arg)):
        return False, ""
    if len(toks) > 2 and toks[2].lower().strip(".,;:") in PROSE:
        return False, ""
    if FAILED_RE.search(QUOTED_RE.sub(" ", segment) if segment.count('"') else segment) and "expected" not in segment.lower():
        return False, "FAILED"
    for t in toks[1:]:
        if t.startswith("-"):
            if t in ("-m", "-c", "-e", "-Command", "--eval"):
                break
            continue
        if t.lower().endswith(SCRIPT_EXT) and prog in {"python", "python3", "py", "node", "bash", "sh", "pwsh", "powershell", "php"}:
            if not _on_disk(t.strip("\"'"), [*roots, PLATFORM_ROOT])[1]:
                return False, f"script not found: {t}"
        break
    return True, ""


def check_evidence(text, roots=()):
    """-> (ok, kind, reason). kind is 'file' | 'command' | 'url' | ''. reason explains a refusal."""
    if not isinstance(text, str) or not text.strip():
        return False, "", "no evidence given"
    s = text.strip()
    if CREDENTIAL_RE.search(s):
        return False, "", "the evidence contains a login or token: remove it, a ledger is shared with other people"
    rts = _roots(roots)
    problems = []

    if re.search(r"\bnot (?:yet )?(?:checked|tested|run|opened)\b|(?:->|=>|\breturn(?:s|ed))\s*(?:HTTP )?[45]\d\d\b(?!\s*(?:passed|tests?|files?|rows?|pages?|urls?|items?|match(?:es)?|ok|words?|kb|ms))", QUOTED_RE.sub(" ", s), re.I) and "expected" not in s.lower():
        return False, "", "this says that it was not checked, or that the server answered with an error"

    for whole in (s, re.split(r"\s+(?:->|=>|→)\s+", s)[0]):  # a path may contain spaces or brackets
        if "\n" not in whole and _looks_like_path(whole) and _on_disk(whole, rts)[0]:
            return True, "file", ""

    quoted = [next(g for g in m.groups() if g) for m in QUOTED_RE.finditer(s)]
    backticked = re.findall(r"`([^`]+)`", s)
    for seg in [part for ln in s.splitlines() if ln.strip() for part in [ln, *re.split(r"\s*&&\s*", ln)[1:]]] + backticked:
        ok, why = _command(seg, rts)
        if ok:
            return True, "command", ""
        if why == "FAILED":
            return False, "", "the command did not run or did not succeed, so it proves nothing"
        if why:
            problems.append(why)

    no_urls = URL_RE.sub(" ", s)
    missing = []
    for tok in quoted + PATH_TOKEN_RE.findall(no_urls):
        if not _looks_like_path(tok):
            continue
        usable, exists = _on_disk(tok, rts)
        if usable:
            return True, "file", ""
        missing.append(f"file is empty: {tok}" if exists else f"file not found: {tok.rstrip('.,;:')}")

    for u in URL_RE.findall(s):
        m = re.match(r"https?://([^/?#]+)([^\s]*)", u.rstrip(".,;:"), re.I)
        host = (m.group(1) if m else "").split("@")[-1].split(":")[0].lower()
        if not host or ("." not in host and host != "localhost"):
            problems.append(f"not a usable URL: {u}")
            continue
        if m.group(2).strip("/"):
            return True, "url", ""
        note = URL_RE.sub(" ", s)
        if re.search(r"\d", note) or len(re.findall(r"[^\W\d_]{2,}", note)) >= 3:
            return True, "url", ""
        problems.append("a bare home page address does not show what was checked: add the page and what was seen")

    problems += missing
    return False, "", (problems[0] if problems else "text without a command, an existing file or a URL is not evidence")
