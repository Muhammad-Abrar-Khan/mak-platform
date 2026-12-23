#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Install pinned, checksum-verified security CLIs in isolation. Idempotent. Never touches project repos.

  python tools/install-security-tools.py            # dry run (prints plan)
  python tools/install-security-tools.py --apply

- semgrep, pre-commit: dedicated venvs under %USERPROFILE%\\.ai-platform\\venvs (no global site-packages changes);
  the main wheel's SHA-256 is compared with the digest PyPI publishes before installing.
- gitleaks: official GitHub release zip, SHA-256 checked against the release's checksums file.
- shims go to %USERPROFILE%\\.local\\bin (already on PATH). Semgrep shim forces metrics off.
No other repository, hook, config or git state is modified.
"""
import argparse, hashlib, io, json, os, subprocess, sys, tempfile, urllib.request, zipfile
from pathlib import Path

HOME = Path(os.environ.get("USERPROFILE") or Path.home())
VENVS = HOME / ".ai-platform" / "venvs"
BIN = HOME / ".local" / "bin"
REG = Path(__file__).resolve().parent.parent / "registry" / "installed-tools.json"
PIN = {"semgrep": "1.185.0", "pre-commit": "4.7.0", "gitleaks": "8.30.1"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ai-platform-installer"}), timeout=120).read()


def sha(b): return hashlib.sha256(b).hexdigest()


def pypi_digest_for(pkg, ver, prefer):
    d = json.loads(get(f"https://pypi.org/pypi/{pkg}/{ver}/json"))
    for f in d["urls"]:
        if prefer(f["filename"]): return f["filename"], f["digests"]["sha256"]
    raise SystemExit(f"no matching file for {pkg} {ver}")


def venv_install(pkg, ver, prefer, exe, apply):
    vdir = VENVS / pkg
    fname, want = pypi_digest_for(pkg, ver, prefer)
    print(f"[{pkg}] pin {ver}; PyPI file {fname}; sha256 {want[:16]}...")
    if not apply: return None
    VENVS.mkdir(parents=True, exist_ok=True)
    if not (vdir / "Scripts" / "python.exe").exists(): subprocess.run([sys.executable, "-m", "venv", str(vdir)], check=True)
    py = str(vdir / "Scripts" / "python.exe")
    with tempfile.TemporaryDirectory() as t:
        subprocess.run([py, "-m", "pip", "download", f"{pkg}=={ver}", "--no-deps", "-d", t, "-q", "--only-binary=:all:"], check=True)
        got = {p.name: sha(p.read_bytes()) for p in Path(t).iterdir()}
        if got.get(fname) != want and not any(v == want for v in got.values()):
            raise SystemExit(f"CHECKSUM MISMATCH for {pkg}: {got} != {want}")
        print(f"[{pkg}] checksum verified against PyPI digest")
    subprocess.run([py, "-m", "pip", "install", f"{pkg}=={ver}", "-q", "--disable-pip-version-check"], check=True)
    freeze = subprocess.run([py, "-m", "pip", "freeze"], capture_output=True, text=True).stdout.splitlines()
    return {"venv": str(vdir), "exe": str(vdir / "Scripts" / exe), "freeze": freeze}


def shim(name, target, env=None):
    BIN.mkdir(parents=True, exist_ok=True)
    lines = ["@echo off"] + [f"set {k}={v}" for k, v in (env or {}).items()] + [f'"{target}" %*']
    (BIN / f"{name}.cmd").write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")


def gitleaks(apply):
    ver = PIN["gitleaks"]; base = f"https://github.com/gitleaks/gitleaks/releases/download/v{ver}"
    zname, cname = f"gitleaks_{ver}_windows_x64.zip", f"gitleaks_{ver}_checksums.txt"
    print(f"[gitleaks] pin {ver}; {zname}")
    if not apply: return None
    z, c = get(f"{base}/{zname}"), get(f"{base}/{cname}").decode()
    want = next(l.split()[0] for l in c.splitlines() if l.strip().endswith(zname))
    if sha(z) != want: raise SystemExit(f"CHECKSUM MISMATCH gitleaks: {sha(z)} != {want}")
    print("[gitleaks] checksum verified against release checksums file")
    BIN.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(z)) as zf:
        data = zf.read("gitleaks.exe")
    (BIN / "gitleaks.exe").write_bytes(data)
    return {"exe": str(BIN / "gitleaks.exe"), "zip_sha256": want, "exe_sha256": sha(data)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--apply", action="store_true"); a = ap.parse_args()
    out = {}
    out["semgrep"] = venv_install("semgrep", PIN["semgrep"], lambda n: n.endswith("win_amd64.whl"), "semgrep.exe", a.apply)
    out["pre-commit"] = venv_install("pre-commit", PIN["pre-commit"], lambda n: n.endswith("none-any.whl"), "pre-commit.exe", a.apply)
    out["gitleaks"] = gitleaks(a.apply)
    if not a.apply: print("dry run: nothing installed"); return 0
    if out["semgrep"]: shim("semgrep", out["semgrep"]["exe"], {"SEMGREP_SEND_METRICS": "off", "SEMGREP_ENABLE_VERSION_CHECK": "0", "PYTHONUTF8": "1"})
    if out["pre-commit"]: shim("pre-commit", out["pre-commit"]["exe"])
    REG.parent.mkdir(exist_ok=True)
    REG.write_text(json.dumps({"pins": PIN, "installed": {k: {kk: vv for kk, vv in (v or {}).items() if kk != "freeze"} for k, v in out.items()},
                               "freeze": {k: (v or {}).get("freeze") for k, v in out.items() if k != "gitleaks"}}, indent=2), encoding="utf-8")
    print("installed; shims in", BIN); return 0


if __name__ == "__main__":
    sys.exit(main())
