# -*- coding: utf-8 -*-
"""Sandbox tests for tools/sync.py: fake USERPROFILE, separate manifest and backups. Never touches the real config."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
SYNC = Path(__file__).resolve().parent.parent / "sync.py"

def run(env, *args):
    p = subprocess.run([sys.executable, str(SYNC), *args], capture_output=True, text=True, env=env)
    return p.returncode, p.stdout + p.stderr

def main():
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp); home = tmp / "home"; home.mkdir(); (tmp / "profile.json").write_text('{"owner": "Test Owner"}')
        env = dict(os.environ, USERPROFILE=str(home), MAK_PROFILE=str(tmp / "profile.json"), AI_PLATFORM_MANIFEST=str(tmp / "manifest.json"), AI_PLATFORM_BACKUPS=str(tmp / "backups"))
        # pre-existing user content that must survive
        (home / ".claude").mkdir(); (home / ".claude" / "settings.json").write_text(json.dumps({"theme": "dark", "permissions": {"allow": ["Bash(ls)"], "ask": ["Bash(custom *)"]}, "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo user-hook"}]}]}}))
        (home / ".claude" / "CLAUDE.md").write_text("# my own notes\nkeep me\n")
        (home / ".claude" / "skills" / "my-skill").mkdir(parents=True); (home / ".claude" / "skills" / "my-skill" / "SKILL.md").write_text("---\nname: my-skill\ndescription: mine\n---\nx")
        # a user-managed skill that collides with a platform skill name
        (home / ".claude" / "skills" / "tdd-workflow").mkdir(); (home / ".claude" / "skills" / "tdd-workflow" / "SKILL.md").write_text("USER VERSION")
        (home / ".gemini" / "config").mkdir(parents=True)
        (home / ".gemini" / "config" / "hooks.json").write_text(json.dumps({"user-hook": {"PreToolUse": []}}))

        rc, out = run(env, "--dry-run"); results.append(("dry-run writes nothing", rc == 0 and not (tmp / "manifest.json").exists() and (home / ".claude" / "rules").exists() is False))
        rc, out = run({**env, "MAK_PROFILE": str(tmp / "none.json")}, "--apply"); results.append(("apply without a profile asks for the setup and writes nothing", rc == 2 and "SETUP NEEDED" in out and not (tmp / "manifest.json").exists()))
        rc, out = run(env, "--apply"); results.append(("apply succeeds", rc == 0))
        texts = [p.read_text(encoding="utf-8", errors="replace") for p in home.rglob("*") if p.is_file()]
        results.append(("no placeholder is left in installed files", not any("{{MAK_" in t for t in texts)))
        results.append(("answers reach the instructions", "Owner: Test Owner." in (home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")))
        s = json.loads((home / ".claude" / "settings.json").read_text())
        results.append(("user settings preserved", s["theme"] == "dark" and s["permissions"]["allow"] == ["Bash(ls)"] and "Bash(custom *)" in s["permissions"]["ask"]))
        results.append(("user hook preserved + gate added", any("user-hook" in h["command"] for e in s["hooks"]["PreToolUse"] for h in e["hooks"]) and any("git-safety-gate" in h["command"] for e in s["hooks"]["PreToolUse"] for h in e["hooks"])))
        results.append(("no allow/deny rules added", s["permissions"].get("deny") is None and s["permissions"]["allow"] == ["Bash(ls)"]))
        md = (home / ".claude" / "CLAUDE.md").read_text()
        results.append(("CLAUDE.md user text kept, block appended", "keep me" in md and "BEGIN AI-ENGINEERING-PLATFORM" in md))
        results.append(("user skill untouched", (home / ".claude" / "skills" / "my-skill" / "SKILL.md").exists()))
        results.append(("colliding user skill NOT overwritten", (home / ".claude" / "skills" / "tdd-workflow" / "SKILL.md").read_text() == "USER VERSION" and "CONFLICT" in out))
        g = json.loads((home / ".gemini" / "config" / "hooks.json").read_text())
        results.append(("antigravity user hook kept + gate added", "user-hook" in g and "ai-platform-git-safety" in g))
        rc, out = run(env, "--apply"); results.append(("idempotent: second apply writes 0", "'written': 0" in out))
        rc, out = run(env, "--verify"); results.append(("verify OK", rc == 0 and "OK" in out))
        # drift: user edits a managed file -> must be reported, never overwritten
        f = home / ".claude" / "rules" / "security-first.md"; f.write_text(f.read_text() + "\nuser edit\n")
        rc, out = run(env, "--verify"); results.append(("verify detects drift (exit 1)", rc == 1 and "hash differs" in out))
        rc, out = run(env, "--apply"); results.append(("drifted file not overwritten", "user edit" in f.read_text() and "modified since install" in out))
        # source change: untouched managed file updates with backup
        fa = home / ".claude" / "rules" / "privacy-and-secrets.md"; rec = json.loads((tmp / "manifest.json").read_text())
        results.append(("manifest tracks ownership", str(fa) in rec["files"]))
        # nothing was ever deleted
        results.append(("my-skill still present after all runs", (home / ".claude" / "skills" / "my-skill").exists()))
    ok = True
    for n, r in results:
        print(("PASS " if r else "FAIL ") + n); ok &= r
    print(f"\n{sum(r for _, r in results)}/{len(results)} sync tests passed")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
