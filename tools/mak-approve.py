#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak-approve: OWNER-ONLY terminal command to mint a single-use approval token.

Binds a single-use nonce token (with 24h expiry and exact acknowledged HOLD list) to the
exact SHA-256 hash of one draft file. Eliminates TOCTOU by hashing the previewed bytes.
No approve-all, no wildcards, no batch approval of HOLD items.

The agent MUST NEVER invoke this script (blocked by tools/git-safety-gate.py).
Run directly by the owner in their own terminal:
  python tools\\mak-approve.py <draft_id> --draft <path/to/draft.json>
"""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = Path(__file__).resolve().parent
DRAFT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,80}$")
TOKEN_TTL_SECONDS = 86400  # 24h expiry

_og_spec = importlib.util.spec_from_file_location("outbound_gate", TOOLS_DIR / "outbound-gate.py")
outbound_gate = importlib.util.module_from_spec(_og_spec)
_og_spec.loader.exec_module(outbound_gate)


def _state_dir():
    return Path(os.environ.get("AI_PLATFORM_ROOT", str(ROOT))) / "state" / "approvals"


def mint_token(draft_id, draft_path, owner_ack=False, policy_path=None, expected_raw_bytes=None):
    """Mint one single-use token file bound to exact draft SHA-256. Atomic exclusive creation."""
    if not DRAFT_ID_RE.match(draft_id or "") or ".." in draft_id or "*" in draft_id or draft_id.lower() in ("all", "batch"):
        raise ValueError("invalid draft_id (single explicit ID only; no traversal, wildcards, or 'all')")
    if expected_raw_bytes is not None:
        raw = expected_raw_bytes
    else:
        dp = Path(draft_path)
        if not dp.exists() or not dp.is_file():
            raise FileNotFoundError(f"draft not found: {dp}")
        raw = dp.read_bytes()
    draft = json.loads(raw.decode("utf-8"))
    if not isinstance(draft, dict):
        raise ValueError("draft JSON must be an object")
    body_id = str(draft.get("draft_id", "") or "").strip()
    if body_id and body_id != draft_id:
        raise ValueError(f"draft JSON draft_id '{body_id}' does not match CLI draft_id '{draft_id}'")

    verdict = outbound_gate.evaluate_draft(draft, raw_bytes=raw, require_token=False, policy_path=policy_path)
    if verdict["outcome"] == "REJECT":
        raise RuntimeError(f"cannot approve REJECTed draft: {verdict['rejects']}")
    if verdict["outcome"] == "ERROR":
        raise RuntimeError(f"cannot approve ERROR draft: {verdict['errors']}")
    if verdict["outcome"] == "HOLD" and not owner_ack:
        raise RuntimeError(f"HOLD draft requires explicit individual reading and confirmation: {verdict['holds']}")

    sha = hashlib.sha256(raw).hexdigest()
    now_epoch = int(time.time())
    tok = {
        "schema": 2,
        "draft_id": draft_id,
        "draft_sha256": sha,
        "channel": draft.get("channel", ""),
        "recipient": draft.get("recipient", ""),
        "hold_acknowledged": bool(verdict["outcome"] == "HOLD" and owner_ack),
        "acknowledged_holds": sorted(verdict["holds"]) if (verdict["outcome"] == "HOLD" and owner_ack) else [],
        "nonce": secrets.token_hex(16),
        "minted_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "expires_at": now_epoch + TOKEN_TTL_SECONDS,
        "used": False,
    }
    adir = _state_dir().resolve()
    adir.mkdir(parents=True, exist_ok=True)
    out = (adir / f"{draft_id}.json").resolve()
    out.relative_to(adir)
    # Atomic exclusive creation — eliminates race overwrite of an existing token
    with open(out, "x", encoding="utf-8") as fh:
        fh.write(json.dumps(tok, indent=2))
    return out, tok, verdict


def main(argv=None):
    if "--all" in (argv or sys.argv[1:]):
        print("ERROR: approve-all is forbidden. Approve one draft at a time.")
        return 2
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("draft_id", help="single unique draft ID (no wildcards)")
    ap.add_argument("--draft", required=True, help="path to exact draft JSON file")
    a = ap.parse_args(argv)

    if not sys.stdin.isatty():
        print("ERROR: mak-approve.py must be run interactively by the owner in a real terminal.")
        return 2

    dp = Path(a.draft)
    # Read ONCE before preview; pass exact bytes into mint_token to prevent TOCTOU edits
    raw = dp.read_bytes()
    draft = json.loads(raw.decode("utf-8"))
    verdict = outbound_gate.evaluate_draft(draft, raw_bytes=raw, require_token=False)
    print(f"Draft ID : {a.draft_id}")
    print(f"Channel  : {draft.get('channel')}  (sequence={draft.get('sequence_step', 1)})")
    print(f"Recipient: {draft.get('recipient')}")
    print(f"Subject  : {draft.get('subject', '')}")
    print("--- Body Preview ---")
    print(str(draft.get("body", "") or "")[:2000])
    print("--------------------")
    print(f"SHA-256  : {hashlib.sha256(raw).hexdigest()}")
    print(f"Pre-check: {verdict['outcome']}")
    for r in verdict["rejects"]:
        print(f"  REJECT: {r}")
    for h in verdict["holds"]:
        print(f"  HOLD  : {h}")
    for w in verdict["warnings"]:
        print(f"  WARN  : {w}")

    if verdict["outcome"] in ("REJECT", "ERROR"):
        print("Refusing to mint token for REJECT/ERROR draft. Fix issues first.")
        return 1

    prompt = f"Type the exact draft ID '{a.draft_id}' to approve this single draft"
    if verdict["outcome"] == "HOLD":
        prompt += " (ACKNOWLEDGING HOLD ITEMS ABOVE)"
    typed = input(prompt + ": ").strip()
    if typed != a.draft_id:
        print("Cancelled: confirmation did not match draft_id.")
        return 1

    out, _, _ = mint_token(a.draft_id, dp, owner_ack=(verdict["outcome"] == "HOLD"), expected_raw_bytes=raw)
    print(f"Token minted: {out} (single-use, expires in 24h, invalidated by any edit)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
