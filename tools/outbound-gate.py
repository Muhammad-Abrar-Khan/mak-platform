#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""outbound-gate: deterministic, zero-model pre-send gate (original stdlib implementation).

Validates a single outbound draft JSON against config/outbound-policy.json, recipient
record (authoritative --records preferred over draft-embedded), suppression list
(--suppression preferred), shared mak_secretscan, state/PAUSE kill switch, and a single-use
SHA-256-bound owner approval token under state/approvals/<draft_id>.json.

Outcomes:
  PASS   (exit 0) — all checks passed (warnings may still be present)
  HOLD   (exit 3) — owner must read individually; never batch-approved
  REJECT (exit 1) — must fix before approval or send
  ERROR  (exit 2) — missing/invalid inputs or scanner crash (fail-closed)
"""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = Path(__file__).resolve().parent
DRAFT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,80}$")

_ss_spec = importlib.util.spec_from_file_location("mak_secretscan", TOOLS_DIR / "mak_secretscan.py")
mak_secretscan = importlib.util.module_from_spec(_ss_spec)
_ss_spec.loader.exec_module(mak_secretscan)

PLACEHOLDER_PATTERNS = [
    re.compile(r"\{\{[^}]+\}\}"),
    re.compile(r"\{[A-Z][A-Z0-9_]{1,30}\}"),
    re.compile(r"\[[A-Z][A-Z0-9 _-]{1,30}\]"),
    re.compile(r"<[A-Z][A-Z0-9_]{1,30}>"),
    re.compile(r"%[A-Z][A-Z0-9_]{1,30}%"),
    re.compile(r"\b(?:TODO|TBD|FIXME|INSERT_[A-Z0-9_]+)\b"),
]
HTML_TAG_RE = re.compile(
    r"</?(?:html|body|div|span|p|br|a|img|table|tr|td|script|style|svg|iframe|object|embed|form|meta|link|base|video|audio|source|canvas|h[1-6]|ul|ol|li|strong|em|b|i)\b[^>]*>",
    re.I,
)
URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)([a-z0-9.-]+\.[a-z]{2,})(?::\d+)?(?:/[^\s<>'\"]*)?")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
IDN_RE = re.compile(r"(?i)(?:https?://[^\s/]*[^\x00-\x7f]|[^\s@]*[^\x00-\x7f][^\s@]*@|[^\s@]+@[^\s@]*[^\x00-\x7f])")
PHONE_RE = re.compile(r"(?<!\w)(?:\+\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?)?\d{3,4}[\s.-]\d{3,4}(?:[\s.-]\d{2,4})?(?!\w)")


def _platform_root():
    return Path(os.environ.get("AI_PLATFORM_ROOT", str(ROOT)))


def _norm_domain(d):
    return re.sub(r"^www\.", "", (d or "").lower().strip())


def _norm_phone(p):
    return re.sub(r"\D+", "", str(p or ""))


def _load_policy(policy_path=None):
    pp = Path(policy_path) if policy_path else (ROOT / "config" / "outbound-policy.json")
    if not pp.exists():
        raise FileNotFoundError(f"outbound policy missing: {pp}")
    pol = json.loads(pp.read_text(encoding="utf-8"))
    if not isinstance(pol, dict) or not isinstance(pol.get("channels"), dict):
        raise ValueError("invalid outbound-policy.json")
    return pol


def _word_count(text):
    return len(re.findall(r"\S+", text or ""))


def _resolve_token_path(draft_id, token_dir=None):
    if not draft_id or not DRAFT_ID_RE.match(draft_id) or ".." in draft_id:
        return None, "invalid draft_id format (path traversal / unsafe characters rejected)"
    tdir = (Path(token_dir) if token_dir else (_platform_root() / "state" / "approvals")).resolve()
    tp = (tdir / f"{draft_id}.json").resolve()
    try:
        tp.relative_to(tdir)
    except ValueError:
        return None, "approval token path escapes approvals directory"
    if tp.is_symlink():
        return None, "approval token symlink rejected"
    return tp, None


def _acquire_lock(lock_path, timeout_s=3.0):
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode("ascii"))
            os.close(fd)
            return True
        except FileExistsError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.05)


def _release_lock(lock_path):
    try:
        Path(lock_path).unlink()
    except OSError:
        pass


def evaluate_draft(
    draft, raw_bytes, require_token=True, policy_path=None, token_dir=None, pause_path=None,
    authoritative_records=None, authoritative_suppressions=None,
):
    rejects, holds, warnings, errors = [], [], [], []
    try:
        pol = _load_policy(policy_path)
    except BaseException as e:
        return {"outcome": "ERROR", "rejects": [], "holds": [], "warnings": [], "errors": [f"policy load failed: {type(e).__name__}"]}

    if not isinstance(draft, dict):
        return {"outcome": "ERROR", "rejects": [], "holds": [], "warnings": [], "errors": ["draft JSON must be an object"]}

    channel = str(draft.get("channel") or "").lower().strip()
    channels = pol.get("channels", {})
    if channel not in channels:
        return {"outcome": "REJECT", "rejects": [f"unknown channel '{channel}'"], "holds": [], "warnings": [], "errors": []}

    raw_seq = draft.get("sequence_step", 1)
    if isinstance(raw_seq, bool) or not isinstance(raw_seq, int) or raw_seq < 1:
        return {"outcome": "REJECT", "rejects": ["sequence_step must be a positive integer"], "holds": [], "warnings": [], "errors": []}
    seq_step = raw_seq

    ch_cfg = channels[channel]
    if channel == "email" and seq_step == 1 and isinstance(ch_cfg.get("email_1"), dict):
        cap_cfg = {**ch_cfg, **ch_cfg["email_1"]}
    else:
        cap_cfg = ch_cfg

    subject = str(draft.get("subject") or "")
    body = str(draft.get("body") or "")
    combined = f"{subject}\n{body}"
    low_combined = combined.lower()
    recipient = str(draft.get("recipient") or "").strip()
    if authoritative_records is not None:
        rec = authoritative_records.get(recipient.lower(), {}) if isinstance(authoritative_records, dict) else {}
    else:
        rec = draft.get("recipient_record") if isinstance(draft.get("recipient_record"), dict) else {}
    if authoritative_suppressions is not None:
        suppressed = {str(x).strip().lower() for x in authoritative_suppressions}
    else:
        suppressed = {str(x).strip().lower() for x in (draft.get("suppression_list") or [])}
    draft_id = str(draft.get("draft_id") or "").strip()

    # 1. Kill switch
    pf = Path(pause_path) if pause_path else (_platform_root() / "state" / "PAUSE")
    if pf.exists():
        rejects.append("state/PAUSE kill switch is active")

    # 2. Unfilled placeholders / merge tags
    for pat in PLACEHOLDER_PATTERNS:
        m = pat.search(combined)
        if m:
            rejects.append(f"unfilled placeholder detected: {m.group(0)[:40]}")

    # 3. Banned phrases
    for phrase in pol.get("banned_phrases", []):
        if phrase and phrase.lower() in low_combined:
            rejects.append(f"banned phrase: '{phrase}'")

    # 4. Length caps
    wc = _word_count(body)
    min_w = cap_cfg.get("min_words")
    max_w = cap_cfg.get("max_words")
    if isinstance(min_w, int) and wc < min_w:
        rejects.append(f"body too short: {wc} words (min {min_w} for {channel} step {seq_step})")
    if isinstance(max_w, int) and wc > max_w:
        rejects.append(f"body over length cap: {wc} words (max {max_w} for {channel} step {seq_step})")

    # 5. Links count
    urls = list(URL_RE.finditer(body))
    max_links = cap_cfg.get("max_links", 0)
    if len(urls) > max_links:
        rejects.append(f"too many links: {len(urls)} found (max {max_links})")

    # 6. HTML body check (plain text default)
    ctype = str(draft.get("content_type") or "").lower()
    if cap_cfg.get("plain_text_only", True) and (ctype == "text/html" or HTML_TAG_RE.search(body)):
        rejects.append("HTML body detected (plain text is required by default)")

    # 7. Subject rule for Email 1 (WARN only)
    if channel == "email" and seq_step == 1 and subject:
        s_words = re.findall(r"\S+", subject)
        smin = cap_cfg.get("subject_min_words", 2)
        smax = cap_cfg.get("subject_max_words", 5)
        if len(s_words) < smin or len(s_words) > smax:
            warnings.append(f"Email 1 subject has {len(s_words)} words (recommended {smin}-{smax})")
        if cap_cfg.get("subject_lowercase_warn", True) and subject != subject.lower():
            warnings.append("Email 1 subject should be lowercase")

    # 8. Recipient deliverability, record match, suppression list
    if channel == "email":
        if not recipient:
            rejects.append("missing recipient address")
        if rec.get("deliverable") is not True:
            rejects.append("recipient address is not marked deliverable")
        rec_email = str(rec.get("email") or "").strip().lower()
        if not rec_email or recipient.lower() != rec_email:
            rejects.append("recipient does not match stored recipient_record")
    if recipient and recipient.lower() in suppressed:
        rejects.append("recipient is on the suppression list")

    # 9. Secrets via shared mak_secretscan
    sec_findings, sec_errors = mak_secretscan.scan_text(combined, source=draft_id or "<draft>")
    for sf in sec_findings:
        rejects.append(f"secret detected: {sf['rule']} {sf['masked']} (line {sf['line']})")
    for se in sec_errors:
        errors.append(f"secret scan error: {se['message']}")

    # 10. HOLD checks (owner must read individually; never batch-approved)
    allowed_domains = {_norm_domain(d) for d in pol.get("allowlisted_domains", []) if d}
    full_text = f"{combined}\n{recipient}"
    if IDN_RE.search(full_text):
        holds.append("non-ASCII / IDN domain or email address requires owner review")
    for m in URL_RE.finditer(full_text):
        dom = _norm_domain(m.group(1))
        if dom not in allowed_domains:
            holds.append(f"link domain not in allowlist: {dom}")
    for m in EMAIL_RE.finditer(full_text):
        dom = _norm_domain(m.group(1))
        if dom not in allowed_domains:
            holds.append(f"email domain not in allowlist: {dom}")

    allowed_phones = {_norm_phone(p) for p in pol.get("allowlisted_phones", []) if _norm_phone(p)}
    for m in PHONE_RE.finditer(combined):
        ph_norm = _norm_phone(m.group(0))
        if len(ph_norm) >= 7 and ph_norm not in allowed_phones:
            holds.append(f"phone number not in allowlist: {m.group(0)}")

    for term in pol.get("money_request_terms", []):
        if term and re.search(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])", low_combined):
            holds.append(f"possible request to send money: '{term}'")

    for marker in pol.get("instruction_leak_markers", []):
        if marker and marker.lower() in low_combined:
            holds.append(f"text quotes mak/system instruction marker: '{marker}'")

    if rec.get("opt_out_reversed_first_reply") is True:
        holds.append("first reply after an opt-out reversal requires owner review")

    # 11. Single-use SHA-256-bound approval token check (path-confined & exact-HOLD verified)
    token_path = None
    tok_acks_all_holds = False
    if require_token:
        tp, path_err = _resolve_token_path(draft_id, token_dir=token_dir)
        if path_err:
            rejects.append(path_err)
        elif not tp.exists():
            rejects.append(f"missing approval token for draft_id '{draft_id}'")
        else:
            try:
                tok = json.loads(tp.read_text(encoding="utf-8"))
                if not isinstance(tok, dict):
                    raise ValueError("token must be object")
                draft_sha = hashlib.sha256(raw_bytes).hexdigest()
                exp = tok.get("expires_at")
                if isinstance(exp, (int, float)) and time.time() > exp:
                    rejects.append("approval token has expired")
                elif tok.get("used") is True:
                    rejects.append("approval token has already been used (single-use)")
                elif tok.get("draft_sha256") != draft_sha:
                    rejects.append("approval token hash mismatch (draft was modified after approval)")
                elif tok.get("draft_id") != draft_id:
                    rejects.append("approval token draft_id mismatch")
                else:
                    token_path = str(tp)
                    if holds:
                        acked_set = set(tok.get("acknowledged_holds") or [])
                        # Stale hold_acknowledged cannot clear newly triggered HOLD rules
                        if tok.get("hold_acknowledged") is True and set(holds).issubset(acked_set):
                            tok_acks_all_holds = True
                        else:
                            holds.append("HOLD items were not individually acknowledged in owner approval token")
            except Exception as e:
                rejects.append(f"invalid approval token ({type(e).__name__})")

    if errors:
        outcome = "ERROR"
    elif rejects:
        outcome = "REJECT"
    elif holds:
        outcome = "PASS" if tok_acks_all_holds else "HOLD"
    else:
        outcome = "PASS"

    return {
        "outcome": outcome,
        "draft_id": draft_id,
        "channel": channel,
        "word_count": wc,
        "link_count": len(urls),
        "rejects": rejects,
        "holds": holds,
        "warnings": warnings,
        "errors": errors,
        "token_path": token_path,
    }


def consume_token(token_path):
    """Consume a validated token atomically under an exclusive lock file."""
    tp = Path(token_path).resolve()
    lock = tp.with_name(tp.name + ".lock")
    if not _acquire_lock(lock):
        raise RuntimeError("could not acquire token lock")
    try:
        tok = json.loads(tp.read_text(encoding="utf-8"))
        if tok.get("used") is True:
            raise RuntimeError("token already used")
        tok["used"] = True
        tmp = tp.with_name(tp.name + ".tmp")
        tmp.write_text(json.dumps(tok, indent=2), encoding="utf-8")
        os.replace(tmp, tp)
    finally:
        _release_lock(lock)


def evaluate_and_consume_locked(
    draft, raw_bytes, policy_path=None, token_dir=None, pause_path=None,
    authoritative_records=None, authoritative_suppressions=None,
):
    """Verify and consume single-use token atomically under one lock (prevents concurrent double-spend)."""
    draft_id = str(draft.get("draft_id") or "").strip() if isinstance(draft, dict) else ""
    tp, path_err = _resolve_token_path(draft_id, token_dir=token_dir)
    if path_err:
        return {"outcome": "REJECT", "draft_id": draft_id, "rejects": [path_err], "holds": [], "warnings": [], "errors": []}
    tp.parent.mkdir(parents=True, exist_ok=True)
    lock = tp.with_name(tp.name + ".lock")
    if not _acquire_lock(lock):
        return {"outcome": "ERROR", "draft_id": draft_id, "rejects": [], "holds": [], "warnings": [], "errors": ["could not acquire token lock"]}
    try:
        res = evaluate_draft(
            draft, raw_bytes=raw_bytes, require_token=True, policy_path=policy_path,
            token_dir=token_dir, pause_path=pause_path,
            authoritative_records=authoritative_records,
            authoritative_suppressions=authoritative_suppressions,
        )
        if res["outcome"] == "PASS" and res.get("token_path"):
            # Re-verify PAUSE right before consuming
            pf = Path(pause_path) if pause_path else (_platform_root() / "state" / "PAUSE")
            if pf.exists():
                res["outcome"] = "REJECT"
                res["rejects"].append("state/PAUSE activated before token consume")
                return res
            tok = json.loads(tp.read_text(encoding="utf-8"))
            if tok.get("used") is True:
                res["outcome"] = "REJECT"
                res["rejects"].append("approval token has already been used (single-use)")
                return res
            tok["used"] = True
            tmp = tp.with_name(tp.name + ".tmp")
            tmp.write_text(json.dumps(tok, indent=2), encoding="utf-8")
            os.replace(tmp, tp)
            res["token_consumed"] = True
        return res
    finally:
        _release_lock(lock)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("draft", help="path to draft JSON")
    ap.add_argument("--policy", default="")
    ap.add_argument("--records", default="", help="authoritative recipient records JSON path")
    ap.add_argument("--suppression", default="", help="authoritative suppression list JSON path")
    ap.add_argument("--consume", action="store_true", help="atomically mark single-use token used if outcome is PASS")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    dp = Path(a.draft)
    if not dp.exists():
        msg = {"outcome": "ERROR", "errors": [f"draft not found: {dp}"]}
        print(json.dumps(msg, indent=2) if a.json else f"outbound-gate: ERROR - draft not found: {dp}")
        return 2
    try:
        raw = dp.read_bytes()
        draft = json.loads(raw.decode("utf-8"))
        auth_rec = json.loads(Path(a.records).read_text(encoding="utf-8")) if a.records else None
        auth_sup = json.loads(Path(a.suppression).read_text(encoding="utf-8")) if a.suppression else None
    except Exception as e:
        msg = {"outcome": "ERROR", "errors": [f"invalid input JSON: {type(e).__name__}"]}
        print(json.dumps(msg, indent=2) if a.json else f"outbound-gate: ERROR - invalid input JSON: {type(e).__name__}")
        return 2

    if a.consume:
        res = evaluate_and_consume_locked(
            draft, raw_bytes=raw, policy_path=a.policy or None,
            authoritative_records=auth_rec, authoritative_suppressions=auth_sup,
        )
    else:
        res = evaluate_draft(
            draft, raw_bytes=raw, require_token=True, policy_path=a.policy or None,
            authoritative_records=auth_rec, authoritative_suppressions=auth_sup,
        )

    if a.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"outbound-gate: {res['outcome']} (draft={res.get('draft_id')}, channel={res.get('channel')}, words={res.get('word_count')}, links={res.get('link_count')})")
        for r in res["rejects"]:
            print(f"  REJECT: {r}")
        for h in res["holds"]:
            print(f"  HOLD  : {h}")
        for w in res["warnings"]:
            print(f"  WARN  : {w}")
        for e in res["errors"]:
            print(f"  ERROR : {e}")

    return {"PASS": 0, "REJECT": 1, "ERROR": 2, "HOLD": 3}[res["outcome"]]


if __name__ == "__main__":
    sys.exit(main())
