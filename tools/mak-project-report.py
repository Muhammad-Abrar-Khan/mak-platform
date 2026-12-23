#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak-project-report: per-project auto-check report for /mak.

Emits every required auto-selected check for a page/business type
(skills/mak/SKILL.md Section 4; a test keeps both lists identical) as PASS, FAIL,
or CAN'T VERIFY. Never silently skips a check. PASS requires real evidence
(tools/mak_evidence.py: a command, an existing file, or a URL); prose that only
mentions a tool, or a file that does not exist, is downgraded to CAN'T VERIFY.

Exit codes: 0 = all PASS, 1 = at least one FAIL, 2 = CAN'T VERIFY (no FAIL) or error.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mak_evidence import check_evidence  # noqa: E402

VALID_STATUSES = ("PASS", "FAIL", "CAN'T VERIFY")

# Mirrors skills/mak/SKILL.md Section 4 (label text must be identical; tested)
AUTO_CHECKS = {
    "ecommerce": [
        ("seo_geo_aeo", "SEO/GEO/AEO"),
        ("schema_eligibility", "Schema (check current eligibility)"),
        ("product_image_qa", "Product Image QA"),
        ("product_data_match", "Product data vs source"),
        ("mobile_performance", "Mobile Performance"),
        ("minimalist_visual_qa", "Minimalist Visual QA"),
        ("forms_flows", "Forms & flows submit check"),
        ("security_quick_pass", "Security quick-pass"),
        ("conversion_tracking", "Conversion tracking check"),
    ],
    "local": [
        ("local_seo_gbp", "Local SEO/GBP"),
        ("nap_schema", "NAP & Schema"),
        ("mobile_performance", "Mobile Performance"),
        ("contact_whatsapp_flow", "Contact/WhatsApp flow check"),
        ("visual_qa", "Visual QA"),
        ("security_quick_pass", "Security quick-pass"),
        ("conversion_tracking", "Conversion tracking check"),
    ],
    "portfolio": [
        ("minimalist_design_motion_qa", "Minimalist Design & Motion QA"),
        ("budget_phone_gpu_3d_guard", "Budget-phone/no-GPU 3D guard"),
        ("seo_og_favicon", "SEO/OG/favicon"),
        ("accessibility", "Accessibility"),
        ("forms_flows", "Forms & flows submit check"),
        ("security_quick_pass", "Security quick-pass"),
        ("conversion_tracking", "Conversion tracking check"),
    ],
    "saas": [
        ("security_shield", "Security Shield"),
        ("frontend_backend_perf", "Frontend/Backend Perf"),
        ("seo_aeo", "SEO/AEO"),
        ("cro_pricing_clarity", "CRO/pricing clarity"),
        ("accessibility", "Accessibility"),
        ("forms_flows", "Forms & flows submit check"),
        ("error_cost_health", "Error/cost health checks"),
        ("conversion_tracking", "Conversion tracking check"),
    ],
    "corporate": [
        ("requirements_ledger", "Requirements ledger closed"),
        ("seo_geo_aeo", "SEO/GEO/AEO"),
        ("schema_eligibility", "Schema (check current eligibility)"),
        ("forms_flows", "Forms & flows submit check"),
        ("mobile_performance", "Mobile Performance"),
        ("accessibility", "Accessibility"),
        ("security_quick_pass", "Security quick-pass"),
        ("conversion_tracking", "Conversion tracking check"),
    ],
}


def build_report(page_type, project_path=".", supplied=None, evidence_roots=()):
    """Build deterministic report dict with every required check present.

    Relative file evidence is looked up in the project folder, then evidence_roots.
    """
    roots = [project_path, *evidence_roots]
    if page_type not in AUTO_CHECKS:
        raise ValueError(f"unknown page/business type: {page_type!r} (expected one of {sorted(AUTO_CHECKS)})")

    supplied_map = {}
    if isinstance(supplied, dict):
        raw_checks = supplied.get("checks", supplied)
    elif isinstance(supplied, list):
        raw_checks = supplied
    if supplied is not None:
        if isinstance(raw_checks, dict):
            supplied_map = raw_checks
        elif isinstance(raw_checks, list):
            for item in raw_checks:
                if isinstance(item, dict) and item.get("id"):
                    supplied_map[str(item["id"])] = item
        else:
            raise ValueError("the evidence must be an object or a list of results")
    unknown = sorted(set(supplied_map) - {c for c, _ in AUTO_CHECKS[page_type]})
    if unknown:  # never drop a result silently, it may be a FAIL
        raise ValueError(f"unknown check id for type {page_type!r}: {', '.join(map(str, unknown))}")

    rows = []
    for check_id, label in AUTO_CHECKS[page_type]:
        entry = supplied_map.get(check_id)
        if not isinstance(entry, dict):
            rows.append({
                "id": check_id,
                "label": label,
                "status": "CAN'T VERIFY",
                "evidence": "",
                "reason": "no result supplied for required auto check",
            })
            continue

        raw_status = str(entry.get("status", "")).strip().upper()
        evidence = str(entry.get("evidence", "") or "").strip()
        reason = str(entry.get("reason", "") or "").strip()

        if raw_status not in VALID_STATUSES:
            rows.append({
                "id": check_id,
                "label": label,
                "status": "CAN'T VERIFY",
                "evidence": evidence,
                "reason": f"invalid status {raw_status!r}; expected one of {VALID_STATUSES}",
            })
            continue

        ev_ok, _kind, ev_why = check_evidence(evidence, roots)
        if raw_status == "PASS" and not ev_ok:
            rows.append({
                "id": check_id,
                "label": label,
                "status": "CAN'T VERIFY",
                "evidence": evidence,
                "reason": f"PASS requires evidence (command, existing file, or URL): {ev_why}",
            })
            continue

        rows.append({
            "id": check_id,
            "label": label,
            "status": raw_status,
            "evidence": evidence,
            "reason": reason,
        })

    counts = {s: sum(1 for r in rows if r["status"] == s) for s in VALID_STATUSES}
    overall = "FAIL" if counts["FAIL"] > 0 else ("CAN'T VERIFY" if counts["CAN'T VERIFY"] > 0 else "PASS")
    return {
        "tool": "mak-project-report",
        "project": str(Path(project_path)),
        "type": page_type,
        "overall": overall,
        "summary": {
            "total": len(rows),
            "pass": counts["PASS"],
            "fail": counts["FAIL"],
            "cant_verify": counts["CAN'T VERIFY"],
        },
        "checks": rows,
    }


