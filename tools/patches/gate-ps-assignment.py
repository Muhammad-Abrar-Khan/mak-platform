#!/usr/bin/env python3
"""Owner-run patch: stop git-safety-gate asking on plain PowerShell variable assignments.

Bug: `$w='D:\\path'; git -C $w status` -> ask ("command name comes from a variable").
Fix: a segment that is only `$name = <literal>` adds no risk; an assignment whose right side runs
code ($(...), backtick, &, iex, Invoke-...) still asks. Commands that USE the variable are classified normally
(e.g. `git -C $w push` still asks).

Usage:  python tools/patches/gate-ps-assignment.py [--target PATH]
Backs up the gate, applies, runs the gate test suite and checks; restores the backup if anything fails.
"""
import argparse, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ANCHOR = '    if cmd.startswith("$") or cmd.startswith("%") or cmd.startswith("@("):\n'
INSERT = (
    '    am = re.match(r"^\\$[A-Za-z_][\\w:]*\\s*=(.*)$", cmd, re.S)\n'
    '    if am or (re.match(r"^\\$[A-Za-z_][\\w:]*$", cmd) and args[:1] == ["="]):  # PowerShell assignment\n'
    '        rhs = " ".join(([am.group(1)] if am else []) + (args if am else args[1:]))\n'
    '        if re.search(r"\\$\\(|`|&|\\b(iex|invoke-\\w+|start-process)\\b", rhs, re.I):\n'
    '            return ASK, "variable assigned from a command; cannot classify"\n'
    '        return best  # plain literal assignment: no action in this segment\n'
)
CHECKS = [  # (command, expected verdict)
    ("$w='D:\\x'; git -C $w status --short", "allow"),
    ("$w = 'D:\\x'; Test-Path $w", "allow"),
    ("$w='D:\\x'; git -C $w push", "ask"),
    ("$w='D:\\x'; git -C $w commit -m x", "ask"),
    ("$x = $(git push)", "ask"),
    ("$x = & git push", "ask"),
    ("& $w status", "ask"),
    ("$cmd push", "ask"),
]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--target", default=str(ROOT / "tools" / "git-safety-gate.py"))
    gate = Path(ap.parse_args().target)
    src = gate.read_text(encoding="utf-8")
    if "PowerShell assignment" in src:
        print("already patched"); return 0
    if src.count(ANCHOR) != 1:
        print("anchor not found exactly once; gate changed, not patching"); return 1
    bak = gate.with_name(gate.name + f".bak-{time.strftime('%Y%m%d-%H%M%S')}")
    shutil.copy2(gate, bak)
    gate.write_text(src.replace(ANCHOR, INSERT + ANCHOR), encoding="utf-8")
    ok = True
    for c, want in CHECKS:
        out = subprocess.run([sys.executable, str(gate), "--classify", c], capture_output=True, text=True).stdout.strip()
        good = out.split("\t")[0] == want; ok &= good
        print(("PASS " if good else "FAIL ") + f"{want:5} {c}   -> {out}")
    if gate.resolve() == (ROOT / "tools" / "git-safety-gate.py").resolve():
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "tests" / "test_git_safety_gate.py")], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[0] if r.stdout else r.stderr)
        ok &= "226/226" in r.stdout or "passed" in r.stdout.splitlines()[0] and r.stdout.splitlines()[0].split()[2].split("/")[0] == r.stdout.splitlines()[0].split()[2].split("/")[1]
    if not ok:
        shutil.copy2(bak, gate); print(f"FAILED: restored original from {bak}"); return 1
    print(f"patched OK; backup: {bak}"); return 0


if __name__ == "__main__":
    sys.exit(main())
