#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify-installation: evidence-based status of the platform on this machine (read-only except --measure).

  python tools/verify-installation.py            # checks + status table
  python tools/verify-installation.py --measure  # also writes registry/measurements.json (context-size baseline)

Levels reported per item (never conflated): INSTALLED (files present) / CONFIGURED (settings or hooks present) /
DISCOVERED (the host listed it in this session; set manually below) / TESTED (a test exercised it).
Exit code 1 if any hard check fails.
"""
import argparse, json, os, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("USERPROFILE") or Path.home())
CL, AG = HOME / ".claude", HOME / ".gemini"
rows, bad = [], []


def row(item, level, ok, detail=""):
    rows.append((item, level, "OK" if ok else "FAIL", detail))
    if not ok: bad.append(item)


def fm(path):
    t = Path(path).read_text(encoding="utf-8", errors="replace")
    m = re.match(r"^---\r?\n(.*?)\r?\n---", t, re.S)
    if not m: return {}
    out, cur = {}, None
    for l in m.group(1).splitlines():
        k = re.match(r"^([A-Za-z_-]+):\s*(.*)$", l)
        if k: cur = k.group(1); out[cur] = k.group(2).strip()
        elif cur and l.startswith((" ", "\t")): out[cur] = (out[cur] + " " + l.strip()).strip()
    return out


def run(cmd, **kw):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=120, shell=isinstance(cmd, str), **kw)
    except Exception as e: return subprocess.CompletedProcess(cmd, 1, "", str(e))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--measure", action="store_true"); a = ap.parse_args()
    man = json.loads((ROOT / "registry" / "installed-components.json").read_text(encoding="utf-8")) if (ROOT / "registry" / "installed-components.json").exists() else {"files": {}}
    row("owner profile (tools/mak-setup.py)", "CONFIGURED", (ROOT / "local" / "profile.json").is_file())
    # 1. sync manifest integrity
    r = run([sys.executable, str(ROOT / "tools" / "sync.py"), "--verify"])
    row("sync manifest (all installed files match source hashes)", "INSTALLED", r.returncode == 0, r.stdout.strip().splitlines()[0] if r.stdout.strip() else r.stderr[:80])
    # 2. skills/agents/rules per host
    for host, sk, ag in (("claude", CL / "skills", CL / "agents"), ("antigravity", AG / "config" / "skills", AG / "config" / "plugins" / "ai-engineering-platform" / "agents")):
        mine = {rec["component"] for p, rec in man["files"].items() if rec["host"] == host and rec["kind"] == "skill"}
        broken = [n for n in mine if (fm(sk / n / "SKILL.md").get("name") != n or not fm(sk / n / "SKILL.md").get("description"))]
        row(f"{host}: {len(mine)} platform skills have valid name/description", "INSTALLED", bool(mine) and not broken, f"invalid: {broken}" if broken else "")
        agents = [p for p in ag.glob("*.md")] if ag.exists() else []
        row(f"{host}: {len(agents)} agent definitions present", "INSTALLED", len(agents) >= 16, "")
    row("claude: rules (6) present in ~/.claude/rules", "INSTALLED", len(list((CL / "rules").glob("*.md"))) >= 6)
    # 3. safety configuration
    try:
        s = json.loads((CL / "settings.json").read_text(encoding="utf-8"))
        gate = any("git-safety-gate.py" in h.get("command", "") for e in s.get("hooks", {}).get("PreToolUse", []) for h in e.get("hooks", []))
        no_allow = not any(re.search(r"git (push|commit)|gh pr (create|merge)", x) for x in s.get("permissions", {}).get("allow", []))
        row("claude: PreToolUse git-safety-gate registered", "CONFIGURED", gate)
        row("claude: no allow rule auto-approves commit/push/PR", "CONFIGURED", no_allow)
    except Exception as e: row("claude settings.json readable", "CONFIGURED", False, str(e))
    try:
        h = json.loads((AG / "config" / "hooks.json").read_text(encoding="utf-8"))
        row("antigravity: hooks.json has ai-platform-git-safety", "CONFIGURED", "ai-platform-git-safety" in h)
    except Exception as e: row("antigravity hooks.json readable", "CONFIGURED", False, str(e))
    row("global instruction blocks (CLAUDE.md, GEMINI.md)", "CONFIGURED", all(p.is_file() and "AI-ENGINEERING-PLATFORM" in p.read_text(encoding="utf-8") for p in (CL / "CLAUDE.md", AG / "GEMINI.md")))
    # 4. tested: gate through the real hook command lines
    for host, payload, want in (("claude", {"tool_name": "Bash", "tool_input": {"command": "git -C . push"}}, "ask"), ("antigravity", {"toolCall": {"name": "run_command", "args": {"CommandLine": "cmd /c git commit -m x"}}}, "force_ask")):
        p = subprocess.run([sys.executable, str(ROOT / "tools" / "git-safety-gate.py"), "--host", host], input=json.dumps(payload), capture_output=True, text=True, env={**os.environ, "MAK_OFFICE_DIR": "everywhere"})
        row(f"{host}: gate asks for approval on wrapped push/commit (simulated payload)", "TESTED", want in p.stdout)
    # 5. tools
    for name, cmd in (("semgrep", "semgrep --version"), ("gitleaks", "gitleaks version"), ("pre-commit", "pre-commit --version"), ("docker", "docker --version"), ("dotnet", "dotnet --version"), ("node", "node --version")):
        r = run(cmd); row(f"tool: {name}", "INSTALLED", r.returncode == 0, (r.stdout or r.stderr).strip().splitlines()[-1][:60] if (r.stdout or r.stderr).strip() else "not found")
    # 6. repos protection (uses latest apply report)
    reps = sorted((ROOT / "reports").glob("repository-apply-*.json"))
    if reps:
        d = json.loads(reps[-1].read_text(encoding="utf-8")); res = d["results"]; okr = [x for x in res if x["status"] == "OK"]
        row(f"repositories: {len(okr)}/{len(res)} protected, tracked state unchanged", "TESTED", all(x.get("tracked_state_unchanged") for x in okr) and all(all(x.get("ignored_probe", {}).values()) for x in okr),
            f"missing: {[Path(x['path']).name for x in res if x['status'] != 'OK']}")
    print(f"{'ITEM':78} {'LEVEL':11} RESULT")
    for item, level, res, detail in rows: print(f"{item[:78]:78} {level:11} {res} {detail}")
    print("\nNOT verifiable by script (needs a live host session): Antigravity discovery of skills/agents/hooks at runtime; Claude subagent discovery is verified in a NEW session (/agents).")
    if a.measure:
        def sz(paths): return sum(Path(p).stat().st_size for p in paths if Path(p).exists())
        def desc_bytes(d): return sum(len(fm(f).get("description", "")) + len(fm(f).get("name", "")) for f in d.glob("*/SKILL.md"))
        cl_rules = list((CL / "rules").glob("*.md"))
        m = {"measured_on": time.strftime("%Y-%m-%d %H:%M"), "method": "bytes on disk; tokens are an ESTIMATE (chars/4), not a measurement of the host's real context use",
             "claude": {"global_instruction_bytes": sz([CL / "CLAUDE.md"]) + sz(cl_rules), "rule_files": len(cl_rules), "skills": len(list((CL / "skills").glob("*/SKILL.md"))), "skill_description_bytes": desc_bytes(CL / "skills"),
                        "agents": len(list((CL / "agents").glob("*.md"))), "hooks_registered_by_platform": 1, "plugins_enabled": 1, "mcp_servers_user_scope": 0},
             "antigravity": {"global_instruction_bytes": sz([AG / "GEMINI.md"]), "skills": len(list((AG / "config" / "skills").glob("*/SKILL.md"))), "skill_description_bytes": desc_bytes(AG / "config" / "skills"),
                             "agents": len(list((AG / "config" / "plugins" / "ai-engineering-platform" / "agents").glob("*.md"))), "hooks_registered_by_platform": 1, "mcp_servers": 1}}
        for h in ("claude", "antigravity"): m[h]["always_loaded_tokens_estimate"] = (m[h]["global_instruction_bytes"] + m[h]["skill_description_bytes"]) // 4
        m["note"] = "No before/after comparison exists: no baseline was captured before installation, so no token-saving claim is made. Re-measure after each change; use /context in Claude Code for the real figure."
        (ROOT / "registry" / "measurements.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
        print("\nmeasurements:", json.dumps({k: m[k] for k in ("claude", "antigravity")}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
