#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak_secretscan: shared stdlib-only secret scanner (importable library + CLI).

Detects known credential/key patterns and high-entropy assigned/quoted strings.
Output is strictly MASKED (first 4 chars + '***' + file:line; short secrets < 8 chars
are fully masked as '****'). Raw secret values are never printed or returned.

Fail-closed: unreadable files, missing targets, or scanner exceptions return an
ERROR record and non-zero exit code (never a clean pass).

CLI:
  python tools/mak_secretscan.py <path> [<path> ...] [--json] [--fail-on-finding]
Exit codes:
  0 = clean (0 findings, 0 errors)
  1 = findings detected
  2 = scan error / unreadable file / bad input
"""
import argparse
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".work", "_clone", "_download"}
MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MiB per file safety cap

PATTERNS = [
    ("private_key_block", "critical", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("stripe_live_key", "critical", re.compile(r"\bsk_live_[A-Za-z0-9_-]{12,}")),
    ("api_sk_key", "critical", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{16,}")),
    ("aws_access_key", "critical", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github_token", "critical", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("google_api_key", "high", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    ("slack_token", "high", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{16,}\b")),
    ("mongodb_srv_uri", "critical", re.compile(r"mongodb\+srv://[^\s'\"`]+")),
    ("supabase_service_role", "critical", re.compile(r"(?i)service_role[\"'\s:=]+([A-Za-z0-9._-]{20,})")),
    ("jwt_token", "high", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{8,}\b")),
    ("conn_string_password", "high", re.compile(r"(?i)\b(?:Password|Pwd)\s*=\s*([^\s;'\"`]{4,})")),
    ("uri_with_password", "high", re.compile(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://[^/\s:@]*:([^/\s@]{3,})@[^\s'\"`]+")),
]

# Candidate assignments/quotes for entropy scanning
ENTROPY_ASSIGN_RE = re.compile(
    r"(?i)(?:([a-z0-9_.-]{2,40})\s*[:=]\s*)?['\"`]([A-Za-z0-9+/=_-]{20,160})['\"`]"
)
HASH_KEY_NAMES = {
    "sha256", "dest_sha256", "src_sha256", "block_sha256", "merged_sha256",
    "fingerprint", "hash", "digest", "query_hash", "draft_sha256", "commit",
    "checksum", "etag", "integrity", "uuid",
}
PLACEHOLDER_RE = re.compile(r"(?i)^(?:your[_-]|example|changeme|placeholder|redacted|dummy|xxxx|0000|<|\{\{)")
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
HEX_RE = re.compile(r"^[0-9a-fA-F]+$")
SAFE_PATH_RE = re.compile(r"^[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)+$")
ENTROPY_THRESHOLD = 4.2


def shannon_entropy(s):
    if not s:
        return 0.0
    counts = Counter(s)
    n = len(s)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def _is_high_entropy_candidate(key_name, val):
    k = (key_name or "").lower()
    if k in HASH_KEY_NAMES or k.endswith(("_sha256", "_hash", "_digest", "_uuid")):
        return False
    if PLACEHOLDER_RE.search(val) or UUID_RE.match(val):
        return False
    if val.startswith(("http://", "https://", "file://", "data:")):
        return False
    if SAFE_PATH_RE.match(val) and "_" not in val and "=" not in val:
        return False
    # Ignore pure long hex hashes unless assigned to a secret-like key name
    secret_key_hint = any(w in k for w in ("secret", "token", "key", "pass", "pwd", "auth", "cred"))
    if HEX_RE.match(val) and len(val) in (32, 40, 64, 128) and not secret_key_hint:
        return False
    # Require character class diversity
    classes = sum(bool(re.search(rx, val)) for rx in (r"[a-z]", r"[A-Z]", r"[0-9]"))
    if classes < 2 and not secret_key_hint:
        return False
    ent = shannon_entropy(val)
    return ent >= (3.7 if secret_key_hint and classes >= 2 else ENTROPY_THRESHOLD)


def mask_secret(val):
    s = str(val or "")
    if len(s) < 12:
        return "****"
    return s[:4] + "***"


def scan_text(text, source="<text>"):
    """Scan text and return (findings_list, errors_list). Values are strictly masked."""
    findings, errors = [], []
    try:
        if not isinstance(text, str):
            raise TypeError("text must be str")
        seen = set()
        for lineno, line in enumerate(text.splitlines(), start=1):
            matched_spans = []
            for rule, sev, pat in PATTERNS:
                for m in pat.finditer(line):
                    raw_hit = m.group(1) if m.lastindex else m.group(0)
                    if rule == "conn_string_password" and PLACEHOLDER_RE.search(raw_hit):
                        continue
                    if rule == "uri_with_password" and PLACEHOLDER_RE.search(raw_hit):
                        continue
                    matched_spans.append((m.start(), m.end()))
                    key = (source, lineno, rule, mask_secret(raw_hit))
                    if key in seen:
                        continue
                    seen.add(key)
                    findings.append({
                        "kind": "FINDING",
                        "rule": rule,
                        "severity": sev,
                        "file": source,
                        "line": lineno,
                        "masked": mask_secret(raw_hit),
                    })
            for em in ENTROPY_ASSIGN_RE.finditer(line):
                kname, val = em.group(1) or "", em.group(2)
                if _is_high_entropy_candidate(kname, val):
                    # Dedupe by span overlap only (do not skip a second secret later on the same line)
                    vs, ve = em.start(2), em.end(2)
                    if any(vs < me and ve > ms for ms, me in matched_spans):
                        continue
                    masked = mask_secret(val)
                    key = (source, lineno, "high_entropy_string", masked)
                    if key in seen:
                        continue
                    seen.add(key)
                    findings.append({
                        "kind": "FINDING",
                        "rule": "high_entropy_string",
                        "severity": "medium",
                        "file": source,
                        "line": lineno,
                        "masked": masked,
                    })
    except BaseException as e:
        errors.append({
            "kind": "ERROR",
            "rule": "scan_error",
            "file": source,
            "line": 0,
            "message": f"{type(e).__name__}: scan failure",
        })
    return findings, errors


def scan_file(path):
    """Scan a single file safely. Unreadable/oversized/binary failures return ERROR, never clean."""
    p = Path(path)
    src = str(p)
    try:
        if not p.exists():
            return [], [{"kind": "ERROR", "rule": "file_missing", "file": src, "line": 0, "message": "file does not exist"}]
        if not p.is_file():
            return [], [{"kind": "ERROR", "rule": "not_a_file", "file": src, "line": 0, "message": "path is not a regular file"}]
        size = p.stat().st_size
        if size > MAX_FILE_BYTES:
            return [], [{"kind": "ERROR", "rule": "file_too_large", "file": src, "line": 0, "message": f"file exceeds {MAX_FILE_BYTES} bytes"}]
        raw = p.read_bytes()
        if b"\x00" in raw[:4096]:
            return [], [{"kind": "ERROR", "rule": "binary_file", "file": src, "line": 0, "message": "binary file not scannable as text"}]
        text = raw.decode("utf-8", errors="strict")
    except BaseException as e:
        return [], [{"kind": "ERROR", "rule": "read_error", "file": src, "line": 0, "message": f"{type(e).__name__}: unreadable file"}]
    return scan_text(text, source=src)


def scan_path(target, skip_dirs=None):
    """Scan file or recursively scan directory. Returns (findings, errors)."""
    p = Path(target)
    if not p.exists():
        return [], [{"kind": "ERROR", "rule": "path_missing", "file": str(p), "line": 0, "message": "path does not exist"}]
    if p.is_file():
        return scan_file(p)
    if not p.is_dir():
        return [], [{"kind": "ERROR", "rule": "unsupported_special_file", "file": str(p), "line": 0, "message": "target is neither a regular file nor a directory"}]
    skip = SKIP_DIRS if skip_dirs is None else set(skip_dirs)
    all_f, all_e = [], []
    try:
        for dirpath, dirnames, filenames in os.walk(p):
            dirnames[:] = sorted(d for d in dirnames if d not in skip)
            for fn in sorted(filenames):
                fp = Path(dirpath) / fn
                if fp.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".woff", ".woff2", ".ttf", ".pyc", ".exe", ".dll"}:
                    continue
                f, e = scan_file(fp)
                all_f.extend(f)
                all_e.extend(e)
    except BaseException as e:
        all_e.append({"kind": "ERROR", "rule": "walk_error", "file": str(p), "line": 0, "message": f"{type(e).__name__}: directory scan failed"})
    return all_f, all_e


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="files or directories to scan")
    ap.add_argument("--json", action="store_true", help="emit JSON report")
    ap.add_argument("--fail-on-finding", action="store_true", help="exit 1 on findings (default behavior when findings exist)")
    a = ap.parse_args(argv)

    findings, errors = [], []
    for target in a.paths:
        f, e = scan_path(target)
        findings.extend(f)
        errors.extend(e)

    status = "ERROR" if errors else ("FAIL" if findings else "PASS")
    if a.json:
        print(json.dumps({"status": status, "findings_count": len(findings), "errors_count": len(errors), "findings": findings, "errors": errors}, indent=2))
    else:
        for f in findings:
            print(f"FINDING [{f['severity']}] {f['rule']} {f['masked']} at {f['file']}:{f['line']}")
        for e in errors:
            print(f"ERROR   {e['rule']} at {e['file']}:{e['line']} - {e['message']}")
        print(f"secretscan: {status} ({len(findings)} finding(s), {len(errors)} error(s))")

    if errors:
        return 2
    if findings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
