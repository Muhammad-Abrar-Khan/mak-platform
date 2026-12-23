# -*- coding: utf-8 -*-
"""Timestamped backup of AI-tool configuration, outside the platform repo.

Copies only non-secret configuration. Excludes credentials, history, sessions,
caches and runtime state. Writes a manifest with SHA-256 hashes.
Never modifies the sources. Usage: python backup-config.py [--out DIR]
"""
import argparse, fnmatch, hashlib, json, os, shutil, sys, time

HOME = os.environ.get("USERPROFILE") or os.path.expanduser("~")
DEFAULT_OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".backups")

# (source, kind) ; directories are copied recursively with the exclusions below
SOURCES = [
    (os.path.join(HOME, ".claude", "settings.json"), "file"),
    (os.path.join(HOME, ".claude", "CLAUDE.md"), "file"),
    (os.path.join(HOME, ".claude", "rules"), "dir"),
    (os.path.join(HOME, ".claude", "skills"), "dir"),
    (os.path.join(HOME, ".claude", "agents"), "dir"),
    (os.path.join(HOME, ".claude", "plugins", "installed_plugins.json"), "file"),
    (os.path.join(HOME, ".claude", "plugins", "known_marketplaces.json"), "file"),
    (os.path.join(HOME, ".gemini", "GEMINI.md"), "file"),
    (os.path.join(HOME, ".gemini", "AGENTS.md"), "file"),
    (os.path.join(HOME, ".gemini", "config"), "dir"),
    (os.path.join(HOME, ".gemini", "skills"), "dir"),
    (os.path.join(HOME, ".gemini", "antigravity", "mcp"), "dir"),
]
SECRET_PATTERNS = [".env", ".env.*", "*.pem", "*.key", "id_rsa*", "*token*", "*credential*", "*secret*", "*.pfx", "*.p12"]
SKIP_DIRS = {"node_modules", ".git", "cache", "Cache", "logs", "__pycache__"}
SENSITIVE_KEY_PARTS = ("token", "secret", "password", "apikey", "api_key", "authorization", "oauth")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_secret(name):
    n = name.lower()
    return any(fnmatch.fnmatch(n, p) for p in SECRET_PATTERNS)


def copy_file(src, dst, manifest, skipped):
    if is_secret(os.path.basename(src)):
        skipped.append({"path": src, "reason": "secret-like filename"}); return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    manifest.append({"source": src, "backup": dst, "sha256": sha(src), "bytes": os.path.getsize(src)})


def redact(o):
    if isinstance(o, dict):
        return {k: ("<redacted>" if any(s in k.lower() for s in SENSITIVE_KEY_PARTS) else redact(v)) for k, v in o.items()}
    if isinstance(o, list):
        return [redact(x) for x in o]
    return o


def mcp_extract(out_dir):
    """Names-only extract of MCP registration from ~/.claude.json (the full file is NOT copied)."""
    p = os.path.join(HOME, ".claude.json")
    if not os.path.exists(p):
        return None
    d = json.load(open(p, encoding="utf-8"))
    ex = {"user_mcpServers": redact(d.get("mcpServers") or {}), "projects": {}}
    for proj, v in (d.get("projects") or {}).items():
        if v.get("mcpServers") or v.get("enabledMcpjsonServers") or v.get("disabledMcpjsonServers"):
            ex["projects"][proj] = {"mcpServers": redact(v.get("mcpServers") or {}),
                                    "enabledMcpjsonServers": v.get("enabledMcpjsonServers"), "disabledMcpjsonServers": v.get("disabledMcpjsonServers")}
    dst = os.path.join(out_dir, "claude.json.mcp-extract.json")
    json.dump(ex, open(dst, "w", encoding="utf-8"), indent=2)
    return dst


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=DEFAULT_OUT); a = ap.parse_args()
    ts = time.strftime("%Y%m%d-%H%M%S")
    out = os.path.join(a.out, ts); os.makedirs(out, exist_ok=True)
    manifest, skipped = [], []
    for src, kind in SOURCES:
        if not os.path.exists(src):
            skipped.append({"path": src, "reason": "absent"}); continue
        rel = os.path.relpath(src, HOME)
        if kind == "file":
            copy_file(src, os.path.join(out, "home", rel), manifest, skipped)
        else:
            for dp, dn, fn in os.walk(src):
                dn[:] = [d for d in dn if d not in SKIP_DIRS]
                for f in fn:
                    s = os.path.join(dp, f)
                    copy_file(s, os.path.join(out, "home", os.path.relpath(s, HOME)), manifest, skipped)
    ex = mcp_extract(out)
    json.dump({"created": ts, "home": HOME, "files": manifest, "skipped": skipped, "mcp_extract": ex,
               "note": "Credentials, history, sessions and caches are intentionally excluded. ~/.claude.json is not copied in full."},
              open(os.path.join(out, "backup-manifest.json"), "w", encoding="utf-8"), indent=2)
    print(f"backup: {out}\nfiles: {len(manifest)}  skipped: {len(skipped)}  bytes: {sum(m['bytes'] for m in manifest):,}")
    for s in skipped:
        print("  skipped:", s["path"], "-", s["reason"])


if __name__ == "__main__":
    main()
