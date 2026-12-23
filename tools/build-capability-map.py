#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build-capability-map: the owner's Digital Enterprise taxonomy joined to REAL platform components.

  python tools/build-capability-map.py            # writes registry/capability-map.json, docs/CAPABILITY-MAP.md, reports/capability-coverage.md
  python tools/build-capability-map.py --check    # also exit 1 if any declared component name does not exist (integrity check)

Coverage is computed, never asserted:
  COVERED = at least one DEDICATED skill/workflow/agent declared for the specialization exists in the platform
  PARTIAL = only related skills, rubric checklists (converted PDFs), global rules, or user-installed host skills nobody reviewed
  GAP     = nothing exists
Every declared name is verified against platform sources; host install status (Claude, Antigravity) is read from disk.
Taxonomy text is curated (owner brief + general industry knowledge) and UNVERIFIED against external standards.
"""
import json, os, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("USERPROFILE") or Path.home())
sys.path.insert(0, str(ROOT / "tools" / "capability"))
from data_a import DOMAINS_A
from data_b import DOMAINS_B
from data_c import DOMAINS_C

DOMAINS = DOMAINS_A + DOMAINS_B + DOMAINS_C
FILL = {  # suggested way to close gaps, per domain (a plan, not a claim that it exists)
    "01": "write business-analysis/product skills or adopt ECC product-lens/product-capability after review",
    "02": "vendor more reviewed marketingskills (ai-seo, analytics, content-strategy, ads); local/AEO/GEO knowledge skill",
    "03": "technical/UX writing and editorial-QA knowledge skills; marketingskills content-strategy",
    "04": "design-fundamentals knowledge skill (brand, type, colour, layout, packaging, photo) tied to Figma; Anthropic canvas-design (fonts) on demand",
    "05": "video-craft knowledge skill (camera, lighting, editing, grading, sound) feeding HyperFrames; ECC video-editing (FFmpeg) after review",
    "06": "UX-research skill set (research, personas/JTBD, IA, usability testing) as knowledge skills",
    "07": "3D/animation skill (Three.js, GSAP) from a reviewed repo or written knowledge skill; Vercel react-best-practices after licence check",
    "08": "DDD/CQRS/messaging knowledge skills; only if a project needs them",
    "09": "load-testing (k6) skill, contract/mutation testing on demand",
    "10": "incident-response/cloud-security/crypto knowledge skills (defensive only); governance checklists",
    "11": "Azure/Terraform/monitoring skills; Docker patterns (ECC) on demand",
    "12": "analytics/data skills on demand (BI, ETL, ML) after the owner confirms priorities",
    "13": "evals and RAG skills; n8n skills only if n8n is adopted",
    "14": "agile/estimation knowledge skills (low priority)",
    "15": "IT-ops knowledge skills (low priority)",
}


def fm_name(p):
    t = p.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^name:\s*(\S+)", t, re.M)
    return m.group(1).strip().strip('"') if m else p.parent.name


def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def inventory():
    skills, agents = {}, {}
    for base in [ROOT / "skills", ROOT / "workflows", *sorted(ROOT.glob("references/*/skills"))]:
        for d in base.glob("*"):
            if (d / "SKILL.md").exists(): skills[d.name] = str(d.relative_to(ROOT))
    for base in [ROOT / "agents", *sorted(ROOT.glob("references/*/agents"))]:
        for f in base.glob("*.md"): agents[fm_name(f)] = str(f.relative_to(ROOT))
    hostonly = {}
    for base in (HOME / ".claude" / "skills", HOME / ".gemini" / "config" / "skills"):
        for d in (base.glob("*") if base.exists() else []):
            if (d / "SKILL.md").exists() and d.name not in skills: hostonly[d.name] = f"{base} (user-installed, not platform-managed)"
    index = ROOT / "skills" / "engineering-rubrics" / "references" / "INDEX.md"  # names every topic, also those a user converts locally
    rub = {s: str(index.relative_to(ROOT)) for s in re.findall(r"^\| ([\w-]+) \|.*\.md", index.read_text(encoding="utf-8"), re.M)}
    rules = {f.stem: str(f.relative_to(ROOT)) for f in (ROOT / "rules").glob("*.md")}
    return skills, agents, rub, rules, hostonly


def host_state(skills, agents):
    cl, ag = HOME / ".claude", HOME / ".gemini" / "config"
    s = {n: {"claude": (cl / "skills" / n / "SKILL.md").exists(), "antigravity": (ag / "skills" / n / "SKILL.md").exists()} for n in skills}
    a = {n: {"claude": (cl / "agents" / f"{n}.md").exists(), "antigravity": (ag / "plugins" / "ai-engineering-platform" / "agents" / f"{n}.md").exists()} for n in agents}
    return s, a


# Skills an owner may install in the host; they are not part of this repository.
OPTIONAL_HOST = set(['figma', 'hyperframes', 'hyperframes-cli', 'hyperframes-registry', 'media-use', 'remotion-to-hyperframes', 'slideshow'])


def main():
    check, with_host = "--check" in sys.argv, "--host" in sys.argv
    skills, agents, rub, rules, hostonly = inventory(); hs, ha = host_state(skills, agents)
    present = set(hostonly)
    if not with_host: hostonly, hs, ha = {}, {}, {}  # the committed files must not depend on this machine
    comp_exists = lambda n: n in skills or n in agents or n in hostonly
    lbl = lambda n: n + "*" if n in hostonly else n
    out_domains, warnings, pending, gaps = [], [], {}, []
    for d in DOMAINS:
        specs = []
        for s in d["specs"]:
            ded = [n for n in s["dedicated"] if comp_exists(n)]; rel = [n for n in s["related"] if comp_exists(n)]
            rb = [r for r in s["rubrics"] if slug(r) in rub]; rl = [r for r in s["rules"] if r in rules]
            for n in s["dedicated"] + s["related"]:
                if not comp_exists(n): warnings.append(f"{d['id']} {s['name']}: declared component '{n}' does not exist") if n not in present | OPTIONAL_HOST else None
            for r in s["rubrics"]:
                if slug(r) not in rub: warnings.append(f"{d['id']} {s['name']}: declared rubric '{r}' does not exist")
            for r in s["rules"]:
                if r not in rules: warnings.append(f"{d['id']} {s['name']}: declared rule '{r}' does not exist")
            level = "COVERED" if any(n not in hostonly for n in ded) else ("PARTIAL" if (ded or rel or rb or rl) else "GAP")
            not_synced = []
            for n in ded + rel:
                st = hs.get(n) or ha.get(n)
                if st and not (st["claude"] and st["antigravity"]): not_synced.append({"component": n, "claude": st["claude"], "antigravity": st["antigravity"]})
            for x in not_synced: pending.setdefault(x["component"], x)
            rec = {**s, "coverage": level, "found_dedicated": ded, "found_related": rel, "user_installed_components": [n for n in ded + rel if n in hostonly], "found_rubrics": rb, "found_rules": rl, "pending_sync": [x["component"] for x in not_synced]}
            specs.append(rec)
            if level == "GAP": gaps.append((d["tier"], d["id"], d["name"], s["name"]))
        score = sum(1 if x["coverage"] == "COVERED" else 0.5 if x["coverage"] == "PARTIAL" else 0 for x in specs) / len(specs)
        cnt = {k: sum(1 for x in specs if x["coverage"] == k) for k in ("COVERED", "PARTIAL", "GAP")}
        out_domains.append({"id": d["id"], "name": d["name"], "owner_priority": d["tier"], "weighted_coverage": round(100 * score), "counts": cnt, "fill_plan": FILL.get(d["id"], ""), "specializations": specs})
    tot = {k: sum(x["counts"][k] for x in out_domains) for k in ("COVERED", "PARTIAL", "GAP")}; n = sum(tot.values())
    stamp = time.strftime("%Y-%m-%d %H:%M")
    data = {"generated": stamp, "method": "coverage computed from platform sources; taxonomy curated and unverified against external standards", "totals": {**tot, "specializations": n, "weighted_coverage_pct": round(100 * (tot["COVERED"] + 0.5 * tot["PARTIAL"]) / n)},
            "platform_components": {"user_installed_host_skills": sorted(hostonly), "skills_and_workflows": len(skills), "agents": len(agents), "rubric_files": len(rub), "rules": len(rules)}, "domains": out_domains, "integrity_warnings": warnings}
    write = (lambda p, t: None) if check else (lambda p, t: p.write_text(t, encoding="utf-8"))
    write(ROOT / "registry" / "capability-map.json", json.dumps(data, indent=1, ensure_ascii=False))
    icon = {"COVERED": "COVERED", "PARTIAL": "partial", "GAP": "**GAP**"}
    md = ["# Capability map (generated)", "", f"Generated {stamp} by `tools/build-capability-map.py`. Coverage is computed from real platform components; taxonomy text is curated and unverified against external standards.", "",
          f"**{n} specializations in 15 domains: {tot['COVERED']} covered, {tot['PARTIAL']} partial, {tot['GAP']} gaps. Weighted coverage {data['totals']['weighted_coverage_pct']}%** (covered=1, partial=0.5, gap=0). Platform: {len(skills)} skills/workflows, {len(agents)} agents, {len(rub)} rubric files, {len(rules)} rules; plus {len(hostonly)} user-installed host skills (marked *: e.g. HyperFrames family, not managed by the platform).", ""]
    for d in out_domains:
        md += [f"## {d['id']} {d['name']}  (owner priority {d['owner_priority']}; {d['weighted_coverage']}%: {d['counts']['COVERED']} covered / {d['counts']['PARTIAL']} partial / {d['counts']['GAP']} gap)", "", "| Specialization | Coverage | Dedicated | Related / rubrics / rules | AI & automation |", "|---|---|---|---|---|"]
        for s in d["specializations"]:
            rel = ", ".join([lbl(n) for n in s["found_related"]] + [f"rubric:{r}" for r in s["found_rubrics"]] + [f"rule:{r}" for r in s["found_rules"]])
            md.append(f"| {s['name']} | {icon[s['coverage']]} | {', '.join(lbl(n) for n in s['found_dedicated']) or '-'} | {rel or '-'} | {s['ai_automation']} |")
        md += ["", f"Fill plan: {d['fill_plan']}", ""]
    write(ROOT / "docs" / "CAPABILITY-MAP.md", "\n".join(md) + "\n")
    rep = ["# Capability coverage report", "", f"Generated {stamp}.", "", f"**Overall: {tot['COVERED']} covered, {tot['PARTIAL']} partial, {tot['GAP']} gaps of {n} specializations; weighted {data['totals']['weighted_coverage_pct']}%.**", "",
           "| Domain | Owner priority | Covered | Partial | Gap | Weighted |", "|---|---|---|---|---|---|"]
    for d in sorted(out_domains, key=lambda x: (x["owner_priority"], x["id"])): rep.append(f"| {d['id']} {d['name']} | {d['owner_priority']} | {d['counts']['COVERED']} | {d['counts']['PARTIAL']} | {d['counts']['GAP']} | {d['weighted_coverage']}% |")
    rep += ["", "## Gaps by owner priority (P0 first)", ""]
    for tier in ("P0", "P1", "P2"):
        g = [x for x in gaps if x[0] == tier]
        if g:
            rep += [f"### {tier} ({len(g)})", ""] + [f"- {x[1]} {x[2]}: {x[3]}" for x in g] + [""]
    rep += ["## Components that exist in the platform but are NOT installed in both hosts (run sync)", ""] + (["- not checked (use --host)"] if not with_host else [f"- {c} (claude: {v['claude']}, antigravity: {v['antigravity']})" for c, v in sorted(pending.items())] or ["- none"]) + [""]
    rep += ["## Integrity warnings (declared names that do not exist)", ""] + ([f"- {w}" for w in warnings] or ["- none"]) + [""]
    write(ROOT / "reports" / "capability-coverage.md", "\n".join(rep) + "\n")
    print(f"{n} specializations: COVERED {tot['COVERED']}, PARTIAL {tot['PARTIAL']}, GAP {tot['GAP']}; weighted {data['totals']['weighted_coverage_pct']}%")
    print(f"pending sync components: {len(pending)}; integrity warnings: {len(warnings)}")
    for w in warnings: print("  WARN", w)
    return 1 if (check and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