def _cell(text):
    return " ".join(str(text).split()).replace("|", "\\|") or "-"


def render_markdown(report):
    lines = [
        f"## /mak Project Auto-Check Report (`{report['type']}`)",
        f"Project: `{report['project']}` | Overall: **{report['overall']}** "
        f"(PASS: {report['summary']['pass']}, FAIL: {report['summary']['fail']}, "
        f"CAN'T VERIFY: {report['summary']['cant_verify']} / {report['summary']['total']})",
        "",
        "| Check | Status | Evidence | Reason |",
        "|---|---|---|---|",
    ]
    for c in report["checks"]:
        lines.append(f"| {c['label']} (`{c['id']}`) | {c['status']} | {_cell(c['evidence'])} | {_cell(c['reason'])} |")
    return "\n".join(lines)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--type", required=True, choices=sorted(AUTO_CHECKS), help="page or business type")
    ap.add_argument("--project", default=".", help="project folder (read-only; relative file evidence is looked up here)")
    ap.add_argument("--evidence", default="", help="optional JSON file mapping check id -> {status, evidence, reason}")
    ap.add_argument("--json", action="store_true", help="print JSON output instead of Markdown")
    ap.add_argument("--out", default="", help="optional path to write the rendered report")
    a = ap.parse_args(argv)

    supplied, ev_roots = None, []
    if a.evidence:
        ev_path = Path(a.evidence)
        ev_roots = [ev_path.parent]
        if not ev_path.is_file():
            msg = f"ERROR: evidence file not found: {ev_path}"
            print(json.dumps({"tool": "mak-project-report", "status": "ERROR", "error": msg}) if a.json else msg)
            return 2
        try:
            supplied = json.loads(ev_path.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            msg = f"ERROR: invalid evidence JSON ({type(exc).__name__}: {exc})"
            print(json.dumps({"tool": "mak-project-report", "status": "ERROR", "error": msg}) if a.json else msg)
            return 2

    try:
        report = build_report(a.type, project_path=a.project, supplied=supplied, evidence_roots=ev_roots)
    except ValueError as exc:
        msg = f"ERROR: {exc}"
        print(json.dumps({"tool": "mak-project-report", "status": "ERROR", "error": msg}) if a.json else msg)
        return 2
    rendered = json.dumps(report, indent=2) if a.json else render_markdown(report)
    if a.out:
        out_path = Path(a.out)
        try:
            if out_path.is_symlink() or any(p.is_symlink() for p in out_path.parents):
                raise RuntimeError(f"refusing to write through symlink output path: {out_path}")
            full = out_path.resolve()
            home = Path(os.environ.get("USERPROFILE") or Path.home()).resolve()
            closed = [PLATFORM_ROOT] + [home / d for d in (".claude", ".gemini", ".codex", ".ssh")]
            if full.suffix.lower() not in (".md", ".json") or any(c == full or c in full.parents for c in closed):
                raise RuntimeError("the report must be a .md or .json file outside the platform and the AI tool folders")
            if out_path.exists() and "mak project auto-check report" not in (old := out_path.read_text(encoding="utf-8", errors="replace")[:300].lower()) and '"tool": "mak-project-report"' not in old:
                raise RuntimeError(f"refusing to overwrite a file that is not an earlier report: {out_path}")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered + "\n", encoding="utf-8")
        except (OSError, RuntimeError) as exc:
            msg = f"ERROR: output write failed ({type(exc).__name__}: {exc})"
            print(json.dumps({"tool": "mak-project-report", "status": "ERROR", "error": msg}) if a.json else msg)
            return 2
    print(rendered)
    return 0 if report["overall"] == "PASS" else (1 if report["overall"] == "FAIL" else 2)


if __name__ == "__main__":
    sys.exit(main())
