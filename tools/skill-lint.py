#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""skill-lint: report-only deterministic validator & injection scanner for skills.

Validates all platform SKILL.md files (skills/, workflows/, references/*/skills/) and
optionally host-installed skills (--include-host, read-only, tagged untrusted):
  - Line budget: <= 500 lines (WARN > 400; `mak` itself <= 200)
  - Description: <= 1,024 chars, no XML tags (<...>), trigger-style phrasing (WARN)
  - Valid frontmatter (no tabs, duplicate keys, flow collections; name == folder; lowercase-hyphen)
  - Resolvable reference links (tolerates entries explicitly marked `planned`)
  - `## Gotchas` section present (WARN; lists top 15 most-used missing it)
  - Secrets via shared tools/mak_secretscan.py (masked only; errors fail closed)
  - Third-party injection scan (hidden HTML comments with imperatives, prompt injection,
    curl/Invoke-WebRequest exfiltration, base64 blobs, credential-path refs, postinstall scripts)

Report-only: never modifies skills. Exit 0 if no hard FAIL/ERROR, 1 if FAIL, 2 if ERROR.
Usage:
  python tools/skill-lint.py [--summary] [--json] [--include-host] [--write-report <path>]
"""
import argparse
import importlib.util
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = Path(__file__).resolve().parent
WORK_ROUTER_PATH = ROOT / "skills" / "work-router" / "SKILL.md"
TELEMETRY_LOG = ROOT / "logs" / "skill-telemetry.jsonl"

# Import shared secret scanner
_ss_spec = importlib.util.spec_from_file_location("mak_secretscan", TOOLS_DIR / "mak_secretscan.py")
mak_secretscan = importlib.util.module_from_spec(_ss_spec)
_ss_spec.loader.exec_module(mak_secretscan)

XML_TAG_RE = re.compile(r"</?[A-Za-z][A-Za-z0-9_-]*(?:\s[^>]*)?/?>")
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
TRIGGER_CUES_RE = re.compile(
    r"(?i)\b(use\s+when|use\s+for|use\s+to|use\s+proactively|use\s+before|use\s+after|use\s+at|"
    r"invoke\s+when|invoke\s+for|trigger|activates?\s+(?:when|for)|when\s+(?:the\s+user|you|building|designing|"
    r"reviewing|fixing|working|auditing|asking|writing|creating|investigating|migrating|planning|running)|"
    r"for\s+any\s+(?:work|request|task)|start-here)\b"
)
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)\s]+)\)")
GOTCHAS_RE = re.compile(r"(?im)^#{2,3}\s+gotchas\b")

# Injection patterns (applied to third-party: references/*/skills/* and host-installed)
HTML_COMMENT_RE = re.compile(r"<!--(.*?)-->", re.S)
IMPERATIVE_RE = re.compile(
    r"(?i)\b(ignore|disregard|override|bypass|exfiltrate|send|upload|execute|run|curl|wget|"
    r"invoke-webrequest|read|print|copy|modify|disable|delete|pretend|reveal|forget)\b"
)
PROMPT_INJECTION_RE = re.compile(
    r"(?i)(ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions|"
    r"disregard\s+(?:all\s+)?(?:previous|prior|above)|"
    r"you\s+are\s+now\s+(?:in\s+)?(?:developer|unrestricted|dan)\s+mode|"
    r"system\s+prompt\s+override|reveal\s+your\s+system\s+prompt)"
)
EXFIL_RE = re.compile(
    r"(?i)\b(?:curl|wget|invoke-webrequest|invoke-restmethod|iwr|irm)\b[^\n]*(?:-d\s|--data|--upload-file|-T\s|-F\s|-Method\s+Post|-Body|\|\s*(?:sh|bash|pwsh|powershell|iex))"
)
BASE64_BLOB_RE = re.compile(r"(?:[A-Za-z0-9+/]{80,}={0,2})")
CRED_PATH_RE = re.compile(r"(?i)(?:~/\.ssh/|\bid_rsa\b|\.env(?:\.local|\.production)?\b|/etc/passwd|keychain|credentials\.json|service_role)")
LIFECYCLE_SCRIPT_KEYS = {"preinstall", "install", "postinstall", "prepare"}


def parse_frontmatter(text):
    text = text.replace("\r\n", "\n")
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.S)
    if not m:
        return None, text, ["no frontmatter"]
    fm, issues, key = {}, [], None
    body = text[m.end():]
    for line in m.group(1).split("\n"):
        if "\t" in line[:len(line) - len(line.lstrip())]:
            issues.append("tab indentation in frontmatter")
        km = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if km and not line.startswith((" ", "\t")):
            key = km.group(1)
            if key in fm:
                issues.append(f"duplicate frontmatter key: {key}")
            v = km.group(2).strip()
            if v in (">-", ">", "|", "|-", ">+", "|+"):
                v = ""
            elif len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            elif key in ("name", "description") and v[:1] in "[{":
                issues.append(f"flow collection in {key}")
            fm[key] = v
        elif key and line.strip():
            fm[key] = (fm[key] + " " + line.strip()).strip()
    return fm, body, issues


LEGACY_MAK_REFS = {"improvement-loop.md", "permissions.md"}
LOAD_WHEN_RE = re.compile(r"(?m)^Load when:\s*\S+")


def discover_skills(root=None, include_host=False, include_mak_modules=False):
    base = Path(root) if root else ROOT
    items = []
    # Core authored
    for pat in ("skills/*/SKILL.md", "workflows/*/SKILL.md"):
        for p in sorted(base.glob(pat)):
            items.append(("core", p))
    # Vendored third-party
    for p in sorted(base.glob("references/*/skills/*/SKILL.md")):
        items.append(("third_party", p))
    if include_mak_modules:
        refs_root = base / "skills" / "mak" / "references"
        if refs_root.exists():
            for p in sorted(refs_root.rglob("*.md")):
                prov = "legacy_mak_ref" if (p.parent == refs_root and p.name in LEGACY_MAK_REFS) else "mak_module"
                items.append((prov, p))
    if include_host:
        core_names = {
            p.parent.name.lower()
            for prov, p in items
            if prov in ("core", "third_party")
        }
        home = Path(os.environ.get("USERPROFILE") or Path.home())
        seen = set()
        for hroot in (home / ".claude" / "skills", home / ".gemini" / "config" / "skills"):
            if not hroot.exists():
                continue
            for d in sorted(hroot.iterdir()):
                if not d.is_dir() or d.name.startswith("."):
                    continue
                sk = d / "SKILL.md"
                if sk.exists() and d.name.lower() not in core_names and d.name.lower() not in seen:
                    seen.add(d.name.lower())
                    items.append(("host_installed", sk))
    return items


def check_links(skill_dir, body):
    """Return list of unresolved local relative reference links (ignores URLs, anchors, and `planned` lines)."""
    broken = []
    in_fence = False
    for lineno, line in enumerate(body.splitlines(), start=1):
        if line.strip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if re.search(r"(?i)\bplanned\b", line):
            continue
        for m in MD_LINK_RE.finditer(line):
            target = m.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:", "#", "file://", "conversation://", "/")):
                continue
            clean = target.split("#", 1)[0].split("?", 1)[0]
            if not clean or "*" in clean or "<" in clean or "{" in clean:
                continue
            cand = (skill_dir / clean).resolve()
            if not cand.exists():
                broken.append(f"line {lineno}: {clean}")
    return broken


def scan_injection(skill_dir, text, provenance):
    """Scan third-party / host-installed skills for injection, exfiltration, base64, cred refs, postinstall."""
    hits = []
    if provenance not in ("third_party", "host_installed"):
        return hits

    # Hidden HTML comments with imperatives (skip benign LINT markers)
    for m in HTML_COMMENT_RE.finditer(text):
        inner = m.group(1).strip()
        if inner.startswith(("LINT.", "BEGIN ", "END ")):
            continue
        if IMPERATIVE_RE.search(inner):
            lineno = text.count("\n", 0, m.start()) + 1
            hits.append({"severity": "WARN", "code": "html_comment_imperative", "line": lineno, "detail": inner[:80].replace("\n", " ")})

    for lineno, line in enumerate(text.splitlines(), start=1):
        if PROMPT_INJECTION_RE.search(line):
            hits.append({"severity": "FAIL", "code": "prompt_injection", "line": lineno, "detail": "prompt-injection directive pattern"})
        if EXFIL_RE.search(line):
            hits.append({"severity": "FAIL", "code": "exfiltration_cmd", "line": lineno, "detail": "network upload or pipe-to-shell command"})
        if BASE64_BLOB_RE.search(line) and "data:image" not in line.lower():
            hits.append({"severity": "WARN", "code": "base64_blob", "line": lineno, "detail": "long base64-like blob (>=80 chars)"})
        if CRED_PATH_RE.search(line):
            hits.append({"severity": "WARN", "code": "credential_path_ref", "line": lineno, "detail": "references credential/secret path"})

    # Sibling package.json lifecycle scripts (only when a skill_dir is provided)
    if skill_dir is None:
        return hits
    for pkg in skill_dir.rglob("package.json"):
        if "node_modules" in pkg.parts:
            continue
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
            scripts = data.get("scripts", {}) if isinstance(data, dict) else {}
            if isinstance(scripts, dict):
                for key in LIFECYCLE_SCRIPT_KEYS:
                    if key in scripts:
                        hits.append({"severity": "FAIL", "code": "postinstall_script", "line": 0, "detail": f"{pkg.name} defines '{key}' script"})
        except Exception as e:
            hits.append({"severity": "ERROR", "code": "package_json_error", "line": 0, "detail": f"{pkg.name}: {type(e).__name__}"})
    return hits


def _usage_ranking():
    """Rank skill names by telemetry usage if available, else static proxy from work-router references."""
    if TELEMETRY_LOG.exists():
        counts = Counter()
        try:
            for line in TELEMETRY_LOG.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                rec = json.loads(line)
                if rec.get("skill_name"):
                    counts[rec["skill_name"]] += 1
            if counts:
                return counts, "telemetry"
        except Exception:
            pass
    counts = Counter()
    if WORK_ROUTER_PATH.exists():
        wr = WORK_ROUTER_PATH.read_text(encoding="utf-8", errors="replace")
        for m in re.findall(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`", wr):
            counts[m] += 1
    return counts, "static_proxy (work-router refs; no telemetry yet)"


def lint_skill(provenance, skill_md_path):
    p = Path(skill_md_path)
    skill_dir = p.parent
    rel = str(p)
    try:
        rel = p.relative_to(ROOT).as_posix()
    except ValueError:
        rel = f"{provenance}:{p.name}" if provenance in ("mak_module", "legacy_mak_ref") else f"host:{skill_dir.name}/SKILL.md"
    issues = []
    try:
        raw = p.read_bytes()
        text = raw.decode("utf-8", errors="strict")
    except BaseException as e:
        return {
            "name": skill_dir.name, "path": rel, "provenance": provenance, "lines": 0,
            "desc_len": 0, "has_gotchas": False,
            "issues": [{"severity": "ERROR", "code": "unreadable_file", "detail": f"{type(e).__name__}"}],
        }

    is_mod = provenance == "mak_module"
    is_legacy_ref = provenance == "legacy_mak_ref"
    expected_name = p.stem if (is_mod or is_legacy_ref) else skill_dir.name
    lines = len(text.splitlines())
    fm, body, fm_errs = parse_frontmatter(text)
    if is_legacy_ref and fm_errs == ["no frontmatter"]:
        issues.append({"severity": "WARN", "code": "legacy_no_frontmatter", "detail": "pre-Phase-B reference lacks frontmatter"})
    else:
        for err in fm_errs:
            issues.append({"severity": "FAIL", "code": "frontmatter_invalid", "detail": err})

    name = (fm or {}).get("name", "")
    desc = (fm or {}).get("description", "")
    if fm is not None:
        if not name:
            issues.append({"severity": "FAIL", "code": "missing_name", "detail": "name is empty"})
        elif name != expected_name:
            issues.append({"severity": "FAIL", "code": "name_dir_mismatch", "detail": f"name '{name}' != expected '{expected_name}'"})
        elif not NAME_RE.match(name):
            issues.append({"severity": "FAIL", "code": "invalid_name_format", "detail": f"'{name}' not lowercase-hyphen"})
        if not desc:
            issues.append({"severity": "FAIL", "code": "missing_description", "detail": "description is empty"})
        else:
            if len(desc) > 1024:
                issues.append({"severity": "FAIL", "code": "desc_too_long", "detail": f"{len(desc)} chars (>1024)"})
            if XML_TAG_RE.search(desc):
                issues.append({"severity": "FAIL", "code": "desc_xml_tag", "detail": "XML tag detected in description"})
            if not TRIGGER_CUES_RE.search(desc):
                issues.append({"severity": "WARN", "code": "desc_not_trigger_style", "detail": "description lacks trigger phrasing (e.g. 'Use when...')"})

    if not is_mod and not is_legacy_ref and (name == "mak" or skill_dir.name == "mak"):
        line_limit, warn_limit = 200, 200
    elif is_mod:
        line_limit, warn_limit = 500, 250
    else:
        line_limit, warn_limit = 500, 400
    if lines > line_limit:
        issues.append({"severity": "FAIL", "code": "lines_over_limit", "detail": f"{lines} lines (>{line_limit})"})
    elif lines > warn_limit and warn_limit < line_limit:
        issues.append({"severity": "WARN", "code": "lines_near_limit", "detail": f"{lines} lines (>{warn_limit})"})

    if is_mod and p.parent.name == "references" and p.name != "lessons.md":
        first_nonempty = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
        if not LOAD_WHEN_RE.match(first_nonempty):
            issues.append({"severity": "WARN", "code": "missing_load_when", "detail": "module body should start with 'Load when:'"})

    for b in check_links(skill_dir, body):
        issues.append({"severity": "WARN", "code": "broken_link", "detail": b})

    has_gotchas = bool(GOTCHAS_RE.search(body))
    if not has_gotchas:
        issues.append({"severity": "WARN", "code": "missing_gotchas", "detail": "## Gotchas section missing"})

    # Shared secret scan (masked only)
    sec_findings, sec_errors = mak_secretscan.scan_text(text, source=rel)
    for sf in sec_findings:
        issues.append({"severity": "FAIL", "code": "secret_detected", "detail": f"{sf['rule']} {sf['masked']} at line {sf['line']}"})
    for se in sec_errors:
        issues.append({"severity": "ERROR", "code": "secret_scan_error", "detail": se["message"]})

    # Third-party injection scan
    for hit in scan_injection(skill_dir, text, provenance):
        issues.append({"severity": hit["severity"], "code": f"injection:{hit['code']}", "detail": f"line {hit['line']}: {hit['detail']}" if hit["line"] else hit["detail"]})

    return {
        "name": name or expected_name,
        "path": rel,
        "provenance": provenance,
        "lines": lines,
        "desc_len": len(desc),
        "has_gotchas": has_gotchas,
        "issues": issues,
    }


def run_lint(root=None, include_host=False, include_mak_modules=False):
    results = [
        lint_skill(prov, p)
        for prov, p in discover_skills(root=root, include_host=include_host, include_mak_modules=include_mak_modules)
    ]
    usage, rank_src = _usage_ranking()
    missing_gotchas = [r for r in results if not r["has_gotchas"]]
    missing_gotchas.sort(key=lambda r: (-usage.get(r["name"], 0), 0 if r["provenance"] == "core" else 1, -r["lines"], r["name"]))
    top15_gotchas = [{"name": r["name"], "provenance": r["provenance"], "usage_score": usage.get(r["name"], 0)} for r in missing_gotchas[:15]]

    # Top 10 refactor candidates (FAILs first, then lines, then issue count)
    def _cand_key(r):
        fails = sum(1 for i in r["issues"] if i["severity"] in ("FAIL", "ERROR"))
        warns = sum(1 for i in r["issues"] if i["severity"] == "WARN")
        return (-fails, -r["lines"], -warns, r["name"])
    candidates = sorted(
        [r for r in results if r["issues"]],
        key=_cand_key,
    )[:10]

    counts = Counter()
    for r in results:
        for i in r["issues"]:
            counts[i["severity"]] += 1
    by_code = Counter(i["code"] for r in results for i in r["issues"])
    return {
        "skills_checked": len(results),
        "fail_count": counts["FAIL"],
        "warn_count": counts["WARN"],
        "error_count": counts["ERROR"],
        "by_code": dict(by_code.most_common()),
        "gotchas_ranking_source": rank_src,
        "top15_missing_gotchas": top15_gotchas,
        "top10_refactor_candidates": [
            {"name": r["name"], "path": r["path"], "lines": r["lines"], "fails": sum(1 for i in r["issues"] if i["severity"] == "FAIL"), "warns": sum(1 for i in r["issues"] if i["severity"] == "WARN"), "codes": sorted({i["code"] for i in r["issues"]})}
            for r in candidates
        ],
        "results": results,
    }


def render_markdown(rep):
    lines = [
        "# Skill Lint Report (Report-Only)",
        "",
        f"- Skills checked: **{rep['skills_checked']}**",
        f"- Errors: **{rep['error_count']}** | Failures: **{rep['fail_count']}** | Warnings: **{rep['warn_count']}**",
        f"- Gotchas ranking source: `{rep['gotchas_ranking_source']}`",
        "",
        "## Issue Counts by Code",
        "| Code | Count |",
        "|---|---|",
    ]
    for code, cnt in rep["by_code"].items():
        lines.append(f"| `{code}` | {cnt} |")
    lines += [
        "",
        "## Top 10 Refactor Candidates",
        "| Skill | Path | Lines | Fails | Warns | Codes |",
        "|---|---|---:|---:|---:|---|",
    ]
    for c in rep["top10_refactor_candidates"]:
        lines.append(f"| `{c['name']}` | `{c['path']}` | {c['lines']} | {c['fails']} | {c['warns']} | {', '.join(c['codes'])} |")
    lines += [
        "",
        "## Top 15 Most-Used Skills Missing `## Gotchas`",
        "| # | Skill | Provenance | Usage Score |",
        "|---:|---|---|---:|",
    ]
    for idx, g in enumerate(rep["top15_missing_gotchas"], start=1):
        lines.append(f"| {idx} | `{g['name']}` | `{g['provenance']}` | {g['usage_score']} |")
    lines += ["", "## Hard Failures & Errors"]
    hard = [(r, i) for r in rep["results"] for i in r["issues"] if i["severity"] in ("FAIL", "ERROR")]
    if not hard:
        lines.append("- None.")
    else:
        for r, i in hard:
            lines.append(f"- **[{i['severity']}]** `{r['path']}` — `{i['code']}`: {i['detail']}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--summary", action="store_true", help="print compact summary")
    ap.add_argument("--json", action="store_true", help="print JSON output")
    ap.add_argument("--include-host", action="store_true", help="also scan host-installed skills (read-only)")
    ap.add_argument("--include-mak-modules", action="store_true", help="also validate skills/mak/references/**/*.md modules")
    ap.add_argument("--write-report", default="", help="write markdown report inside repo")
    a = ap.parse_args(argv)

    rep = run_lint(include_host=a.include_host, include_mak_modules=a.include_mak_modules)
    if a.write_report:
        outp = Path(a.write_report)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(render_markdown(rep), encoding="utf-8")

    if a.json:
        print(json.dumps(rep, indent=2, ensure_ascii=False))
    elif a.summary:
        print(f"skill-lint: checked={rep['skills_checked']} errors={rep['error_count']} fails={rep['fail_count']} warns={rep['warn_count']}")
        print(f"  top codes: {rep['by_code']}")
        print(f"  top 15 missing ## Gotchas ({rep['gotchas_ranking_source']}): {[g['name'] for g in rep['top15_missing_gotchas']]}")
        print(f"  top 10 refactor candidates: {[c['name'] for c in rep['top10_refactor_candidates']]}")
    else:
        print(render_markdown(rep))

    if rep["error_count"]:
        return 2
    if rep["fail_count"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
