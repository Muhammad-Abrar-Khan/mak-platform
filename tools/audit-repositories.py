#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit (and optionally protect) the owned git repositories. Local-only; never commits or pushes.

  python tools/audit-repositories.py                 # read-only audit -> reports/repository-audit.{json,md}
  python tools/audit-repositories.py --apply-excludes  # write a managed block into each repo's .git/info/exclude

Only read-only git commands are used for the audit. --apply-excludes writes ONLY to the repository's
info/exclude (never .gitignore, never tracked files), skips patterns that match tracked files, records
existing untracked AI files with a classification, and proves afterwards that HEAD, tracked state and the
tracked-file list are unchanged. Idempotent. Never moves or deletes anything.
"""
import argparse, hashlib, json, os, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INVENTORY = Path(os.environ.get("AI_PLATFORM_REPO_INVENTORY", ROOT / "local" / "local-repositories.json"))
BEGIN = "# BEGIN MAK GLOBAL AI LOCAL-ONLY CONFIG"
END = "# END MAK GLOBAL AI LOCAL-ONLY CONFIG"
# candidate machine-local patterns (root-anchored). .pre-commit-config.yaml and docs/ai/ are deliberately NOT here.
PATTERNS = ["/CLAUDE.md", "/CLAUDE.local.md", "/AGENTS.md", "/GEMINI.md", "/.claude/", "/.agents/", "/.agent/", "/.gemini/", "/.work/"]


def git(repo, *args, check=False):
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout if p.returncode == 0 else (p.stdout if not check else "")


def classify(path, repo):
    p = path.lower()
    if p.endswith("ecc-install-state.json") or "/.agents/" in "/" + p and (repo / path.split("/")[0] / "ecc-install-state.json").exists(): return "ECC install (tool-generated)"
    if p.startswith(".claude/") and "settings.local" in p: return "Claude local settings (machine-local)"
    if p.startswith((".claude/", ".gemini/")): return "AI tool state/config"
    if p in ("claude.md", "agents.md", "gemini.md") or p.startswith((".agents/", ".agent/")): return "agent instructions/config (user- or tool-authored; review)"
    return "other"


def snapshot(repo):
    st = git(repo, "status", "--porcelain=v2", "--branch")
    tracked = git(repo, "ls-files")
    lines = st.splitlines()
    mod = [l for l in lines if l[:1] in "12u"]
    unt = [l[2:] for l in lines if l.startswith("? ")]
    return {"head": git(repo, "rev-parse", "HEAD").strip(), "branch": next((l.split(" ", 2)[2] for l in lines if l.startswith("# branch.head")), ""),
            "tracked_changes": len(mod), "tracked_changes_sha": hashlib.sha256("\n".join(sorted(mod)).encode()).hexdigest(),
            "untracked": unt, "ls_files_sha": hashlib.sha256(tracked.encode()).hexdigest(), "tracked_count": len(tracked.splitlines())}


def audit_one(repo, apply):
    r = {"path": str(repo)}
    if not repo.exists(): return {**r, "status": "MISSING", "note": "directory not found"}
    top = git(repo, "rev-parse", "--show-toplevel").strip().replace("/", "\\")
    if not top: return {**r, "status": "NOT_A_REPO"}
    r["git_root"] = top; r["git_root_matches"] = os.path.normcase(top) == os.path.normcase(str(repo))
    dotgit = repo / ".git"
    r["kind"] = "normal" if dotgit.is_dir() else ("worktree-or-submodule" if dotgit.is_file() else "unknown")
    if git(repo, "rev-parse", "--is-bare-repository").strip() == "true": r["kind"] = "bare"
    excl = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-path", "info/exclude").strip())
    r["exclude_file"] = str(excl)
    gi = repo / ".gitignore"; r["gitignore_exists"] = gi.exists()
    r["exclude_has_block"] = excl.exists() and BEGIN in excl.read_text(encoding="utf-8", errors="replace")
    tracked_ai = [f for f in git(repo, "ls-files").splitlines() if re.match(r"^(CLAUDE\.md|CLAUDE\.local\.md|AGENTS\.md|GEMINI\.md|\.claude/|\.agents/|\.agent/|\.gemini/|\.pre-commit-config\.yaml|docs/ai/)", f)]
    r["tracked_ai_files"] = tracked_ai[:40]; r["tracked_ai_count"] = len(tracked_ai)
    before = snapshot(repo); r["before"] = {k: v for k, v in before.items() if k != "untracked"}; r["branch"] = before["branch"]
    r["existing_untracked_ai"] = [{"path": u, "class": classify(u, repo)} for u in before["untracked"] if re.match(r"^(CLAUDE|AGENTS|GEMINI)\.|^\.(claude|agents?|gemini)/", u)]
    chosen, skipped = [], []
    for pat in PATTERNS:
        prefix = pat.strip("/")
        tracked_match = any(f == prefix or f.startswith(prefix.rstrip("/") + "/") for f in git(repo, "ls-files").splitlines()) if prefix else False
        (skipped if tracked_match else chosen).append(pat)
    r["patterns_to_exclude"], r["patterns_skipped_tracked"] = chosen, skipped
    if apply:
        block = "\n".join([BEGIN, "# machine-local AI configuration; managed by tools/audit-repositories.py", *chosen, END]) + "\n"
        old = excl.read_text(encoding="utf-8", errors="replace") if excl.exists() else ""
        if BEGIN in old: new = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", lambda _: block, old, flags=re.S)
        else: new = (old.rstrip("\n") + "\n\n" if old.strip() else "") + block
        if new != old:
            excl.parent.mkdir(parents=True, exist_ok=True); tmp = excl.with_name("exclude.tmp-platform"); tmp.write_text(new, encoding="utf-8"); os.replace(tmp, excl); r["exclude_written"] = True
        else: r["exclude_written"] = False
        after = snapshot(repo)
        r["after"] = {k: v for k, v in after.items() if k != "untracked"}
        r["tracked_state_unchanged"] = all(before[k] == after[k] for k in ("head", "tracked_changes", "tracked_changes_sha", "ls_files_sha", "tracked_count"))
        r["newly_hidden_untracked"] = sorted(set(before["untracked"]) - set(after["untracked"]))
        probes = {}
        for pat in chosen:
            probe = pat.strip("/") + ("x" if not pat.endswith("/") and False else "")
            sample = (pat.strip("/") + "/settings.local.json") if pat.endswith("/") else pat.strip("/")
            probes[pat] = bool(git(repo, "check-ignore", sample).strip())
        r["ignored_probe"] = probes
    r["status"] = "OK"
    return r


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--apply-excludes", action="store_true"); a = ap.parse_args()
    inv = json.loads(INVENTORY.read_text(encoding="utf-8"))["items"]
    own = [i for i in inv if i.get("ownership") == "own"]
    rows = [audit_one(Path(i["local_path"]), a.apply_excludes) for i in sorted(own, key=lambda x: x["local_path"].lower())]
    stamp = time.strftime("%Y%m%d-%H%M%S"); mode = "apply" if a.apply_excludes else "audit"
    out = {"generated": stamp, "mode": mode, "inventory": str(INVENTORY), "owned_repositories": len(own), "results": rows}
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / f"repository-{mode}-{stamp}.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    md = [f"# Repository {mode} ({stamp})", "", f"Owned repositories in inventory: {len(own)}. Read-only git only; excludes written to `.git/info/exclude` only when mode=apply.", "",
          "| Repository | Status | Kind | Branch | Tracked AI files | Existing untracked AI | Patterns excluded | Tracked state unchanged |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {Path(r['path']).name} | {r['status']} | {r.get('kind','')} | {r.get('branch','')} | {r.get('tracked_ai_count','')} | {len(r.get('existing_untracked_ai',[]))} | {len(r.get('patterns_to_exclude',[]))}/{len(PATTERNS)} | {r.get('tracked_state_unchanged','n/a')} |")
    (ROOT / "reports" / f"repository-{mode}-{stamp}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    bad = [r for r in rows if r["status"] != "OK" or r.get("tracked_state_unchanged") is False]
    print(f"{mode}: {len(rows)} repos, ok={sum(r['status']=='OK' for r in rows)}, problems={len(bad)}")
    for r in bad: print("  PROBLEM", r["path"], r.get("status"), r.get("tracked_state_unchanged"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
