#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""git-safety-gate: fail-closed PreToolUse safety gate shared by Claude Code and Antigravity.

Reads the hook payload (JSON) on stdin, classifies the pending tool call, logs the
masked decision to a gitignored JSONL audit file, and answers with the host's native
single-mechanism contract. It never executes the command it inspects.

Decisions:
  allow -> Claude: exit 0, empty stdout | Antigravity: exit 0, {"decision": "allow"}
  ask   -> Claude: exit 0, hookSpecificOutput permissionDecision="ask"
           Antigravity: exit 0, {"decision": "force_ask", "reason": "..."}
  deny  -> Claude (and auto): exit 2, reason on stderr (empty stdout)
           Antigravity: exit 0, {"decision": "deny", "reason": "..."} (non-zero exits
           fail open for user/workspace hooks in Antigravity's bundled hooks.md)

Owner policy of 2026-12-23 (owner_policy): inside the office folder commit, push and pull requests ask first.
Every other question is answered with allow, everywhere. The silent blocks on secret files, the hold-out list
and the owner-only state/ folder stay; they never ask.

Usage (set by hook configuration):  python git-safety-gate.py --host claude|antigravity
Self-test:                          python git-safety-gate.py --classify "git -C x push"
"""
import argparse, json, os, re, sys, time
from pathlib import Path

ALLOW, ASK, DENY = "allow", "ask", "deny"
RANK = {ALLOW: 0, ASK: 1, DENY: 2}
PLATFORM = Path(__file__).resolve().parent.parent
EVERYWHERE = "*"


def restricted_folder():
    """Where commit, push and pull requests ask: a folder, EVERYWHERE, or '' for nowhere. Without a readable answer: EVERYWHERE."""
    value = os.environ.get("MAK_OFFICE_DIR")
    if not value:
        try:
            value = json.loads(Path(os.environ.get("MAK_PROFILE") or PLATFORM / "local" / "profile.json").read_text(encoding="utf-8-sig"))["ask_before_commit"]
        except (OSError, ValueError, KeyError, TypeError):
            return EVERYWHERE
    value = str(value).strip().replace("\\", "/").rstrip("/")
    if value.lower() == "nowhere":
        return ""
    return value if re.match(r"[A-Za-z]:/.|/.|~/.", value) else EVERYWHERE


OFFICE_REAL = restricted_folder()  # original spelling: links cannot be resolved in lower case on Linux
OFFICE_DIR = OFFICE_REAL.lower()
if "/" in OFFICE_REAL:
    OFFICE_REAL = os.path.realpath(os.path.expanduser(OFFICE_REAL))  # without .. and links
SILENT_BLOCKS = {"secret_shield", "inline_secret_access", "holdout_shield", "state_protected", "owner_only_cmd", "kill_switch_pause", "missing_tool_name"}
OFFICE_GIT = {"commit", "commit-tree", "push", "send-pack"}  # with "gh pr create/merge" the only actions that ask, and only in OFFICE_DIR
OFFICE_INLINE_RE = re.compile(r"\bgit(?:\s+-C\s+\S+)?\s+(?:commit|push)\b|\bgh\s+pr\s+(?:create|merge)\b|['\"]git['\"]\s*,[^)]{0,200}['\"](?:commit|push)['\"]", re.I | re.S)
HEREDOC_RE = re.compile(r"(?m)^(.*?)<<-?\s*(['\"]?)(\w+)\2([^\n]*)\n(?:.*?\n)??[ \t]*\3[ \t]*$", re.S)
OFFICE_MCP_RE = re.compile(r"(create_?pull_?request|merge_?pull_?request|create_merge_request|accept_merge_request|push_files|create_or_update_file|git_add_or_commit|git_commit|git_push)", re.I)
MAX_STDIN_BYTES = 1_048_576  # 1 MiB cap; oversized payloads fail closed to DENY

HOME = (os.environ.get("USERPROFILE") or os.path.expanduser("~")).replace("\\", "/").rstrip("/").lower()
DEFAULT_PLATFORM = PLATFORM.as_posix()


def platform_root():
    return Path(os.environ.get("AI_PLATFORM_ROOT", DEFAULT_PLATFORM))


def platform_root_norm():
    return str(platform_root()).replace("\\", "/").rstrip("/").lower()


def pause_file_path():
    return platform_root() / "state" / "PAUSE"


def audit_log_path():
    env_log = os.environ.get("AI_PLATFORM_LOGS")
    if env_log:
        return Path(env_log)
    return platform_root() / "logs" / "gate-audit.jsonl"


def protected_paths():
    p_root = platform_root_norm()
    audit_norm = str(audit_log_path()).replace("\\", "/").lower()
    return [
        HOME + "/.claude/settings.json", HOME + "/.claude/settings.local.json", HOME + "/.claude/claude.md",
        HOME + "/.claude/rules/", HOME + "/.gemini/gemini.md", HOME + "/.gemini/agents.md",
        HOME + "/.gemini/config/hooks.json", HOME + "/.gemini/config/config.json",
        p_root + "/tools/git-safety-gate.py", p_root + "/tools/mak-approve.py",
        p_root + "/rules/global-git-safety.md", p_root + "/hosts/",
        p_root + "/tools/sync.py", p_root + "/platform-manifest.json",
        p_root + "/logs/gate-audit.jsonl", audit_norm,
    ]


ENV_ALLOWLIST = {".env.example", ".env.sample", ".env.template"}
SECRET_PATH_ALLOWLIST = set()  # owner-editable explicit allowlist of normalized paths

WRAPPERS = {"sudo", "doas", "env", "nohup", "time", "timeout", "nice", "ionice", "stdbuf", "setsid", "watch",
            "flock", "xargs", "command", "builtin", "exec", "call", "start", "busybox", "unbuffer", "runas",
            "caffeinate", "wsl", "&", ".", "then", "do", "else", "if", "while", "!", "{", "}", "(", ")"}
SHELLS_C = {"bash", "sh", "zsh", "dash", "ksh", "fish"}
POWERSHELLS = {"powershell", "pwsh"}
INTERPRETERS = {"python", "python3", "py", "node", "nodejs", "perl", "ruby", "php", "deno", "bun", "lua", "cscript", "wscript"}
INDIRECT = {"invoke-expression", "iex", "eval", "invoke-command", "icm", "start-process", "saps", "invoke-item"}

GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--exec-path", "--config-env", "--attr-source"}
DANGEROUS_CFG = ("alias.", "core.sshcommand", "core.fsmonitor", "core.hookspath", "core.pager", "core.editor",
                 "credential.", "core.askpass", "gpg.program", "diff.external", "uploadpack.packobjectshook")

GIT_ALWAYS_ASK = {"commit": "git commit", "commit-tree": "git commit-tree (creates commits)", "push": "git push",
                  "send-pack": "git send-pack", "merge": "git merge (may create a commit)", "pull": "git pull (may create a commit)",
                  "cherry-pick": "git cherry-pick", "revert": "git revert", "rebase": "git rebase (rewrites history)",
                  "am": "git am", "stash": "git stash", "filter-branch": "git filter-branch", "filter-repo": "git filter-repo",
                  "update-ref": "git update-ref", "replace": "git replace", "fast-import": "git fast-import",
                  "imap-send": "git imap-send", "maintenance": "git maintenance", "gc": "git gc", "prune": "git prune",
                  "svn": "git svn", "symbolic-ref": "git symbolic-ref", "credential": "git credential", "bisect": "git bisect"}
GIT_EXTERNAL_WRITE = {"push", "send-pack"}
GIT_READONLY = {"status", "diff", "log", "show", "blame", "shortlog", "describe", "rev-parse", "rev-list", "ls-files", "ls-tree",
                "ls-remote", "cat-file", "check-ignore", "check-attr", "for-each-ref", "show-ref", "show-branch", "merge-base",
                "name-rev", "grep", "diff-tree", "diff-index", "diff-files", "count-objects", "fsck", "version", "help", "var",
                "whatchanged", "range-diff", "cherry", "verify-commit", "verify-tag", "archive", "format-patch", "fetch", "add",
                "init", "clone", "mv", "apply", "stage", "bundle", "difftool", "mergetool", "show-index", "diff-pairs", "rerere",
                "write-tree", "hash-object", "mktree", "unpack-file", "get-tar-commit-id", "annotate", "request-pull", "instaweb",
                "gitk", "citool", "gui", "scalar", "column", "check-ref-format", "check-mailmap", "interpret-trailers", "stripspace"}

CLOUD_CLIS = {"az", "aws", "gcloud", "firebase", "vercel", "netlify", "wrangler", "heroku", "flyctl", "fly", "railway",
              "serverless", "sls", "cdk", "sam", "doctl", "pulumi", "terraform", "tofu", "helm", "kubectl", "oc", "glab", "hub"}
CLOUD_READ = {"show", "list", "ls", "get", "describe", "whoami", "version", "--version", "-v", "help", "--help", "status", "plan",
              "validate", "fmt", "diff", "logs", "top", "explain", "api-resources", "view", "preview", "init", "login", "account",
              "config", "context", "contexts", "current-context", "lint", "template", "search", "history", "env", "output", "outputs"}
CLOUD_WRITE = {"deploy", "publish", "create", "delete", "update", "apply", "push", "upload", "put", "set", "start", "stop",
               "restart", "remove", "add", "run", "invoke", "release", "promote", "rollback", "sync", "cp", "mv", "rm", "patch",
               "scale", "rollout", "drain", "cordon", "taint", "edit", "replace", "install", "upgrade", "uninstall", "destroy",
               "import", "up", "down", "merge", "approve", "close", "reopen", "cancel", "trigger", "dispatch", "attach", "detach",
               "assign", "grant", "revoke", "swap", "slot", "restore", "backup", "annotate", "label", "exec", "cp"}
PUBLISH_SUB = {"npm": {"publish", "unpublish", "deprecate", "dist-tag", "owner", "access", "adduser", "token", "star"},
               "pnpm": {"publish"}, "yarn": {"publish", "npm"}, "twine": {"upload"}, "cargo": {"publish", "yank", "owner"},
               "gem": {"push", "yank"}, "nuget": {"push", "delete"}, "docker": {"push"}, "podman": {"push"},
               "mvn": {"deploy"}, "gradle": {"publish"}, "gradlew": {"publish"}, "vsce": {"publish"}, "ovsx": {"publish"}}
ALWAYS_ASK_PROGRAMS = {"msdeploy": "Web Deploy", "iisreset": "IIS reset", "appcmd": "IIS appcmd", "sftp": "sftp", "scp": "scp",
                       "ssh": "remote shell", "rsync": "rsync", "ftp": "ftp", "psexec": "remote exec", "plink": "remote shell"}
MUTATING_MCP = re.compile(r"(create_pull_request|merge_pull_request|push_files|create_or_update_file|delete_file|create_branch|"
                          r"create_repository|fork_repository|create_release|update_pull_request|add_issue_comment|create_issue|"
                          r"update_issue|merge|publish|deploy|release|git_commit|git_push|commit|push|force|send_email|send_mail|"
                          r"post_message|publish_post)", re.I)
RELEASEISH = re.compile(r"(deploy|release|publish|push)", re.I)

SECRET_MASK_PATTERNS = [
    re.compile(r"\bsk[-_](?:live[-_])?[A-Za-z0-9_-]{8,}"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{16,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{16,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"),
    re.compile(r"mongodb\+srv://[^\s'\"]+"),
    re.compile(r"(?i)\bauthorization['\"]?\s*[:=]\s*['\"]?(?:bearer|basic)\s+([^\s'\",;}]+)"),
    re.compile(r"(?i)\b(?:password|passwd|pwd|secret|token|api[_-]?key)['\"]?\s*[=:]\s*['\"]?([^\s'\"&;|,}]{6,})"),
    re.compile(r"://[^/\s@]*:[^/\s@]+@"),
]
PATH_KEYS = ("file_path", "path", "Path", "TargetFile", "AbsolutePath", "DirectoryPath", "SearchPath",
             "notebook_path", "target_path", "destination", "src", "dest",
             "file", "filePath", "source", "target", "paths", "files", "uri")
SEARCH_KEYS = ("pattern", "glob", "query", "SearchQuery")
FILE_TOOL_RE = re.compile(r"(read|view|write|edit|replace|code_action|create_file|multi_edit|notebook|grep|glob|find_by_name|list_dir|delete_file|move_file|rename_file|copy_file|apply_patch|patch_file|remove_file|list_files|^ls$)", re.I)
WRITE_TOOL_RE = re.compile(r"(write|edit|replace|code_action|create_file|multi_edit|notebook|delete_file|move_file|rename_file|copy_file|apply_patch|patch_file|remove_file)", re.I)
WRITE_HINT = re.compile(r"(>|>>|\btee\b|set-content|add-content|out-file|new-item|remove-item|\brm\b|\bdel\b|\bmv\b|\bcp\b|move-item|copy-item|\bsed\s+-i|rename-item|attrib|icacls|takeown|clear-content|\bsc\b|\bni\b|\bri\b|\bmi\b|\bci\b|writealltext|writeallbytes|write_text|open\(.*['\"]w|truncate|touch|\bdd\b)", re.I)
ECHO_CMDS = {"echo", "write-output", "write-host", "printf"}
STATE_SEG_RE = re.compile(r"^(?:\./)?state(?:/|$)|/state/(?:pause|approvals)(?:/|$)", re.I)
REDIRECT_TARGET_RE = re.compile(r"(?:[<>]{1,2})\s*((?:[^\s;|&'\"<>]|'[^']*'|\"[^\"]*\")+)")
INLINE_SECRET_RE = re.compile(r"(?i)(?:routing_holdout\.json|mak[-_]approve(?:\.py)?|appsettings\.production\.json|\bid_rsa\b|credentials?\.(?:json|yaml|yml|toml|ini|xml|env)|\.ssh[/\\]|\.pem['\"\s)]|\.key['\"\s)]|(?<![a-z0-9_])\.env(?:\.(?!example\b|sample\b|template\b)[a-z0-9_-]+)?(?=['\"\s/\\)|;]|$)|(?:^|['\"\s])state[/\\])")
SHIELD_WILDCARD_RE = re.compile(r"(?i)^(?:\.en[v?*].*|\*credentials.*|.*credentials\*.*|.*\.pe[m?*]$|.*\.ke[y?*]$|id_rsa.*|.*routing_holdout.*|appsettings\.prod.*)$")


# --------------------------------------------------------------------------- masking & audit
def _mask_val(val):
    return "****" if len(val) < 10 else (val[:4] + "***")


def mask_secrets(text):
    if not text:
        return ""
    out = str(text)
    for pat in SECRET_MASK_PATTERNS:
        def _repl(m):
            if m.lastindex:
                s = m.group(0)
                secret = m.group(1)
                return s.replace(secret, _mask_val(secret), 1)
            return _mask_val(m.group(0))
        out = pat.sub(_repl, out)
    out = out.replace("\r", " ").replace("\n", " ")
    return out[:240]


def write_audit_log(host, tool, decision, rule, reason, target):
    """Append one masked JSONL record. Returns (True, None) or (False, err_msg)."""
    rec = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "host": host,
        "tool": (tool or "")[:80],
        "decision": decision,
        "rule": rule,
        "reason": mask_secrets(reason),
        "target_masked": mask_secrets(target),
    }
    try:
        log_path = audit_log_path()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return True, None
    except BaseException as e:
        return False, f"audit log write failed ({type(e).__name__}); failing closed"


# --------------------------------------------------------------------------- path normalization & shields
def _dequote(s):
    return str(s).replace('"', "").replace("'", "")


def _unescape_posix(s):
    return re.sub(r"\\([A-Za-z0-9._~-])", r"\1", str(s))


def norm_path_text(blob):
    b = _dequote(blob).strip().replace("\\\\", "/").replace("\\", "/").lower()
    # Normalize MSYS / Git-Bash drive paths: /d/... -> d:/...
    b = re.sub(r"^/([a-z])(/|$)", r"\1:/", b)
    b = re.sub(r"([\s=,]|(?<!\b[a-z]):)/([a-z])/", r"\1\2:/", b)  # not the colon of d:/w/
    for var in ("$env:userprofile", "%userprofile%", "$home", "${home}", "$env:home", "~"):
        b = b.replace(var + "/", HOME + "/")
        if b == var:
            b = HOME
    return re.sub(r"/+", "/", b)


def _check_single_norm_path(p):
    # Strip NTFS Alternate Data Streams (::...) and trailing dots/spaces
    p = re.sub(r"::.*$", "", p).rstrip(". /")
    if not p or p in SECRET_PATH_ALLOWLIST:
        return None
    bname = p.split("/")[-1].rstrip(". ")
    if bname == "routing_holdout.json" or p.endswith("/tests/routing_holdout.json"):
        return DENY, "holdout_shield", "access to tests/routing_holdout.json is denied"
    if "/.ssh/" in p or p.endswith("/.ssh") or p.startswith(".ssh/"):
        return DENY, "secret_shield", f"SSH path blocked ({bname})"
    if bname == ".env" or bname.startswith(".env."):
        if bname in ENV_ALLOWLIST:
            return None
        return DENY, "secret_shield", f".env file blocked ({bname})"
    if "credentials" in bname:
        return DENY, "secret_shield", f"credentials file blocked ({bname})"
    if bname.endswith(".pem") or bname.endswith(".key"):
        return DENY, "secret_shield", f"key/certificate file blocked ({bname})"
    if bname.startswith("id_rsa"):
        return DENY, "secret_shield", f"SSH private key pattern blocked ({bname})"
    if bname == "appsettings.production.json":
        return DENY, "secret_shield", "appsettings.Production.json is blocked"
    if SHIELD_WILDCARD_RE.match(bname) and bname not in ENV_ALLOWLIST:
        return DENY, "secret_shield", f"wildcard/shielded pattern blocked ({bname})"
    return None


def check_secret_or_holdout_path(raw_path):
    """Return (decision, rule, reason) if path (raw or POSIX-unescaped) hits shield, else None."""
    if not raw_path or not isinstance(raw_path, str):
        return None
    for variant in (raw_path, _unescape_posix(raw_path)):
        res = _check_single_norm_path(norm_path_text(variant))
        if res:
            return res
    return None


def touches_state_dir(raw_path):
    if not raw_path or not isinstance(raw_path, str):
        return False
    p_root = platform_root_norm()
    for variant in (raw_path, _unescape_posix(raw_path)):
        p = re.sub(r"::.*$", "", norm_path_text(variant))
        if p == p_root + "/state" or p.startswith(p_root + "/state/"):
            return True
        if STATE_SEG_RE.search(p):
            return True
    return False


def classify_write_target(blob):
    b = norm_path_text(blob)
    for p in protected_paths():
        if re.sub(r"/+", "/", p) in b:
            return ASK, "protected_config", f"touches protected safety/config path ({p.replace(HOME, '~')})", False
    return ALLOW, "ok", "no protected path", False


# --------------------------------------------------------------------------- tokenizing (POSIX + PowerShell)
def split_segments(cmd):
    """Split on ; && || | |& & newline outside quotes (POSIX & PowerShell-aware)."""
    segs, cur, q, i, n = [], [], None, 0, len(cmd)
    while i < n:
        c = cmd[i]
        if q:
            cur.append(c)
            if q == "'" and c == "'" and i + 1 < n and cmd[i + 1] == "'":
                # PowerShell escaped single quote inside single-quoted string
                cur.append(cmd[i + 1]); i += 2; continue
            if q == '"' and c in ("\\", "`") and i + 1 < n:
                cur.append(cmd[i + 1]); i += 2; continue
            if c == q:
                q = None
            i += 1; continue
        if c == "$" and i + 1 < n and cmd[i + 1] == "'":
            # POSIX ANSI-C string $'...'
            cur.append(c); cur.append("'"); q = "'"; i += 2; continue
        if c in "'\"":
            q = c; cur.append(c); i += 1; continue
        if c in "\\`" and i + 1 < n and cmd[i + 1] not in "\r\n":
            cur.append(c); cur.append(cmd[i + 1]); i += 2; continue
        if c in ";\n\r":
            segs.append("".join(cur)); cur = []; i += 1; continue
        if c == "&":
            if i + 1 < n and cmd[i + 1] == "&":
                segs.append("".join(cur)); cur = []; i += 2; continue
            prev = cmd[i - 1] if i else ""
            nxt = cmd[i + 1] if i + 1 < n else ""
            if prev in "<>" or nxt in "<>" or prev == "|":
                cur.append(c); i += 1; continue
            segs.append("".join(cur)); cur = []; i += 1; continue
        if c == "|":
            segs.append("".join(cur)); cur = []
            i += 2 if (i + 1 < n and cmd[i + 1] in "|&") else 1; continue
        cur.append(c); i += 1
    segs.append("".join(cur))
    return [s.strip() for s in segs if s.strip()]


def words(seg):
    """Quote-aware word split (POSIX & PowerShell escapes). Quotes removed; token text kept."""
    out, cur, q, i, n, has = [], [], None, 0, len(seg), False
    while i < n:
        c = seg[i]
        if q:
            if q == "'" and c == "'" and i + 1 < n and seg[i + 1] == "'":
                cur.append("'"); i += 2; continue
            if q == "'" and c == "\\" and i + 1 < n and seg[i + 1] in ("'", "\\"):
                # Leave backslash inside PowerShell paths unless preceded by $'...'
                cur.append(c); i += 1; continue
            if q == '"' and c == "\\" and i + 1 < n and seg[i + 1] in '"\\$`':
                cur.append(seg[i + 1]); i += 2; continue
            if q == '"' and c == "`" and i + 1 < n:
                cur.append(seg[i + 1]); i += 2; continue
            if c == q:
                q = None
            else:
                cur.append(c)
            i += 1; continue
        if c == "$" and i + 1 < n and seg[i + 1] == "'":
            q = "'"; has = True; i += 2; continue
        if c in "'\"":
            q = c; has = True; i += 1; continue
        if c == "`" and i + 1 < n:
            cur.append(seg[i + 1]); has = True; i += 2; continue
        if c.isspace():
            if cur or has:
                out.append("".join(cur)); cur, has = [], False
            i += 1; continue
        cur.append(c); has = True; i += 1
    if cur or has:
        out.append("".join(cur))
    return out


def base(tok):
    t = tok.replace("\\", "/").rstrip("/").split("/")[-1].lower()
    for ext in (".exe", ".cmd", ".bat", ".ps1", ".com"):
        if t.endswith(ext):
            t = t[: -len(ext)]
    return t


def _script_stem(tok):
    b = base(tok)
    return b[:-3] if b.endswith(".py") else b


def _closing(raw, i):
    """Index of the ) that closes a $( whose content starts at i (quote-aware); end of text if there is none."""
    depth, q = 1, None
    while i < len(raw):
        c = raw[i]
        if c == "\\" and q != "'":
            i += 2; continue
        if q:
            q = None if c == q else q
        elif c in "'\"":
            q = c
        elif c in "()":
            depth += 1 if c == "(" else -1
            if not depth:
                return i
        i += 1
    return len(raw)


def nested_texts(raw):
    """Extract subshells, command substitutions, script blocks, and backticks (quote-aware)."""
    found, stack, q, i, n = [], [], None, 0, len(raw)
    while i < n:
        ch = raw[i]
        if q == "'":
            if ch == "'" and i + 1 < n and raw[i + 1] == "'":
                i += 2; continue
            if ch == "'":
                q = None
            i += 1; continue
        if q == '"':
            if ch in ("\\", "`") and i + 1 < n:
                i += 2; continue
            if ch == '"':
                q = None; i += 1; continue
            if ch == "$" and i + 1 < n and raw[i + 1] == "(":
                end = _closing(raw, i + 2)
                found.append(raw[i + 2:end]); i = end + 1; continue
            if ch == "`":
                end = raw.find("`", i + 1)
                if end != -1:
                    found.append(raw[i + 1:end]); i = end + 1; continue
            i += 1; continue
        if ch in "'\"":
            q = ch; i += 1; continue
        if ch in ("\\", "`") and i + 1 < n and ch == "\\":
            i += 2; continue
        if ch == "`":
            end = raw.find("`", i + 1)
            if end != -1:
                found.append(raw[i + 1:end]); i = end + 1; continue
            i += 1; continue
        if ch == "(":
            stack.append((")", i + 1)); i += 1; continue
        if ch == "{":
            stack.append(("}", i + 1)); i += 1; continue
        if stack and ch == stack[-1][0]:
            _, s = stack.pop()
            found.append(raw[s:i])
        i += 1
    return [f for f in found if f.strip()]


# --------------------------------------------------------------------------- verdict helper
# Verdict tuple: (decision, rule, reason, is_external_write)
OK_VERDICT = (ALLOW, "ok", "no issue", False)


def worse(a, b):
    if RANK[a[0]] != RANK[b[0]]:
        return a if RANK[a[0]] > RANK[b[0]] else b
    if a[3] != b[3]:
        return a if a[3] else b
    return a


# --------------------------------------------------------------------------- classifiers
def classify_git(args):
    i, n = 0, len(args)
    while i < n:
        a = args[i]
        if a in GIT_VALUE_OPTS:
            if a == "-c" and i + 1 < n and args[i + 1].lower().startswith(DANGEROUS_CFG):
                return ASK, "git_dangerous_cfg", "git -c with command-executing or alias config", False
            i += 2; continue
        if a.startswith("--") and "=" in a:
            if a.split("=", 1)[0] == "--config-env":
                return ASK, "git_config_env", "git --config-env", False
            i += 1; continue
        if a.startswith("-c") and len(a) > 2 and not a.startswith("--") and args[i][2:].lower().startswith(DANGEROUS_CFG):
            return ASK, "git_dangerous_cfg", "git -c with command-executing or alias config", False
        if a.startswith("-") and a not in ("-h",):
            i += 1; continue
        break
    if i >= n:
        return ALLOW, "ok", "git without subcommand", False
    sub, rest = args[i].lower(), [r for r in args[i + 1:]]
    rl = [r.lower() for r in rest]
    if sub in GIT_ALWAYS_ASK:
        if sub == "stash" and rl[:1] in (["list"], ["show"]):
            return ALLOW, "ok", "git stash read-only", False
        if sub == "bisect" and rl[:1] in (["log"], ["visualize"], ["view"]):
            return ALLOW, "ok", "git bisect read-only", False
        return ASK, f"git_{sub}", GIT_ALWAYS_ASK[sub], sub in GIT_EXTERNAL_WRITE
    if sub == "reset":
        return (ASK, "git_reset_hard", "git reset --hard/--merge/--keep", False) if any(r in ("--hard", "--merge", "--keep") for r in rl) else (ALLOW, "ok", "git reset (non-destructive)", False)
    if sub == "clean":
        flags = [r for r in rl if r.startswith("-")]
        dry = any(r in ("-n", "--dry-run") or re.match(r"^-[a-z]*n[a-z]*$", r) for r in flags)
        force = any(r in ("-f", "--force") for r in flags) or any(re.match(r"^-[a-z]*f[a-z]*$", r) for r in flags if not r.startswith("--"))
        return (ALLOW, "ok", "git clean dry-run", False) if dry and not force else (ASK, "git_clean", "git clean", False)
    if sub == "branch":
        flags = [r for r in rl if r.startswith("-")]
        if any(f in ("-d", "--delete", "-m", "--move", "-c", "--copy", "-f", "--force", "--edit-description", "-u", "--set-upstream-to", "--unset-upstream") or re.match(r"^-[a-zA-Z]*[dDmMcCfu]", f) and not f.startswith("--") for f in flags):
            return ASK, "git_branch_mut", "git branch delete/move/force/upstream", False
        return ALLOW, "ok", "git branch list/create", False
    if sub == "tag":
        listy = not rl or all(r.startswith("-") and r in ("-l", "--list", "-n", "-v", "--verify", "--contains", "--no-contains", "--points-at", "--merged", "--no-merged", "--sort", "--format", "-i", "--ignore-case", "--column") or not r.startswith("-") for r in rl) and (not rl or any(r in ("-l", "--list", "-n", "-v", "--verify", "--contains", "--points-at", "--merged", "--no-merged") for r in rl))
        return (ALLOW, "ok", "git tag list", False) if listy else (ASK, "git_tag_mut", "git tag create/delete", False)
    if sub == "remote":
        return (ALLOW, "ok", "git remote read-only", False) if (not rl or rl[0] in ("-v", "--verbose", "show", "get-url")) else (ASK, "git_remote_mut", "git remote modify", False)
    if sub == "config":
        reading = any(r in ("--get", "--get-all", "--get-regexp", "--list", "-l", "--show-origin", "--show-scope", "--get-urlmatch") for r in rl)
        return (ALLOW, "ok", "git config read", False) if reading else (ASK, "git_config_mut", "git config write", False)
    if sub == "checkout":
        return (ASK, "git_checkout_discard", "git checkout that may discard changes", False) if any(r in ("-f", "--force", "-b!", "-B", "--", ".", "--ours", "--theirs", "--merge", "-p", "--patch", "--conflict") for r in rl) else (ALLOW, "ok", "git checkout (switch)", False)
    if sub == "switch":
        return (ASK, "git_switch_force", "git switch --force/-C", False) if any(r in ("-f", "--force", "--discard-changes", "-C", "--force-create") for r in rl) else (ALLOW, "ok", "git switch", False)
    if sub == "restore":
        staged_only = any(r in ("--staged", "-S") for r in rl) and not any(r in ("--worktree", "-W") for r in rl)
        return (ALLOW, "ok", "git restore --staged", False) if staged_only else (ASK, "git_restore", "git restore discards changes", False)
    if sub == "rm":
        return (ALLOW, "ok", "git rm --cached", False) if "--cached" in rl else (ASK, "git_rm", "git rm deletes working files", False)
    if sub == "worktree":
        return (ALLOW, "ok", "git worktree add/list", False) if (rl[:1] in (["list"], ["add"], ["lock"], ["unlock"])) else (ASK, "git_worktree_mut", "git worktree remove/prune/move", False)
    if sub == "reflog":
        return (ALLOW, "ok", "git reflog read", False) if (not rl or rl[0] in ("show", "exists")) else (ASK, "git_reflog_mut", "git reflog expire/delete", False)
    if sub == "submodule":
        return (ALLOW, "ok", "git submodule status", False) if (not rl or rl[0] in ("status", "summary")) else (ASK, "git_submodule_mut", "git submodule modify", False)
    if sub == "notes":
        return (ALLOW, "ok", "git notes read", False) if rl[:1] in (["list"], ["show"]) else (ASK, "git_notes_mut", "git notes write", False)
    if sub == "sparse-checkout":
        return (ALLOW, "ok", "git sparse-checkout list", False) if rl[:1] == ["list"] else (ASK, "git_sparse_mut", "git sparse-checkout modify", False)
    if sub in GIT_READONLY:
        return ALLOW, "ok", f"git {sub}", False
    return ASK, "git_unknown", f"unknown git subcommand '{sub}' (possible alias)", False


def classify_gh(args):
    i, n, a = 0, len(args), list(args)
    while i < n:
        if a[i] in ("-R", "--repo", "--hostname"):
            i += 2; continue
        if a[i].startswith("--repo=") or a[i].startswith("--hostname="):
            i += 1; continue
        break
    a = [x.lower() for x in a[i:]]
    if not a or a[0] in ("--version", "version", "help", "--help", "status", "browse", "completion"):
        return ALLOW, "ok", "gh info", False
    grp, act = a[0], (a[1] if len(a) > 1 else "")
    if grp == "api":
        method = "GET"
        for j, t in enumerate(a):
            if t in ("-x", "--method") and j + 1 < len(a):
                method = a[j + 1].upper()
            elif t.startswith("--method="):
                method = t.split("=", 1)[1].upper()
            elif t.startswith("-x=") and len(t) > 3:
                method = t[3:].upper()
            elif t.startswith("-x") and len(t) > 2:
                method = t[2:].upper()
        bodyish = any(
            t in ("-f", "--field", "--raw-field", "--input")
            or t.startswith(("--field=", "--raw-field=", "--input=", "-f="))
            or (re.match(r"^-f\S+", t) is not None)
            for t in a
        )
        gql = any("graphql" in t for t in a[1:2])
        if method != "GET" or bodyish or gql:
            return ASK, "gh_api_mut", "gh api non-GET/body/graphql", True
        return ALLOW, "ok", "gh api GET", False
    read = {"pr": {"view", "list", "status", "diff", "checks"}, "issue": {"view", "list", "status"}, "repo": {"view", "list", "clone"},
            "run": {"list", "view", "watch", "download"}, "workflow": {"list", "view"}, "release": {"list", "view", "download"},
            "auth": {"status"}, "config": {"get", "list"}, "label": {"list"}, "gist": {"view", "list", "clone"}, "extension": {"list"},
            "ruleset": {"list", "view", "check"}, "cache": {"list"}, "secret": {"list"}, "variable": {"list", "get"}, "project": {"list", "view"},
            "codespace": {"list"}, "search": None, "browse": None}
    if grp in read and (read[grp] is None or act in read[grp]):
        return ALLOW, "ok", f"gh {grp} {act} read-only", False
    if grp == "pr" and act in ("create", "new", "merge"):
        return ASK, "gh_pr", f"gh pr {act}", True
    return ASK, "gh_mut", f"gh {grp} {act}".strip() + " may mutate GitHub", True


def classify_curl_like(name, args):
    al = [x.lower() for x in args]
    orig = list(args)
    if name in ("curl", "curl.exe"):
        for j, t in enumerate(al):
            to = orig[j]
            if t in ("-x", "--request") and j + 1 < len(al) and al[j + 1].upper() in ("POST", "PUT", "PATCH", "DELETE"):
                return ASK, "http_mut", "curl mutating method", True
            if t.startswith("--request=") and t.split("=", 1)[1].upper() in ("POST", "PUT", "PATCH", "DELETE"):
                return ASK, "http_mut", "curl mutating method", True
            if to.startswith("-X=") and to[3:].upper() in ("POST", "PUT", "PATCH", "DELETE"):
                return ASK, "http_mut", "curl mutating method", True
            if to.startswith("-X") and len(to) > 2 and to[2:].upper() in ("POST", "PUT", "PATCH", "DELETE"):
                return ASK, "http_mut", "curl mutating method", True
            if t in ("-d", "--data", "--data-raw", "--data-binary", "--data-urlencode", "-f", "--form", "-t", "--upload-file", "--json") or t.startswith(("--data", "--form", "--json", "--upload-file")):
                return ASK, "http_mut", "curl sends data", True
            if re.match(r"^-[dT]\S+", to) or (to.startswith("-F") and len(to) > 2):
                return ASK, "http_mut", "curl sends data", True
    if name in ("wget",) and any(t.startswith(("--post-data", "--post-file", "--method=post", "--method=put", "--method=patch", "--method=delete")) for t in al):
        return ASK, "http_mut", "wget sends data", True
    if name in ("invoke-restmethod", "irm", "invoke-webrequest", "iwr"):
        for j, t in enumerate(al):
            if t == "-method" and j + 1 < len(al) and al[j + 1] in ("post", "put", "patch", "delete"):
                return ASK, "http_mut", f"{name} mutating method", True
            if re.match(r"^-method[:=](post|put|patch|delete)$", t):
                return ASK, "http_mut", f"{name} mutating method", True
            if t in ("-body", "-infile") or t.startswith(("-body:", "-body=", "-infile:", "-infile=")):
                return ASK, "http_mut", f"{name} sends body", True
    return ALLOW, "ok", "no data transfer", False


def _check_redirects(raw_seg):
    for m in REDIRECT_TARGET_RE.finditer(raw_seg):
        tgt = _dequote(m.group(1))
        if touches_state_dir(tgt):
            return DENY, "state_protected", "touching state/ is denied (owner-only)", False
        sh = check_secret_or_holdout_path(tgt)
        if sh:
            return sh[0], sh[1], sh[2], False
    return None


def check_cmd_paths(name, args, raw_seg, check_echo=False):
    """Check redirection targets and command arguments for secret shield, hold-out, and state/."""
    verdict = OK_VERDICT
    rv = _check_redirects(raw_seg)
    if rv:
        return rv
    if name in ECHO_CMDS and not check_echo:
        return verdict
    pattern_at = -1
    if name in ("grep", "egrep", "fgrep", "rg") and not any(re.match(r"-[a-zA-Z]*[ef]|--(?:regexp|file)", x) for x in args):
        pattern_at = next((k for k, x in enumerate(args) if not x.startswith("-")), -1)
    for k, tok in enumerate(args):
        if name == "git" and k and args[k - 1] in ("-m", "--message") and next((x for x in args if not x.startswith("-")), "") in ("commit", "tag", "merge", "stash", "notes"):
            continue  # a sentence, not a path
        if k == pattern_at:
            continue  # what grep looks for, not where
        candidates = [tok, _unescape_posix(tok), tok.split("@", 1)[-1]]
        if name == "git" and ":" in tok:
            candidates.append(tok.split(":", 1)[1])  # git show HEAD:path
        if "=" in tok:
            candidates.append(tok.split("=", 1)[1])
            candidates.append(_unescape_posix(tok.split("=", 1)[1]))
        if ":" in tok and tok.startswith("-") and not re.match(r"^[A-Za-z]:[\\/]", tok):
            candidates.append(tok.split(":", 1)[1])
            candidates.append(_unescape_posix(tok.split(":", 1)[1]))
        for cand in candidates:
            if _script_stem(cand) == "mak-approve":
                return DENY, "owner_only_cmd", "mak-approve.py may only be run by the owner directly", False
            if touches_state_dir(cand):
                return DENY, "state_protected", "touching state/ is denied (owner-only)", False
            sh = check_secret_or_holdout_path(cand)
            if sh:
                return sh[0], sh[1], sh[2], False
    return verdict


def classify_tokens(tokens, depth=0, raw_seg="", check_echo=False):
    """Classify one simple command given as words. Returns (decision, rule, reason, is_external_write)."""
    if depth > 6:
        return DENY, "nesting_too_deep", "nesting too deep to classify", False
    t = [x for x in tokens]
    i = 0
    best = OK_VERDICT
    while i < len(t):
        w = t[i]
        wl = base(w)
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", w):
            i += 1; continue
        if w.startswith(("<", ">", "2>", "1>", "&>")) and len(w) < 4:
            if i + 1 < len(t):
                if touches_state_dir(t[i + 1]):
                    return DENY, "state_protected", "touching state/ is denied (owner-only)", False
                sh = check_secret_or_holdout_path(t[i + 1])
                if sh:
                    return sh[0], sh[1], sh[2], False
            i += 2; continue
        if wl in ("env",):
            i += 1
            while i < len(t) and (t[i].startswith("-") or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t[i])):
                i += 2 if t[i] in ("-u", "-C", "-S", "--unset", "--chdir", "--split-string") else 1
            continue
        if wl in ("timeout",):
            i += 1
            while i < len(t) and (t[i].startswith("-") or re.match(r"^[\d.]+[smhd]?$", t[i])):
                i += 2 if t[i] in ("-s", "-k", "--signal", "--kill-after") else 1
            continue
        if wl in ("sudo", "doas", "runas"):
            i += 1
            while i < len(t) and t[i].startswith("-"):
                i += 2 if t[i] in ("-u", "-g", "-h", "-p", "-C", "/user:") else 1
            continue
        if wl in ("nice", "ionice", "stdbuf", "nohup", "time", "setsid", "unbuffer", "command", "builtin", "exec", "call", "start", "busybox", "caffeinate", "flock", "watch", "xargs", "&", ".", "wsl", "then", "do", "else", "!", "{", "}", "(", ")", "if", "while"):
            i += 1
            while i < len(t) and (t[i].startswith("-") or re.match(r"^\d+$", t[i])):
                i += 1
            continue
        break
    if i >= len(t):
        return best
    cmd, args = t[i], t[i + 1:]
    name = base(cmd)
    if _script_stem(cmd) == "mak-approve" or _script_stem(_unescape_posix(cmd)) == "mak-approve":
        return DENY, "owner_only_cmd", "mak-approve.py may only be run by the owner directly", False
    # Always inspect outer redirection targets (including on shells)
    rv = _check_redirects(raw_seg)
    if rv:
        return rv
    if name not in SHELLS_C and name not in POWERSHELLS and name not in ("cmd", "wsl", "busybox"):
        pv = check_cmd_paths(name, args, raw_seg, check_echo=check_echo)
        best = worse(best, pv)
        if best[0] == DENY:
            return best
    am = re.match(r"^\$[A-Za-z_][\w:]*\s*=(.*)$", cmd, re.S)
    if am or (re.match(r"^\$[A-Za-z_][\w:]*$", cmd) and args[:1] == ["="]):  # PowerShell assignment
        rhs = " ".join(([am.group(1)] if am else []) + (args if am else args[1:]))
        if re.search(r"\$\(|`|&|\b(iex|invoke-\w+|start-process)\b", rhs, re.I):
            return worse(best, (ASK, "ps_dynamic_assign", "variable assigned from a command; cannot classify", False))
        return best
    if cmd.startswith("$") or cmd.startswith("%") or cmd.startswith("@("):
        return ASK, "dynamic_cmd", "command name comes from a variable; cannot classify", False
    if name in ("iex", "invoke-expression", "eval") and args:
        best = worse(best, classify_text_v(" ".join(args), depth + 1))
        if best[0] == DENY:
            return best
    if name in INDIRECT:
        return ASK, "indirect_exec", f"{name} executes dynamic text", False
    if name in ("git", "git-cmd") or name.startswith("git-") and name not in ("git-lfs",):
        if name.startswith("git-") and name != "git-cmd":
            return worse(best, classify_git([name[4:]] + args))
        return worse(best, classify_git(args))
    if name == "gh":
        return worse(best, classify_gh(args))
    # shells with inline commands (also check trailing positional args & script paths!)
    if name in SHELLS_C or name in ("cmd", "wsl", "busybox"):
        for j, a in enumerate(args):
            al = a.lower()
            if (name in SHELLS_C and al in ("-c", "-lc", "-ic", "-ec") or name == "cmd" and al in ("/c", "/k", "/r", "/s")) and j + 1 < len(args):
                if name in SHELLS_C and j + 2 < len(args):
                    pv = check_cmd_paths(name, args[j + 2:], raw_seg, check_echo=True)
                    best = worse(best, pv)
                    if best[0] == DENY:
                        return best
                return worse(best, classify_text_v(" ".join(args[j + 1:]) if name == "cmd" else args[j + 1], depth + 1))
        if name == "wsl":
            return worse(best, classify_tokens(args, depth + 1, raw_seg, check_echo=check_echo))
        pv = check_cmd_paths(name, args, raw_seg, check_echo=True)
        if pv[0] == DENY:
            return pv
        return ASK, "shell_no_inline", f"{name} without inline command (script content unknown)", False
    if name in POWERSHELLS:
        for j, a in enumerate(args):
            al = a.lower()
            if al in ("-encodedcommand", "-enc", "-e", "-ec"):
                return ASK, "ps_encoded", "powershell encoded command", False
            if al in ("-command", "-c", "-cmd") and j + 1 < len(args):
                return worse(best, classify_text_v(" ".join(args[j + 1:]), depth + 1))
            if al in ("-file", "-f") and j + 1 < len(args):
                pv = check_cmd_paths(name, args[j + 1:], raw_seg, check_echo=True)
                if pv[0] == DENY:
                    return pv
                return (ASK, "ps_release_file", "powershell script file may mutate", True) if RELEASEISH.search(args[j + 1]) else (ALLOW, "ok", "powershell file (name not release-like)", False)
        return ASK, "ps_no_inline", "powershell without inline command", False
    if name in INTERPRETERS:
        joined = " ".join(args)
        if any(_script_stem(a) == "outbound-gate" or _script_stem(_unescape_posix(a)) == "outbound-gate" for a in args) and any(a == "--consume" for a in args):
            return worse(best, (ASK, "outbound_consume", "outbound-gate.py --consume spends an approval token", True))
        is_inline = any(
            a in ("-c", "-e", "--eval", "-r", "-p", "-ec")
            or a.startswith(("--eval=", "-c", "-e", "-r", "-p"))
            or (not a.startswith("--") and re.match(r"^-[A-Za-z]*[cerp]$", a) is not None)
            for a in args
        )
        if is_inline and INLINE_SECRET_RE.search(joined):
            return DENY, "inline_secret_access", f"{name} inline code references shielded secret, state/, or owner-only path", False
        if is_inline or "subprocess" in joined or "child_process" in joined:
            if re.search(r"\b(git|gh)\b", joined, re.I) and RELEASEISH.search(joined + " commit"):
                return ASK, "interp_git_mut", f"{name} inline code mentions git/gh mutation", True
            if re.search(r"\b(git|gh)\b.*\b(push|commit|merge|release|publish|deploy|send-pack)\b", joined, re.I):
                return ASK, "interp_git_mut", f"{name} inline code mentions git/gh mutation", True
        if args and RELEASEISH.search(os.path.basename(args[-1] if not args[0].startswith("-") else args[0])) and name in ("python", "python3", "py", "node"):
            return ASK, "release_script", "script name looks like deploy/release/publish/push", True
        return best
    if name in ALWAYS_ASK_PROGRAMS:
        if name == "rsync" and not any(":" in a and not re.match(r"^[A-Za-z]:[\\/]", a) for a in args):
            return best
        return ASK, f"prog_{name}", ALWAYS_ASK_PROGRAMS[name], True
    if name in PUBLISH_SUB:
        subs = [a.lower() for a in args if not a.startswith("-")]
        if subs and subs[0] in PUBLISH_SUB[name]:
            return ASK, f"publish_{name}", f"{name} {subs[0]}", True
        if name in ("docker", "podman") and any(a == "--push" for a in args):
            return ASK, "docker_push", f"{name} --push", True
        if name in ("docker", "podman") and subs[:2] == ["manifest", "push"]:
            return ASK, "docker_manifest_push", f"{name} manifest push", True
    if name in ("npm", "pnpm", "yarn", "bun") and any(a.lower() in ("run", "run-script") for a in args):
        s = [a for a in args if not a.startswith("-") and a.lower() not in ("run", "run-script")]
        if s and RELEASEISH.search(s[0]):
            return ASK, "pkg_release_script", "package script looks like deploy/release/publish/push", True
    if name in ("make", "gmake", "just", "task", "nmake", "ninja", "rake"):
        if any(RELEASEISH.search(a) for a in args if not a.startswith("-")):
            return ASK, "make_release", f"{name} target looks like deploy/release/publish/push", True
    if name == "dotnet":
        al = [a.lower() for a in args]
        if al[:2] in (["nuget", "push"], ["nuget", "delete"]):
            return ASK, "dotnet_nuget_push", "dotnet nuget push/delete", True
        if any(x.startswith(("-p:publishprofile", "/p:publishprofile", "-p:webpublishmethod", "/p:webpublishmethod", "-p:deployonbuild", "/p:deployonbuild", "-p:publishurl", "/p:publishurl")) for x in al):
            return ASK, "dotnet_deploy_profile", "dotnet publish with deploy profile", True
    if name in ("npx", "pnpx", "bunx") or (name == "npm" and args[:1] == ["exec"]):
        if any(re.search(r"(vercel|netlify|firebase|wrangler|surge|gh-pages|release-it|semantic-release|np$|lerna)", a, re.I) for a in args):
            return ASK, "npx_deploy", "npx runs a deploy/release tool", True
    if name in CLOUD_CLIS:
        al = [a.lower() for a in args if not a.startswith("-")]
        if name in ("terraform", "tofu") and al[:1] in (["apply"], ["destroy"], ["import"], ["taint"], ["untaint"], ["force-unlock"]):
            return ASK, f"iac_{name}", f"{name} {al[0]}", True
        if name in ("terraform", "tofu") and al[:2] in (["state", "rm"], ["state", "mv"], ["state", "push"]):
            return ASK, f"iac_{name}_state", f"{name} state change", True
        if any(a in CLOUD_WRITE for a in al) or not any(a in CLOUD_READ for a in al):
            return ASK, f"cloud_{name}", f"{name} command not recognised as read-only", True
        return ALLOW, "ok", f"{name} read-only", False
    if name in ("curl", "wget", "invoke-restmethod", "irm", "invoke-webrequest", "iwr"):
        return worse(best, classify_curl_like(name, args))
    if name in ("start-process", "saps"):
        return classify_tokens([a for a in args if not a.startswith("-")], depth + 1, raw_seg) if args else (ASK, "start_process", "start-process", False)
    if name == "find" and "-exec" in [a.lower() for a in args]:
        j = [a.lower() for a in args].index("-exec")
        return worse((ASK, "find_exec", "find -exec runs another command", False) if depth > 5 else classify_tokens(args[j + 1:], depth + 1, raw_seg), best)
    # Last resort: wrapper-confused tokens
    for j, a in enumerate(t):
        if base(a) == "git" and j > 0 and any(base(x) in WRAPPERS for x in t[:j]):
            return worse(best, classify_git(t[j + 1:]))
        if base(a) == "gh" and j > 0 and any(base(x) in WRAPPERS for x in t[:j]):
            return worse(best, classify_gh(t[j + 1:]))
    return best


def classify_text_v(text, depth=0):
    """Classify a full command line. Returns (decision, rule, reason, is_external_write)."""
    if depth > 6:
        return DENY, "nesting_too_deep", "nesting too deep to classify", False
    best = OK_VERDICT
    if re.search(r"(?i)(-encodedcommand|\s-enc\s|frombase64string|\bbase64\b.*\|\s*(sh|bash|pwsh|powershell)|\|\s*(sh|bash|zsh)\b|\|\s*iex\b|\|\s*invoke-expression)", text):
        best = (ASK, "encoded_or_piped_shell", "encoded or piped-to-shell command; cannot classify", False)
    for inner in nested_texts(text):
        best = worse(best, classify_text_v(inner, depth + 1))
        if best[0] == DENY:
            return best
    segs = split_segments(text)
    has_xargs_pipe = any(base(tok) == "xargs" for s in segs for tok in words(s))
    for seg in segs:
        best = worse(best, classify_tokens(words(seg), depth, seg, check_echo=has_xargs_pipe))
        if best[0] == DENY:
            return best
    return best


def classify_text(text, depth=0):
    """Backward-compatible wrapper returning (decision, reason)."""
    d, _, r, _ = classify_text_v(text, depth)
    return d, r


# --------------------------------------------------------------------------- host adapters
def extract(payload, host):
    """Return (tool_name, command_text_or_None, args_dict, all_strings_blob)."""
    if "toolCall" in payload:
        tc = payload["toolCall"] or {}
        if not isinstance(tc, dict):
            return "", None, {}, ""
        name = tc.get("name", "") if isinstance(tc.get("name"), str) else ""
        args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
    else:
        name = payload.get("tool_name", "") if isinstance(payload.get("tool_name"), str) else ""
        args = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    cmd = None
    for k in ("CommandLine", "command", "Command", "cmd", "commandLine"):
        if isinstance(args.get(k), str):
            cmd = args[k]; break
    blob = json.dumps(args, ensure_ascii=False) if args else ""
    return name, cmd, args, blob


def _iter_path_values(args):
    for k in PATH_KEYS:
        v = args.get(k)
        if isinstance(v, str):
            yield v
        elif isinstance(v, list):
            for item in v:
                if isinstance(item, str):
                    yield item


def decide_v(payload, host):
    """Return (decision, rule, reason, target)."""
    name, cmd, args, blob = extract(payload, host)
    if not name:
        return DENY, "missing_tool_name", "missing tool name in hook payload", ""
    nl = name.lower()
    target = cmd if cmd is not None else next(_iter_path_values(args), name)
    res = OK_VERDICT

    if cmd is not None:
        res = worse(res, classify_text_v(strip_data(cmd)))
        if WRITE_HINT.search(cmd):
            res = worse(res, classify_write_target(cmd))
    if FILE_TOOL_RE.search(nl):
        for pv in _iter_path_values(args):
            if touches_state_dir(pv):
                res = worse(res, (DENY, "state_protected", "touching state/ is denied (owner-only)", False))
            sh = check_secret_or_holdout_path(pv)
            if sh:
                res = worse(res, (sh[0], sh[1], sh[2], False))
        # Also catch Grep/Glob patterns directly naming shielded files or state/
        for sk in SEARCH_KEYS:
            sv = args.get(sk)
            if isinstance(sv, str):
                if touches_state_dir(sv):
                    res = worse(res, (DENY, "state_protected", "touching state/ is denied (owner-only)", False))
                sh = check_secret_or_holdout_path(sv) or check_secret_or_holdout_path(sv.replace("*", ""))
                if sh:
                    res = worse(res, (sh[0], sh[1], sh[2], False))
    if WRITE_TOOL_RE.search(nl) and blob:
        res = worse(res, classify_write_target(blob))
    if nl.startswith("mcp__") or nl.startswith("mcp_") or "mcp" in nl or "github" in nl:
        tool = nl.split("__")[-1]
        if MUTATING_MCP.search(tool) and re.search(r"(github|gitlab|azure|devops|bitbucket|git|\bgh\b|docker|kubernetes|aws|gcloud|vercel|netlify|cloudflare|wordpress|\bwp\b|shopify|stripe|supabase|jira|confluence|linear|notion|twilio|sendgrid|resend|mailgun|postmark|deploy|npm|mail|email|gmail|outlook|slack|social|linkedin)", nl):
            res = worse(res, (ASK, "mcp_external_write", f"MCP tool '{name}' can mutate a remote service", True))

    # Kill switch: if state/PAUSE exists, DENY every external_write action
    if res[3] and pause_file_path().exists():
        return DENY, "kill_switch_pause", f"Kill switch active: state/PAUSE exists; external_write blocked ({res[2]})", target
    return res[0], res[1], res[2], target


def decide(payload, host):
    """Backward-compatible wrapper returning (decision, reason)."""
    d, _, r, _ = decide_v(payload, host)
    return d, r


def _inside_office(p):
    if OFFICE_DIR in (EVERYWHERE, ""):
        return OFFICE_DIR == EVERYWHERE
    offices = {norm_path_text(OFFICE_DIR), norm_path_text(OFFICE_REAL).rstrip("/")}
    for v in (p, os.path.realpath(p) if p else ""):  # realpath: a link into the folder counts too
        n = norm_path_text(v)
        if any(n == o or n.startswith(o + "/") for o in offices):
            return True
    return False


def _goto(cur, target, names):
    """Folder after `cd target` from cur. An unknown variable keeps its $, see _office_dir."""
    t = re.sub(r"\$\{?(?:env:)?(\w+)\}?", lambda m: names.get(m.group(1).lower(), m.group(0)), target, flags=re.I)
    n = norm_path_text(t)
    if n in ("", "-"):
        return cur
    if not re.match(r"[a-z]:|/", n) and "$" not in n:
        n = (cur.rstrip("/") + "/" if cur else "") + n
    parts = []
    for x in n.split("/"):
        if x == ".." and parts:
            parts.pop()
        elif x not in (".", ".."):
            parts.append(x)
    n = "/".join(parts)
    office = norm_path_text(OFFICE_DIR)
    return office if office and "*" in n and re.fullmatch(re.escape(n).replace(r"\*", "[^/]*"), office) else n


def strip_data(text, readers=None):
    """Drop here-document bodies and PowerShell here-strings that are only data.

    Kept when anything outside the bodies could run them (a shell, an interpreter, iex, ssh), and when an unquoted body holds a substitution.
    """
    readers = readers or (SHELLS_C | POWERSHELLS | INTERPRETERS)
    outside = re.sub(r"@(['\"])\r?\n.*?\n\1@", " ", HEREDOC_RE.sub(lambda m: m.group(1) + " " + m.group(4), text), flags=re.S)
    if any(base(w.strip("'\"")) in readers | {"iex", "invoke-expression", "eval", "ssh", "source", "cmd", "wsl"} for w in re.split(r"[\s;&|()<>`$]+", outside) if w):
        return text
    text = re.sub(r"@'\r?\n.*?\n'@", "''", text, flags=re.S)
    text = re.sub(r"@\"\r?\n(.*?)\n\"@", lambda m: m.group(0) if "$(" in m.group(1) else "''", text, flags=re.S)
    return HEREDOC_RE.sub(lambda m: m.group(0) if not m.group(2) and re.search(r"\$\(|`", m.group(0)[len(m.group(1)):]) else m.group(1) + m.group(4), text)


def commits_in_office(text, cwd, depth=0):
    """Does this command line RUN a commit, push or pull request inside the office folder? Text that only mentions one does not count."""
    if depth > 5 or not OFFICE_DIR:
        return False
    cur, names = norm_path_text(cwd or ""), {}
    spoken = norm_path_text(text.replace("\\ ", " "))
    mentions = any(norm_path_text(o).rstrip("/").rsplit("/", 1)[-1] in spoken for o in (OFFICE_DIR, OFFICE_REAL))

    def hit(folder):
        return (mentions or _inside_office(cur)) if "$" in folder else _inside_office(folder)

    for m in HEREDOC_RE.finditer(text):  # a script fed to an interpreter
        if base((words(re.split(r"[;&|(]", m.group(1))[-1]) or [""])[0]) in INTERPRETERS and re.search(r"subprocess|os\.|exec|spawn|system|popen", m.group(0), re.I) \
                and OFFICE_INLINE_RE.search(m.group(0)) and (mentions or _inside_office(cur)):
            return True
    text = strip_data(re.sub(r"[\\`]\r?\n", " ", text), SHELLS_C | POWERSHELLS)
    stack, before, subshell = [], cur, []
    for seg in split_segments(text):
        seg = re.sub(r"^\s*(?:do|then|else)\s+(?=\()", "", seg)
        if seg.startswith("("):
            subshell.append(cur)
        leave = seg.endswith(")") and seg.count(")") > seg.count("(") - seg.startswith("(") and bool(subshell)
        w = [x for x in words(seg.lstrip("({ ").replace("\\ ", "\x00")) if x]
        w = [x.replace("\x00", " ") for x in w]
        while w and (m := re.match(r"^\$?(?:env:)?(\w+)=(.*)$", w[0], re.S)):
            names[m.group(1).lower()] = m.group(2); w = w[1:]
        if len(w) > 2 and w[0].startswith("$") and w[1] == "=":
            names[re.sub(r"\W|env:", "", w[0]).lower()] = w[2]; w = w[2:]  # $out = git push still runs the push
        if len(w) > 3 and w[0] == "for" and w[2] == "in":
            names[w[1].lower()] = next((x for x in w[3:] if _inside_office(_goto(cur, x, names))), w[3]); continue
        if w and (base(w[0]) in WRAPPERS or base(w[0]) == "find"):
            k = next((i for i, x in enumerate(w) if i and base(x) in {"git", "gh", "hub", "cd"} | SHELLS_C | POWERSHELLS), None)
            w = w[k:] if k else w[1:]
        if w and re.fullmatch(r"\$\{?\w+\}?", w[0]) and w[0].strip("${}").lower() in names:
            w = [names[w[0].strip("${}").lower()]] + w[1:]
        if not w:
            continue
        if base(w[0]) in ("start-process", "saps"):
            w = [y for x in w[1:] if not x.startswith("-") for y in x.replace(",", " ").split()] or w
        name, args = base(w[0].rstrip(")}")), [x.rstrip(")") if i == len(w) - 2 else x for i, x in enumerate(w[1:])]
        if name in ("cd", "chdir", "pushd", "set-location", "sl", "push-location"):
            to = [x for x in args if (not x.startswith("-") or x == "-") and x.lower() != "/d"]
            if name in ("pushd", "push-location"):
                stack.append(cur)
            # cmd.exe takes a path with spaces without quotes
            new = before if to[:1] == ["-"] else _goto(cur, " ".join(to) if to and _inside_office(_goto(cur, " ".join(to), names)) else to[0], names) if to else cur
            if "$" in new and (_inside_office(cur) or not mentions):
                new = cur  # unknown folder: assume it stays
            before, cur = cur, new
        elif name in ("popd", "pop-location"):
            cur = stack.pop() if stack else cur
        elif name == "git" or name in {"git-" + x for x in OFFICE_GIT}:
            folder, i = cur, 0
            if name != "git":
                args = [name[4:]] + args
            while i < len(args) and args[i].startswith("-"):
                key, eq, val = args[i].partition("=")
                if key in ("-C", "--git-dir", "--work-tree"):
                    folder = _goto(folder, val if eq else (args[i + 1] if i + 1 < len(args) else ""), names)
                i += 1 if eq or key not in GIT_VALUE_OPTS else 2
            sub = [x.lower() for j, x in enumerate(args) if j >= i and (j == i or args[j - 1] not in ("-m", "--message", "-F", "--file"))]
            runs = sub[:1] and (sub[0] in OFFICE_GIT or sub[:2] == ["subtree", "push"]) and "--dry-run" not in sub and not (sub[0] == "push" and "-n" in sub)
            if runs and hit(folder):
                return True
        elif name in ("gh", "hub", "glab", "az"):
            low = [x.lower() for i, x in enumerate(args) if not x.startswith("-") and (i == 0 or args[i - 1] not in ("-R", "--repo", "--hostname"))]
            pr = any(x in ("pr", "mr", "pull-request") and low[i + 1:i + 2] and low[i + 1] in ("create", "new", "merge") for i, x in enumerate(low))
            pr = pr or (name == "hub" and low[:1] in (["pull-request"], ["merge"], ["commit"], ["push"])) or (name == "az" and low[:3] == ["repos", "pr", "update"] and "completed" in low)
            if (pr or (low[:1] == ["api"] and classify_gh(args)[1] == "gh_api_mut" and re.search(r"/pulls|/merges|createpullrequest|/git/(commits|refs)|/contents/", seg, re.I))) and hit(cur):
                return True
        elif name in SHELLS_C or name in POWERSHELLS or name in ("cmd", "wsl", "eval", "iex", "invoke-expression"):
            k = next((i for i, x in enumerate(args) if re.match(r"^(?:-[a-z]*c|-command|/c|/k)$", x, re.I)), -1)
            inner = " ".join(args[k + 1:]) if name not in SHELLS_C or k < 0 else (args[k + 1] if k + 1 < len(args) else "")
            if inner and (k >= 0 or name in ("wsl", "eval", "iex", "invoke-expression")) and commits_in_office(inner, cur, depth + 1):
                return True
        elif name in INTERPRETERS and re.search(r"subprocess|os\.|exec|spawn|system|popen", seg, re.I) and OFFICE_INLINE_RE.search(seg) and (_inside_office(cur) or mentions) and any(re.match(r"^-[a-z]*[cerp]$|^--eval", x) for x in args):
            return True
        if leave:
            cur = subshell.pop()
    return any(commits_in_office(x, cwd, depth + 1) for x in nested_texts(text) if x != text)


def owner_policy(decision, rule, reason, payload, host):
    """Turn the raw verdict into what the owner wants: see the module docstring."""
    if decision == DENY and rule in SILENT_BLOCKS:
        return decision, rule, reason
    name, cmd, args, _ = extract(payload, host)
    cwds = [c for c in (args.get("Cwd"), args.get("cwd"), payload.get("cwd")) if isinstance(c, str) and c]
    spaces = [c for c in payload.get("workspacePaths") or [] if isinstance(c, str)]
    if cwds and not re.match(r"[A-Za-z]:|[/\\~]", cwds[0]):
        cwds = [_goto(norm_path_text(c), cwds[0], {}) for c in spaces]
    cwds = cwds if spaces and len(cwds) > 1 else cwds[:1] or spaces or [""]
    repo = next((args[k] for k in ("repo_path", "repoPath", "directory", "cwd", "repo") if isinstance(args.get(k), str) and re.search(r"[/\\]", args[k]) and re.match(r"[A-Za-z]:|/", args[k])), None)
    cwds = list(dict.fromkeys(cwds + [os.path.realpath(c) for c in cwds if os.path.isabs(c)]))  # links, while the spelling is still original
    if cmd is not None:
        asks = any(commits_in_office(cmd, c) for c in cwds)
    else:
        asks = bool(OFFICE_MCP_RE.search(name)) and any(_inside_office(c) for c in ([repo] if repo else cwds))
    if asks:
        return ASK, "office_commit", "commit, push or pull request in the office folder"
    return ALLOW, rule, f"allowed by owner policy ({reason})" if decision != ALLOW else reason


def emit_and_exit(host, decision, reason):
    """Emit decision using strictly ONE mechanism per host/path and return exit code."""
    resolved_host = host if host in ("claude", "antigravity") else "claude"
    if decision == ALLOW:
        if resolved_host == "antigravity":
            sys.stdout.write(json.dumps({"decision": "allow"}) + "\n")
        return 0
    msg = f"[git-safety-gate] {reason}."
    if decision == ASK:
        msg += " The owner wants to approve commit, push and pull requests there."
        if resolved_host == "claude":
            sys.stdout.write(json.dumps({
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "ask",
                    "permissionDecisionReason": msg,
                }
            }) + "\n")
        else:
            sys.stdout.write(json.dumps({"decision": "force_ask", "reason": msg}) + "\n")
        return 0
    # DENY: ONE mechanism per host — never both exit 2 + stdout JSON
    if resolved_host == "claude":
        sys.stderr.write(msg + "\n")
        return 2
    sys.stdout.write(json.dumps({"decision": "deny", "reason": msg}) + "\n")
    return 0


def read_and_parse_stdin(host_arg):
    """Read bounded stdin and parse strictly. Returns (host, payload, err_rule, err_reason)."""
    raw = sys.stdin.buffer.read(MAX_STDIN_BYTES + 1)
    if len(raw) > MAX_STDIN_BYTES:
        return (host_arg if host_arg != "auto" else "claude"), None, "stdin_oversized", f"stdin payload exceeds {MAX_STDIN_BYTES} bytes"
    if not raw or not raw.strip():
        return (host_arg if host_arg != "auto" else "claude"), None, "stdin_empty", "missing or empty stdin payload"
    try:
        text = raw.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError:
        return (host_arg if host_arg != "auto" else "claude"), None, "stdin_invalid_utf8", "stdin payload is not valid UTF-8"
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return (host_arg if host_arg != "auto" else "claude"), None, "stdin_invalid_json", "stdin payload is not valid JSON"
    if not isinstance(payload, dict):
        return (host_arg if host_arg != "auto" else "claude"), None, "stdin_not_object", "stdin payload must be a JSON object"
    host = host_arg if host_arg != "auto" else ("antigravity" if "toolCall" in payload else "claude")
    return host, payload, None, None


def _sniff_host_arg(argv):
    for i, a in enumerate(argv):
        if a == "--host" and i + 1 < len(argv) and argv[i + 1] in ("claude", "antigravity"):
            return argv[i + 1]
        if a.startswith("--host=") and a.split("=", 1)[1] in ("claude", "antigravity"):
            return a.split("=", 1)[1]
    return "claude"


class _GateArgParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(f"argument error: {message}")


def main():
    host = _sniff_host_arg(sys.argv[1:])
    try:
        ap = _GateArgParser()
        ap.add_argument("--host", default="auto", choices=["auto", "claude", "antigravity"])
        ap.add_argument("--classify", help="classify a command line and print the verdict (self-test)")
        a = ap.parse_args()
        if a.classify is not None:
            d, r = classify_text(a.classify)
            sys.stdout.write(f"{d}\t{r}\n")
            return 0
        host = a.host if a.host != "auto" else "claude"
        resolved_host, payload, err_rule, err_reason = read_and_parse_stdin(a.host)
        host = resolved_host
        if err_rule:
            ok, _ = write_audit_log(host, "", DENY, err_rule, err_reason, "")
            reason = err_reason if ok else f"{err_reason}; audit log write also failed"
            return emit_and_exit(host, DENY, reason)
        d, rule, r, target = decide_v(payload, host)
        d, rule, r = owner_policy(d, rule, r, payload, host)
        tool_name = payload.get("toolCall", {}).get("name", "") if isinstance(payload.get("toolCall"), dict) else payload.get("tool_name", "")
        write_audit_log(host, tool_name if isinstance(tool_name, str) else "", d, rule, r, target)
        return emit_and_exit(host, d, r)
    except BaseException as e:  # fail CLOSED on any crash, SystemExit-free path, KeyboardInterrupt, etc.
        write_audit_log(host, "", DENY, "gate_crash", f"gate error ({type(e).__name__})", "")
        return emit_and_exit(host, DENY, f"gate error ({type(e).__name__}); failing closed")


if __name__ == "__main__":
    sys.exit(main())
