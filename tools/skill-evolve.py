#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""skill-evolve: deterministic harness for two-phase controlled skill evolution.

Never auto-applies. Diagnosis (trigger_gap | missing_gotcha | tool_constraint) and
minimal patch text are authored by an agent and validated deterministically against
schemas/skill-evolve-patch.schema.json. Prefers `## Gotchas` or description tweaks.
Targets and rollbacks are strictly confined to SKILL.md inside {skills,workflows,references}.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = Path(__file__).resolve().parent
BACKUP_ROOT = ROOT / "reports" / "backup"
DEFAULT_ALLOWED_ROOTS = (ROOT / "skills", ROOT / "workflows", ROOT / "references")
MAX_PATCH_LINES = 25
MAX_DESC_LEN = 1024
XML_TAG_RE = re.compile(r"</?[A-Za-z][A-Za-z0-9_-]*(?:\s[^>]*)?/?>")
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
ALLOWED_DIAGNOSIS = {"trigger_gap", "missing_gotcha", "tool_constraint"}
ALLOWED_SECTIONS = {"description", "gotchas"}
REQUIRED_KEYS = {"skill_name", "diagnosis_type", "evidence_trace_ids", "target_section", "minimal_patch", "rationale", "risk_notes"}


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, TOOLS_DIR / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mak_secretscan = _load("mak_secretscan", "mak_secretscan.py")
skill_lint = _load("skill_lint", "skill-lint.py")


def _validate_skill_target(skill_md_path, skill_name, allowed_roots=None):
    sp = Path(skill_md_path)
    if sp.is_symlink() or sp.parent.is_symlink():
        return None, "symlinks are forbidden for skill evolution targets"
    if sp.name != "SKILL.md":
        return None, "target must be a SKILL.md file"
    if sp.parent.name != skill_name:
        return None, f"target folder '{sp.parent.name}' does not match skill_name '{skill_name}'"
    resolved = sp.resolve()
    roots = allowed_roots if allowed_roots is not None else DEFAULT_ALLOWED_ROOTS
    for r in roots:
        try:
            resolved.relative_to(Path(r).resolve())
            return resolved, None
        except ValueError:
            continue
    return None, "target SKILL.md must resolve inside allowed skill roots (skills/, workflows/, references/)"


def collect_traces(paths):
    """Scan traces with mak_secretscan FIRST. Any secret or scan error aborts (fail-closed)."""
    all_findings, all_errors, collected = [], [], []
    for raw_p in paths:
        f, e = mak_secretscan.scan_path(raw_p)
        all_findings.extend(f)
        all_errors.extend(e)
        if not f and not e:
            collected.append(str(raw_p))
    if all_errors or all_findings:
        return {
            "status": "ERROR" if all_errors else "REJECT_SECRETS",
            "collected": [],
            "findings": all_findings,
            "errors": all_errors,
        }
    return {"status": "OK", "collected": collected, "findings": [], "errors": []}


def validate_patch_dict(patch):
    errors = []
    if not isinstance(patch, dict):
        return ["patch JSON must be an object"]
    missing = sorted(REQUIRED_KEYS - set(patch.keys()))
    extra = sorted(set(patch.keys()) - REQUIRED_KEYS)
    if missing:
        errors.append(f"missing required keys: {missing}")
    if extra:
        errors.append(f"unexpected keys: {extra}")
    if errors:
        return errors

    if not isinstance(patch["skill_name"], str) or not NAME_RE.match(patch["skill_name"]):
        errors.append("invalid skill_name format")
    if patch["diagnosis_type"] not in ALLOWED_DIAGNOSIS:
        errors.append(f"diagnosis_type must be one of {sorted(ALLOWED_DIAGNOSIS)}")
    if not isinstance(patch["evidence_trace_ids"], list) or not patch["evidence_trace_ids"] or not all(isinstance(x, str) and x.strip() for x in patch["evidence_trace_ids"]):
        errors.append("evidence_trace_ids must be a non-empty list of strings")
    if patch["target_section"] not in ALLOWED_SECTIONS:
        errors.append("target_section must be 'description' or 'gotchas' (avoid bloating body)")

    mp = patch["minimal_patch"]
    if not isinstance(mp, str) or len(mp.strip()) < 10 or len(mp) > 1024:
        errors.append("minimal_patch must be 10..1024 chars")
    elif len(mp.splitlines()) > MAX_PATCH_LINES:
        errors.append(f"minimal_patch exceeds {MAX_PATCH_LINES} lines")
    elif patch["target_section"] == "description" and XML_TAG_RE.search(mp):
        errors.append("XML tags are forbidden in description patch")

    if not isinstance(patch["rationale"], str) or not (10 <= len(patch["rationale"]) <= 500):
        errors.append("rationale must be 10..500 chars")
    if not isinstance(patch["risk_notes"], str) or not (1 <= len(patch["risk_notes"]) <= 500):
        errors.append("risk_notes must be 1..500 chars")

    # Secret scan ALL patch fields (not just minimal_patch)
    for field_name, val in (
        ("minimal_patch", str(mp)),
        ("rationale", str(patch["rationale"])),
        ("risk_notes", str(patch["risk_notes"])),
        ("evidence_trace_ids", "\n".join(str(x) for x in patch["evidence_trace_ids"])),
    ):
        sec_f, sec_e = mak_secretscan.scan_text(val, source=field_name)
        if sec_e:
            errors.append(f"secret scan error on {field_name}")
        if sec_f:
            errors.append(f"secret detected in {field_name}: {sec_f[0]['rule']} {sec_f[0]['masked']}")

    # Run injection scan on minimal_patch text only regardless of core vs third_party
    inj_hits = skill_lint.scan_injection(None, str(mp), provenance="third_party")
    for hit in inj_hits:
        if hit["severity"] in ("FAIL", "ERROR"):
            errors.append(f"injection check failed on minimal_patch: {hit['code']} ({hit['detail']})")

    return errors


