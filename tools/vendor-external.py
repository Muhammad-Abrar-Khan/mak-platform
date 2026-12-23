#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Vendor REVIEWED components from pinned external clones into references/<source>/ with provenance.

Reads each source's _clone/ (already checked out at a pinned tag/commit), copies only the
selected skills/agents, converts agents to the platform's neutral format, copies the licence
and writes SOURCE.json (url, owner, licence, tag, commit, per-file hashes, review status).
Never executes anything from the clones. Usage: python tools/vendor-external.py
"""
import hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "references"
TOOL_NEUTRAL = {"read": "read", "grep": "search", "glob": "search", "edit": "edit", "multiedit": "edit", "write": "write",
                "bash": "bash", "powershell": "bash", "webfetch": "web", "websearch": "web"}
TIER = {"opus": "strong", "sonnet": "mid", "haiku": "light"}

SOURCES = [
    {"id": "marketingskills", "clone_rel": "_candidates/marketingskills", "url": "https://github.com/coreyhaines31/marketingskills", "owner": "Corey Haines", "license": "MIT", "tag": None,
     "skills": "seo-audit schema cro copywriting copy-editing conversion-tracking emails programmatic-seo".split(), "agents": [],
     "excluded": {"tools/clis (68 third-party API wrappers)": "not vendored; need vendor API keys", "ai-seo, site-architecture, analytics, content-strategy": "next in line, add on demand", "ads, cold-email, sms, prospecting, community/influencer/PR, revops, pricing, churn, referrals and the rest": "not needed now; add on demand", "social (publishing section)": "says never auto-publish; not vendored"},
     "review": "Static review 2026-11-18: skills are text with references; conversion-tracking has two local Python recipe builders (no network/exec found) plus GTM recipe JSON; no hooks, MCP or telemetry; name==folder for all 53 skills; some SKILL.md very long (load only when triggered).",
     "update_policy": "Manual. Pin by commit; diff and re-review before updating."},
    {"id": "wordpress-agent-skills", "clone_rel": "_candidates/agent-skills", "url": "https://github.com/WordPress/agent-skills", "owner": "WordPress contributors", "license": "GPL-2.0-or-later (verified in LICENSE header). Unmodified copy, redistributed under the same licence", "tag": None,
     "skills": "wordpress-router wp-project-triage wp-plugin-development wp-block-development wp-block-themes wp-rest-api wp-wpcli-and-ops wp-performance wp-phpstan".split(), "agents": [],
     "excluded": {"wp-abilities-*, wp-ability-development": "new WordPress 7 Abilities API; add when a project needs it", "wp-env, wp-playground, blueprint, wp-patterns, wp-interactivity-api, wpds": "optional; add on demand", "wp-plugin-directory-guidelines": "only for wordpress.org submissions", "WooCommerce": "no WooCommerce skill exists in this repo"},
     "review": "Static review 2026-11-18: no hooks, no MCP, no telemetry, no credentials. Scripts are read-only inspectors that spawn local wp-cli (core version/is-installed, option get) against a user-supplied --path/--url. Docs mention curl -I against the user's own site. README says skills were AI-generated then reviewed; they target WordPress 7.0+, check older client sites.",
     "update_policy": "Manual. Pin by commit; diff and re-review before updating."},
    {"id": "umbraco-backoffice-skills-v17", "clone_rel": "_candidates/umbraco-cms-backoffice-skills-v17", "url": "https://github.com/umbraco/umbraco-cms-backoffice-skills (branch v17/main)", "owner": "Umbraco (Phil Whittaker)", "license": "MIT per README; no LICENSE file in repo root", "tag": "v17/main 17.5.2",
     "skills": "umbraco-version-guard umbraco-backoffice umbraco-extension-template umbraco-extension-registry umbraco-entry-point umbraco-dashboard umbraco-property-editor-ui umbraco-property-editor-schema umbraco-context-api umbraco-review-checks".split(),
     "skill_paths": {n: f"plugins/umbraco-backoffice-skills/skills/{n}" for n in "umbraco-version-guard umbraco-backoffice umbraco-extension-template umbraco-extension-registry umbraco-entry-point umbraco-dashboard umbraco-property-editor-ui umbraco-property-editor-schema umbraco-context-api umbraco-review-checks".split()}, "agents": [], "ignore": ["examples"],
     "excluded": {"umbraco-backoffice/examples (2.3 MB of sample projects)": "omitted from the vendored copy; remain in the pinned clone", "main branch": "targets Umbraco 18; do not use on the Umbraco 17 sites", "umbraco-quickstart": "runs npm/dotnet and creates an admin with a default test password", "testing skills, remaining extension-type skills": "add on demand", "Umbraco 13": "NOT covered (AngularJS backoffice)"},
     "review": "Static review 2026-11-18: no hooks, MCP or telemetry; non-standard frontmatter keys (version, allowed-tools, argument-hint) are harmless. Only for Umbraco 17 backoffice extension work. Labelled Experimental Beta by the authors.",
     "update_policy": "Manual. Stay on branch v17/main; pin by commit."},
    {"id": "security-gate-skill", "url": "https://github.com/mtalhaamin/Security-Gate-Skill", "owner": "Muhammad Talha (mtalhaamin)", "license": "MIT", "tag": None,
     "skills": ["security-gate"], "skill_paths": {"security-gate": "security-gate"}, "agents": [],
     "excluded": {"install-skill.mjs": "not used: sync.py installs skills (the installer deletes and replaces destination folders)", "docs/, .github/": "not needed at runtime"},
     "review": "Static review 2026-11-17: Node built-ins only; scanners run in version-pinned official Docker images with the project mounted read-only; Semgrep --metrics=off; DAST restricted to localhost/*.localhost/*.test unless host explicitly allowed; --dast-auto/--dast-start run project code (SKILL.md requires asking first); Docker socket mounted only for local image scans; no instruction-override text found.",
     "update_policy": "Manual. Pin by commit; diff gate.mjs and image pins before updating."},
    {"id": "ecc", "url": "https://github.com/affaan-m/ECC", "owner": "Affaan Mustafa (affaan-m)", "license": "MIT", "tag": "v2.2.3",
     "skills": "verification-loop strategic-compact context-budget search-first documentation-lookup deep-research architecture-decision-records api-design database-migrations postgres-patterns dotnet-patterns csharp-testing e2e-testing accessibility backend-patterns token-budget-advisor seo article-writing content-engine market-research research-ops scientific-thinking-literature-review customs-trade-compliance logistics-exception-management inventory-demand-planning brand-voice".split(),
     "agents": "silent-failure-hunter a11y-architect docs-lookup doc-updater".split(),
     "excluded": {"social-publisher, crosspost, x-api": "publish/post externally (third-party SaaS or OAuth keys); drafts come from content-engine and are posted by hand", "videodb, nutrient-document-processing": "upload footage/client documents to a cloud API", "lead-intelligence, social-graph-ranker, data-scraper-agent": "scraping/outreach that may breach terms; data-scraper-agent template runs git commit/push", "security-scan": "runs npx ecc-agentshield (third-party execution); AgentShield is reviewed separately",
                  "docker-patterns": "no Docker installed; revisit when needed", "harness-optimizer": "uses git stash create (stash requires approval)",
                  "git-workflow/github-ops": "instruct commit/push; conflicts with global Git policy",
                  "tdd-workflow/security-review": "duplicates custom tdd-workflow / security-gate",
                  "hooks, commands, rules, memory vault, instincts, installer": "not adopted: runtime hooks and always-loaded context"},
     "review": "Static review 2026-11-16: no scripts in selected skills; flagged hits (wget health checks, 'exfiltrated' in a warning, rm -rf node_modules) are benign instructional text.",
     "update_policy": "Manual. Re-clone a newer tag, diff selected files, re-review, rerun this tool. Never auto-update."},
    {"id": "anthropic-skills", "url": "https://github.com/anthropics/skills", "owner": "Anthropic", "license": "Apache-2.0 (per-skill LICENSE.txt)", "tag": None,
     "skills": ["webapp-testing", "frontend-design", "theme-factory"], "agents": [],
     "excluded": {"doc-coauthoring": "no licence file; own text in skills/doc-coauthoring", "canvas-design": "optional: 5.7 MB of bundled fonts, poster-art style; add on demand", "algorithmic-art, slack-gif-creator, discernment-nudge": "optional/low value", "brand-guidelines, internal-comms, academy-guide, web-artifacts-builder": "Anthropic-specific or installs global npm tools", "mcp-builder": "scripts call external APIs; no current need", "skill-creator/claude-api/docx/pdf/pptx/xlsx": "already provided by Claude built-ins; duplicates"},
     "review": "Static review 2026-11-16/18: theme-factory is markdown plus a showcase PDF. webapp-testing/scripts/with_server.py starts the server commands the user passes (subprocess); examples are Playwright scripts. frontend-design is instructions only.",
     "update_policy": "Manual. Pin by commit; diff and re-review before updating."},
]


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def git(clone, *a): return subprocess.run(["git", "-C", str(clone), *a], capture_output=True, text=True).stdout.strip()


def fm_split(t):
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", t, re.S); return (m.group(1), m.group(2)) if m else (None, t)


def convert_agent(path, src):
    head, body = fm_split(path.read_text(encoding="utf-8"))
    kv = dict(re.findall(r"^([A-Za-z_-]+):\s*(.*)$", head, re.M))
    tools = kv.get("tools", "").strip("[] ")
    neutral = sorted({TOOL_NEUTRAL[t.strip().lower()] for t in re.split(r"[,\s]+", tools) if t.strip().lower() in TOOL_NEUTRAL})
    tier = TIER.get(kv.get("model", "sonnet").strip().lower(), "mid")
    desc = kv["description"].strip().strip('"')
    out = ["---", f"name: {kv['name'].strip()}", f"description: {desc}", f"tools: [{', '.join(neutral)}]", f"model_tier: {tier}",
           f"source: {src['url']} {src['tag']} ({src['license']})", "---", ""]
    return "\n".join(out) + body.lstrip("\n")


def main():
    for src in SOURCES:
        base = REF / src["id"]; clone = (REF / src["clone_rel"]) if src.get("clone_rel") else base / "_clone"
        if not clone.exists(): print("missing clone", clone); continue
        commit = git(clone, "rev-parse", "HEAD")
        (base / "skills").mkdir(parents=True, exist_ok=True); (base / "agents").mkdir(parents=True, exist_ok=True)
        files = {}
        for s in src["skills"]:
            sp = clone / src.get("skill_paths", {}).get(s, f"skills/{s}")
            if not sp.is_dir(): print("skill missing at pinned ref:", s); continue
            dst = base / "skills" / s
            if dst.exists(): shutil.rmtree(dst)
            shutil.copytree(sp, dst, ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules", *src.get("ignore", [])))
            for f in dst.rglob("*"):
                if f.is_file(): files[str(f.relative_to(base))] = sha(f)
        for a in src["agents"]:
            ap = clone / "agents" / f"{a}.md"
            if not ap.exists(): print("agent missing:", a); continue
            dst = base / "agents" / f"{a}.md"; dst.write_text(convert_agent(ap, src), encoding="utf-8"); files[str(dst.relative_to(base))] = sha(dst)
        lic = next((clone / n for n in ("LICENSE", "LICENSE.txt") if (clone / n).exists()), None)
        if lic: shutil.copy2(lic, base / "LICENSE")
        json.dump({"id": src["id"], "repository": src["url"], "owner": src["owner"], "license": src["license"], "tag": src["tag"], "commit": commit,
                   "commit_date": git(clone, "log", "-1", "--format=%cI"), "vendored_on": time.strftime("%Y-%m-%d"),
                   "selected_skills": src["skills"], "selected_agents": src["agents"], "not_adopted": src["excluded"],
                   "security_review": {"status": "REVIEWED_STATIC", "notes": src["review"], "executed_third_party_code": False},
                   "destinations": {"claude": "~/.claude/skills, ~/.claude/agents", "antigravity": "~/.gemini/config/skills, plugin ai-engineering-platform/agents"},
                   "update_policy": src["update_policy"], "files_sha256": files},
                  open(base / "SOURCE.json", "w", encoding="utf-8"), indent=2)
        print(f"{src['id']}: {len(src['skills'])} skills, {len(src['agents'])} agents, {len(files)} files @ {commit[:12]}")


if __name__ == "__main__":
    main()
