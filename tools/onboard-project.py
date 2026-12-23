#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""onboard-project: safe, explicit setup for ONE project. Default is a dry run that changes nothing.

  python tools/onboard-project.py <path>                       # detect stack, show what would change
  python tools/onboard-project.py <path> --apply               # add machine-local ignore block to .git/info/exclude (only change)
  python tools/onboard-project.py <path> --apply --repo-map    # also create docs/ai/REPO-MAP.md from the template (a tracked, shareable file: explicit opt-in)
  python tools/onboard-project.py <path> --apply --pre-commit  # also write .pre-commit-config.yaml (tracked file: explicit opt-in); never installs git hooks

Global skills/agents/rules already apply everywhere; nothing is copied into the project. Never commits, never touches tracked files by default.
"""
import argparse, importlib.util, json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("audit_repos", ROOT / "tools" / "audit-repositories.py")
audit = importlib.util.module_from_spec(spec); spec.loader.exec_module(audit)


def detect(p):
    found = []
    for f in list(p.rglob("*.csproj"))[:200] if p.exists() else []:
        if any(x in f.parts for x in ("bin", "obj", "node_modules")): continue
        t = f.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r'Include="(Umbraco\.Cms|Sitecore\.Kernel|Sitecore\.Mvc)"[^>]*?Version="([^"]+)"', t): found.append(f"{m.group(1)} {m.group(2)} ({f.name})")
        for m in re.finditer(r"<TargetFramework>([^<]+)<", t): found.append(f"TFM {m.group(1)} ({f.name})")
    pk = p / "package.json"
    if pk.exists():
        try:
            d = json.loads(pk.read_text(encoding="utf-8")); deps = {**d.get("dependencies", {}), **d.get("devDependencies", {})}
            for k in ("next", "react", "typescript", "vite", "@sitecore-jss/sitecore-jss-react"):
                if k in deps: found.append(f"npm {k} {deps[k]}")
        except Exception: pass
    return sorted(set(found))[:25]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("path"); ap.add_argument("--apply", action="store_true"); ap.add_argument("--repo-map", action="store_true"); ap.add_argument("--pre-commit", action="store_true")
    a = ap.parse_args(); p = Path(a.path).resolve()
    if not p.exists(): print("path not found"); return 1
    print(f"project: {p}\nstack evidence:"); [print("  -", x) for x in detect(p)] or print("  (none detected)")
    skills = []
    ev = " ".join(detect(p)).lower()
    if "umbraco" in ev: skills.append("umbraco-delivery-conventions, cms-content-modeling")
    if "sitecore" in ev: skills.append("sitecore-helix-unicorn, cms-content-modeling")
    if "npm next" in ev or "npm react" in ev: skills.append("nextjs-typescript-engineering")
    if "tfm" in ev: skills.append("dotnet-enterprise-engineering")
    print("relevant global skills (already available, nothing to copy):", "; ".join(skills) or "engineering-rubrics")
    r = audit.audit_one(p, a.apply)
    print(f"git: {r.get('status')}  kind={r.get('kind')}  branch={r.get('branch')}  tracked AI files={r.get('tracked_ai_count')}  existing untracked AI files={len(r.get('existing_untracked_ai', []))}")
    print("local-only patterns:", ", ".join(r.get("patterns_to_exclude", [])), "| skipped (tracked):", ", ".join(r.get("patterns_skipped_tracked", [])) or "none")
    if a.apply:
        print("exclude block written:", r.get("exclude_written"), "| tracked state unchanged:", r.get("tracked_state_unchanged"))
    else:
        print("DRY RUN: nothing changed. Add --apply to write the .git/info/exclude block.")
    if a.repo_map:
        dst = p / "docs" / "ai" / "REPO-MAP.md"; print(("would create " if not a.apply else "creating ") + str(dst) + " (tracked, shareable file)")
        if a.apply and not dst.exists(): dst.parent.mkdir(parents=True, exist_ok=True); dst.write_text((ROOT / "templates" / "repository-map.md").read_text(encoding="utf-8"), encoding="utf-8")
    if a.pre_commit:
        dst = p / ".pre-commit-config.yaml"; print(("would create " if not a.apply else "creating ") + str(dst) + " (tracked; hooks are NOT installed)")
        if a.apply and not dst.exists(): dst.write_text((ROOT / "templates" / "pre-commit-config.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
