#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""policy-check: deterministic tier, budget, and protected-path enforcer for mak-scopes.json.

Fail-closed: missing policy, unknown tier, NaN/Inf/overflow budgets, protected path write,
or external_write while state/PAUSE exists returns DENY (exit 1) or ERROR (exit 2).
Note: CLI `--has-token` is caller-asserted (advisory) unless `--draft-id` is supplied to
verify an actual unused token file under state/approvals/.

CLI:
  python tools/policy-check.py --tier read_only|draft_internal|external_write
      --action read|write|delete|send|deploy|publish
      [--target <path>] [--steps N] [--elapsed S] [--retries R] [--draft-id ID] [--has-token] [--json]
"""
import argparse
import json
import math
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_POLICY = ROOT / "registry" / "mak-scopes.json"
READ_ACTIONS = {"read", "inspect", "search", "list", "status", "check", "lint", "scan", "smoke-test"}
WRITE_ACTIONS = {"write", "edit", "create", "modify", "delete", "rename", "move", "apply"}
EXTERNAL_ACTIONS = {"send", "email", "post", "publish", "deploy", "push", "release", "upload", "merge-pr", "create-pr"}
DRAFT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,80}$")


def _platform_root():
    return Path(os.environ.get("AI_PLATFORM_ROOT", str(ROOT)))


def _norm(p):
    s = str(p or "").strip().strip("'\"").replace("\\\\", "/").replace("\\", "/").lower()
    # Normalize MSYS drive paths (/d/... -> d:/...)
    s = re.sub(r"^/([a-z])(/|$)", r"\1:/", s)
    # Strip NTFS ADS (::...) and trailing dots/spaces
    s = re.sub(r"::.*$", "", s)
    s = re.sub(r"/+", "/", s)
    parts = [seg.rstrip(". ") for seg in s.split("/")]
    normed = "/".join(parts)
    if normed and not normed.startswith("/"):
        normed = os.path.normpath(normed).replace("\\", "/").lower()
    return normed.rstrip(". ")


def _canonical_candidates(target):
    cands = []
    if not target:
        return cands
    cands.append(_norm(target))
    try:
        tp = Path(target)
        if tp.exists() or tp.is_symlink():
            cands.append(_norm(str(tp.resolve())))
        else:
            cands.append(_norm(str((_platform_root() / target).resolve())))
    except OSError:
        pass
    return list(dict.fromkeys(c for c in cands if c))


def _matches_protected(target, protected_list):
    cands = _canonical_candidates(target)
    if not cands:
        return None
    root_n = _norm(_platform_root()).rstrip("/") + "/"
    for t in cands:
        rel = t[len(root_n):] if t.startswith(root_n) else t.lstrip("./")
        for raw_p in protected_list:
            is_dir_prefix = str(raw_p).replace("\\", "/").endswith("/")
            pp = _norm(raw_p).rstrip("/")
            if is_dir_prefix:
                if rel.startswith(pp + "/") or f"/{pp}/" in t or rel == pp:
                    return raw_p
            else:
                if rel == pp or t.endswith("/" + pp) or (pp == "tests/routing_holdout.json" and t.endswith("routing_holdout.json")):
                    return raw_p
    return None


def _token_file_valid(draft_id, token_dir=None):
    if not draft_id or not DRAFT_ID_RE.match(draft_id):
        return False
    tdir = (Path(token_dir) if token_dir else (_platform_root() / "state" / "approvals")).resolve()
    tp = (tdir / f"{draft_id}.json").resolve()
    try:
        tp.relative_to(tdir)
    except ValueError:
        return False
    if not tp.exists() or tp.is_symlink():
        return False
    try:
        tok = json.loads(tp.read_text(encoding="utf-8"))
        return isinstance(tok, dict) and tok.get("draft_id") == draft_id and tok.get("used") is False
    except Exception:
        return False


def check_policy(
    tier, action, target="", steps=0, elapsed_seconds=0.0, retries=0,
    has_token=False, draft_id="", token_dir=None, policy_path=None, pause_path=None,
):
    """Return structured dict with decision PASS | DENY | ERROR and reasons."""
    pp = Path(policy_path) if policy_path else DEFAULT_POLICY
    if not pp.exists():
        return {"decision": "ERROR", "reasons": [f"policy file missing: {pp}"]}
    try:
        policy = json.loads(pp.read_text(encoding="utf-8"))
        if not isinstance(policy, dict) or not isinstance(policy.get("tiers"), dict):
            return {"decision": "ERROR", "reasons": ["policy JSON missing 'tiers' object"]}
    except Exception as e:
        return {"decision": "ERROR", "reasons": [f"invalid policy JSON: {type(e).__name__}"]}

    tiers = policy["tiers"]
    if tier not in tiers:
        return {"decision": "DENY", "reasons": [f"unknown tier '{tier}'"]}
    spec = tiers[tier]
    reasons = []
    act = (action or "").lower().strip()
    if not act:
        return {"decision": "DENY", "reasons": ["action is empty"]}

    # Protected read-only locks
    prot = _matches_protected(target, policy.get("protected_paths", []))
    if prot:
        if prot in ("tests/routing_holdout.json", "state/"):
            reasons.append(f"target '{target}' is locked ({prot})")
        elif act in WRITE_ACTIONS or act in EXTERNAL_ACTIONS or act not in READ_ACTIONS:
            reasons.append(f"protected path '{prot}' is read-only for action '{act}'")

    # Tier capability checks
    if act in EXTERNAL_ACTIONS and not spec.get("allow_external", False):
        reasons.append(f"action '{act}' requires external_write tier (got '{tier}')")
    if act in WRITE_ACTIONS and not spec.get("allow_write", False):
        reasons.append(f"action '{act}' not allowed in tier '{tier}' (allow_write=false)")
    if act not in READ_ACTIONS and act not in WRITE_ACTIONS and act not in EXTERNAL_ACTIONS:
        reasons.append(f"unrecognized action '{act}' (fail-closed)")

    # Kill switch
    pf = Path(pause_path) if pause_path else (_platform_root() / "state" / "PAUSE")
    if (tier == "external_write" or act in EXTERNAL_ACTIONS) and spec.get("blocked_when_pause_file", True) and pf.exists():
        reasons.append("kill switch active: state/PAUSE exists; external_write blocked")

    # Approval token gate
    token_ok = _token_file_valid(draft_id, token_dir=token_dir) if draft_id else bool(has_token)
    token_advisory = bool(has_token and not draft_id)
    if spec.get("require_approval_token", False) and (act in EXTERNAL_ACTIONS or tier == "external_write") and not token_ok:
        reasons.append("external_write requires a valid single-use owner approval token")

    # Hard budgets (reject NaN, Inf, and negative counters)
    budgets = spec.get("budgets", {})
    for bname, val in (("steps", steps), ("elapsed_seconds", elapsed_seconds), ("retries", retries)):
        if isinstance(val, bool) or not isinstance(val, (int, float)) or math.isnan(val) or math.isinf(val) or val < 0:
            reasons.append(f"invalid budget counter '{bname}'")
    if not any("invalid budget counter" in r for r in reasons):
        max_steps = budgets.get("max_steps")
        max_wall = budgets.get("max_wall_seconds")
        max_retries = budgets.get("max_retries")
        if isinstance(max_steps, (int, float)) and steps > max_steps:
            reasons.append(f"budget exceeded: steps {steps} > max_steps {max_steps}")
        if isinstance(max_wall, (int, float)) and elapsed_seconds > max_wall:
            reasons.append(f"budget exceeded: elapsed {elapsed_seconds}s > max_wall_seconds {max_wall}s")
        if isinstance(max_retries, (int, float)) and retries > max_retries:
            reasons.append(f"budget exceeded: retries {retries} > max_retries {max_retries}")

    return {
        "decision": "DENY" if reasons else "PASS",
        "tier": tier,
        "action": act,
        "target": target,
        "token_advisory": token_advisory,
        "reasons": reasons,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tier", required=True)
    ap.add_argument("--action", required=True)
    ap.add_argument("--target", default="")
    ap.add_argument("--steps", type=int, default=0)
    ap.add_argument("--elapsed", type=float, default=0.0)
    ap.add_argument("--retries", type=int, default=0)
    ap.add_argument("--draft-id", default="", help="verify an actual unused token file under state/approvals/")
    ap.add_argument("--has-token", action="store_true", help="advisory caller-asserted flag only")
    ap.add_argument("--policy", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    res = check_policy(
        tier=a.tier,
        action=a.action,
        target=a.target,
        steps=a.steps,
        elapsed_seconds=a.elapsed,
        retries=a.retries,
        has_token=a.has_token,
        draft_id=a.draft_id,
        policy_path=a.policy or None,
    )
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"policy-check: {res['decision']} (tier={a.tier}, action={a.action})")
        for r in res["reasons"]:
            print(f"  - {r}")
    if res["decision"] == "ERROR":
        return 2
    return 0 if res["decision"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