def render_patched_text(original_text, patch):
    text = original_text.replace("\r\n", "\n")
    target = patch["target_section"]
    mp = patch["minimal_patch"].strip()
    if target == "gotchas":
        if re.search(r"(?im)^#{2,3}\s+gotchas\b", text):
            return text.rstrip("\n") + "\n" + mp + "\n"
        return text.rstrip("\n") + "\n\n## Gotchas\n" + mp + "\n"

    m = re.match(r"^(---[ \t]*\n)(.*?)(\n---[ \t]*(?:\n|$))", text, re.S)
    if not m:
        raise ValueError("SKILL.md has no valid frontmatter")
    fm_block = m.group(2)
    rest = text[m.end():]
    if len(mp) > MAX_DESC_LEN:
        raise ValueError(f"description patch exceeds {MAX_DESC_LEN} chars")
    new_desc_line = "description: >-\n  " + " ".join(mp.splitlines())
    replaced, count = re.subn(
        r"^description:.*?(?=\n[A-Za-z_][\w-]*:|\Z)",
        lambda _: new_desc_line,
        fm_block,
        count=1,
        flags=re.M | re.S,
    )
    if count != 1:
        raise ValueError("could not locate description field in frontmatter")
    return m.group(1) + replaced + m.group(3) + rest


def verify_staged(patch, skill_md_path, allowed_roots=None):
    errs = validate_patch_dict(patch)
    if errs:
        return {"status": "INVALID_PATCH", "errors": errs}
    resolved, target_err = _validate_skill_target(skill_md_path, patch["skill_name"], allowed_roots=allowed_roots)
    if target_err:
        return {"status": "ERROR", "errors": [target_err]}
    if not resolved.exists():
        return {"status": "ERROR", "errors": [f"SKILL.md not found: {resolved}"]}
    orig_bytes = resolved.read_bytes()
    with tempfile.TemporaryDirectory(prefix="evolve-stage-") as tmp:
        stage_dir = Path(tmp) / "skills" / patch["skill_name"]
        stage_dir.mkdir(parents=True)
        staged_md = stage_dir / "SKILL.md"
        patched = render_patched_text(orig_bytes.decode("utf-8"), patch)
        staged_md.write_text(patched, encoding="utf-8")
        lint_res = skill_lint.lint_skill("core", staged_md)
        hard = [i for i in lint_res["issues"] if i["severity"] in ("FAIL", "ERROR")]
        return {
            "status": "PASS" if not hard else "LINT_FAIL",
            "lint_issues": lint_res["issues"],
            "errors": [f"{i['code']}: {i['detail']}" for i in hard],
            "patched_text": patched,
        }


