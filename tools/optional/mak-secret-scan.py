#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak-secret-scan: stdlib-only CLI wrapper around tools/mak_secretscan.py.

Reports strictly MASKED findings (never raw secret values). Fails closed: missing paths,
symlinks, unreadable files, oversized/binary files, or scanner errors return ERROR (exit 2),
never a clean PASS.

Limitation: scans working files only (does NOT inspect git history; pair with gitleaks).
Exit codes: 0 = PASS, 1 = FAIL (findings), 2 = ERROR / CAN'T VERIFY.
"""
import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path

PLATFORM_TOOLS = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("mak_secretscan", PLATFORM_TOOLS / "mak_secretscan.py")
mak_secretscan = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mak_secretscan)

DEFAULT_SKIP_DIRS = set(mak_secretscan.SKIP_DIRS) | {".venv", "venv", "dist", "build", ".next", "bin", "obj"}
BINARY_SKIP_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".ico", ".pdf",
    ".zip", ".tar", ".gz", ".woff", ".woff2", ".ttf", ".eot", ".pyc", ".exe", ".dll",
}


def scan_target(target, skip_dirs, exclude_exts):
    p = Path(target)
    if p.is_symlink():
        return [], [{"kind": "ERROR", "rule": "symlink_rejected", "file": str(p), "line": 0, "message": "symlinks are not traversed"}]
    if not p.exists():
        return [], [{"kind": "ERROR", "rule": "path_missing", "file": str(p), "line": 0, "message": "path does not exist"}]
    if p.is_file():
        return mak_secretscan.scan_file(p)
    if not p.is_dir():
        return [], [{"kind": "ERROR", "rule": "unsupported_special_file", "file": str(p), "line": 0, "message": "not a regular file or directory"}]
    findings, errors = [], []
    root_res = p.resolve()
    try:
        def _on_walk_err(exc):
            errors.append({"kind": "ERROR", "rule": "walk_error", "file": str(getattr(exc, "filename", p)), "line": 0, "message": f"{type(exc).__name__}: unreadable directory (CAN'T VERIFY)"})

        for dirpath, dirnames, filenames in os.walk(p, followlinks=False, onerror=_on_walk_err):
            kept = []
            for d in sorted(dirnames):
                dp = Path(dirpath) / d
                if d in skip_dirs:
                    continue
                if dp.is_symlink():
                    errors.append({"kind": "ERROR", "rule": "symlink_dir_skipped", "file": str(dp), "line": 0, "message": "symlink directory not scanned (CAN'T VERIFY)"})
                    continue
                kept.append(d)
            dirnames[:] = kept
            for fn in sorted(filenames):
                fp = Path(dirpath) / fn
                if fp.is_symlink():
                    errors.append({"kind": "ERROR", "rule": "symlink_file_skipped", "file": str(fp), "line": 0, "message": "symlink file not scanned (CAN'T VERIFY)"})
                    continue
                try:
                    fp.resolve().relative_to(root_res)
                except ValueError:
                    errors.append({"kind": "ERROR", "rule": "escape_rejected", "file": str(fp), "line": 0, "message": "path escapes scan root"})
                    continue
                if fp.suffix.lower() in exclude_exts:
                    continue
                f, e = mak_secretscan.scan_file(fp)
                findings.extend(f)
                errors.extend(e)
    except BaseException as exc:
        errors.append({"kind": "ERROR", "rule": "walk_error", "file": str(p), "line": 0, "message": f"{type(exc).__name__}: directory walk failed"})
    return findings, errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="files or directories to scan (read-only)")
    ap.add_argument("--skip-dir", action="append", default=[], help="additional directory name to skip")
    ap.add_argument("--exclude-ext", action="append", default=[], help="additional lowercase extension to skip (e.g. .map)")
    ap.add_argument("--json", action="store_true", help="emit JSON output")
    a = ap.parse_args(argv)

    skip_dirs = DEFAULT_SKIP_DIRS | {d.strip() for d in a.skip_dir if d.strip()}
    exclude_exts = BINARY_SKIP_EXTS | {
        (x.lower() if x.startswith(".") else "." + x.lower())
        for x in a.exclude_ext if x.strip()
    }

    all_f, all_e = [], []
    for t in a.paths:
        f, e = scan_target(t, skip_dirs=skip_dirs, exclude_exts=exclude_exts)
        all_f.extend(f)
        all_e.extend(e)

    status = "ERROR" if all_e else ("FAIL" if all_f else "PASS")
    payload = {
        "tool": "mak-secret-scan",
        "status": status,
        "findings_count": len(all_f),
        "errors_count": len(all_e),
        "findings": all_f,
        "errors": all_e,
        "note": "Working-tree scan only; git history is NOT scanned (pair with gitleaks). Suffix-based binary skips apply. Masking via tools/mak_secretscan.py (first 4 chars + *** for >=12 chars, **** otherwise).",
    }
    if a.json:
        print(json.dumps(payload, indent=2))
    else:
        for f in all_f:
            print(f"FINDING [{f['severity']}] {f['rule']} {f['masked']} at {f['file']}:{f['line']}")
        for e in all_e:
            print(f"ERROR   {e['rule']} at {e['file']}:{e['line']} - {e['message']}")
        print(f"mak-secret-scan: {status} ({len(all_f)} finding(s), {len(all_e)} error(s))")

    return {"PASS": 0, "FAIL": 1, "ERROR": 2}[status]


if __name__ == "__main__":
    sys.exit(main())