def apply_patch(patch, skill_md_path, backup_root=None, allowed_roots=None):
    v = verify_staged(patch, skill_md_path, allowed_roots=allowed_roots)
    if v["status"] != "PASS":
        return {"status": v["status"], "errors": v.get("errors", [])}
    sp, _ = _validate_skill_target(skill_md_path, patch["skill_name"], allowed_roots=allowed_roots)
    broot = Path(backup_root) if backup_root else BACKUP_ROOT
    broot.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    # Unique backup dir (prevents collision within the same second)
    bdir = Path(tempfile.mkdtemp(prefix=f"evolve-{stamp}-{patch['skill_name']}-", dir=str(broot)))
    bfile = bdir / "SKILL.md"
    shutil.copy2(sp, bfile)
    meta = {"target_path": str(sp), "skill_name": patch["skill_name"], "backup_file": str(bfile), "applied_at": stamp}
    (bdir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    # Write the exact verified staged bytes (no re-read TOCTOU)
    tmp = sp.with_name(sp.name + ".tmp-evolve")
    tmp.write_text(v["patched_text"], encoding="utf-8")
    os.replace(tmp, sp)
    return {"status": "APPLIED", "backup_dir": str(bdir), "target": str(sp)}


def rollback_backup(backup_dir, backup_root=None, allowed_roots=None):
    broot = (Path(backup_root) if backup_root else BACKUP_ROOT).resolve()
    raw_bdir = Path(backup_dir)
    if raw_bdir.is_symlink():
        return {"status": "ERROR", "errors": ["backup_dir symlink rejected"]}
    bdir = raw_bdir.resolve()
    try:
        bdir.relative_to(broot)
    except ValueError:
        return {"status": "ERROR", "errors": [f"backup_dir must resolve inside {broot}"]}
    raw_meta = bdir / "meta.json"
    raw_bfile = bdir / "SKILL.md"
    if raw_meta.is_symlink() or raw_bfile.is_symlink():
        return {"status": "ERROR", "errors": ["backup meta.json or SKILL.md symlink rejected"]}
    meta_path = raw_meta.resolve()
    bfile = raw_bfile.resolve()
    if not meta_path.exists() or not bfile.exists():
        return {"status": "ERROR", "errors": ["backup directory missing meta.json or SKILL.md"]}
    try:
        meta_path.relative_to(broot)
        bfile.relative_to(broot)
    except ValueError:
        return {"status": "ERROR", "errors": ["backup file escapes backup root"]}
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    target, target_err = _validate_skill_target(meta.get("target_path", ""), meta.get("skill_name", ""), allowed_roots=allowed_roots)
    if target_err:
        return {"status": "ERROR", "errors": [f"invalid rollback target: {target_err}"]}
    shutil.copy2(bfile, target)
    return {"status": "ROLLED_BACK", "target": str(target), "from": str(bfile)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("paths", nargs="+")
    vp = sub.add_parser("validate-patch")
    vp.add_argument("patch")
    vf = sub.add_parser("verify")
    vf.add_argument("patch")
    vf.add_argument("--skill-md", required=True)
    ap_cmd = sub.add_parser("apply")
    ap_cmd.add_argument("patch")
    ap_cmd.add_argument("--skill-md", required=True)
    ap_cmd.add_argument("--approved-by-owner", action="store_true")
    rb = sub.add_parser("rollback")
    rb.add_argument("backup_dir")
    a = ap.parse_args(argv)

    if a.cmd == "collect":
        res = collect_traces(a.paths)
        print(json.dumps(res, indent=2))
        return 0 if res["status"] == "OK" else 2
    if a.cmd == "validate-patch":
        patch = json.loads(Path(a.patch).read_text(encoding="utf-8"))
        errs = validate_patch_dict(patch)
        print(json.dumps({"status": "PASS" if not errs else "INVALID", "errors": errs}, indent=2))
        return 0 if not errs else 1
    if a.cmd == "verify":
        patch = json.loads(Path(a.patch).read_text(encoding="utf-8"))
        res = verify_staged(patch, a.skill_md)
        res.pop("patched_text", None)
        print(json.dumps(res, indent=2))
        return 0 if res["status"] == "PASS" else 1
    if a.cmd == "apply":
        if not a.approved_by_owner:
            print(json.dumps({"status": "DENIED", "errors": ["apply requires explicit --approved-by-owner (never auto-applies)"]}, indent=2))
            return 2
        patch = json.loads(Path(a.patch).read_text(encoding="utf-8"))
        res = apply_patch(patch, a.skill_md)
        print(json.dumps(res, indent=2))
        return 0 if res["status"] == "APPLIED" else 1
    res = rollback_backup(a.backup_dir)
    print(json.dumps(res, indent=2))
    return 0 if res["status"] == "ROLLED_BACK" else 2


if __name__ == "__main__":
    sys.exit(main())
