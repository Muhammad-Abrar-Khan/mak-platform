# -*- coding: utf-8 -*-
"""Unit tests for Phase 4 governance: policy-check.py, outbound-gate.py, mak-approve.py, schemas."""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS = ROOT / "tools"


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, TOOLS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pc = _load("policy_check", "policy-check.py")
og = _load("outbound_gate", "outbound-gate.py")
ma = _load("mak_approve", "mak-approve.py")


def _email1_draft(**overrides):
    body = (
        "Saw your public Umbraco 13 repo uses manual dependency setup across several web projects. "
        "We documented a small checklist that trims startup drift without changing templates. "
        "Happy to share the plain text notes here if useful for your next upgrade cycle. "
        "No call needed unless you want details."
    )  # 49 words? Let's keep solidly 36-44 words
    base = {
        "draft_id": "email-001",
        "channel": "email",
        "sequence_step": 1,
        "subject": "umbraco startup checklist",
        "body": (
            "Noticed your public Umbraco 13 site uses manual composer registration across web projects. "
            "We put together a short checklist that reduces startup drift without changing templates. "
            "If helpful, reply and I can share the plain notes directly by text. Thanks for reading."
        ),
        "recipient": "alex@allowed.example",
        "recipient_record": {"email": "alex@allowed.example", "deliverable": True, "opt_out_reversed_first_reply": False},
        "suppression_list": ["stop@blocked.example"],
    }
    base.update(overrides)
    return base


class TestPolicyCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="pol-test-")
        self.root = Path(self.tmp.name)
        self.pause = self.root / "state" / "PAUSE"

    def tearDown(self):
        self.tmp.cleanup()

    def test_tiers_and_budgets(self):
        r_ok = pc.check_policy("read_only", "read", target="README.md", steps=5, elapsed_seconds=10, retries=0, pause_path=self.pause)
        self.assertEqual(r_ok["decision"], "PASS")

        r_write_ro = pc.check_policy("read_only", "write", target="README.md", pause_path=self.pause)
        self.assertEqual(r_write_ro["decision"], "DENY")

        r_ext_draft = pc.check_policy("draft_internal", "send", target="draft.json", pause_path=self.pause)
        self.assertEqual(r_ext_draft["decision"], "DENY")

        r_over_steps = pc.check_policy("read_only", "read", steps=31, pause_path=self.pause)
        self.assertEqual(r_over_steps["decision"], "DENY")

        r_over_wall = pc.check_policy("draft_internal", "write", elapsed_seconds=901, pause_path=self.pause)
        self.assertEqual(r_over_wall["decision"], "DENY")

        r_over_retry = pc.check_policy("external_write", "send", retries=2, has_token=True, pause_path=self.pause)
        self.assertEqual(r_over_retry["decision"], "DENY")

        r_no_tok = pc.check_policy("external_write", "send", has_token=False, pause_path=self.pause)
        self.assertEqual(r_no_tok["decision"], "DENY")

        r_tok = pc.check_policy("external_write", "send", has_token=True, pause_path=self.pause)
        self.assertEqual(r_tok["decision"], "PASS")

    def test_pause_and_protected_locks(self):
        self.pause.parent.mkdir(parents=True)
        self.pause.write_text("paused", encoding="utf-8")
        r = pc.check_policy("external_write", "send", has_token=True, pause_path=self.pause)
        self.assertEqual(r["decision"], "DENY")
        self.assertTrue(any("PAUSE" in x for x in r["reasons"]))

        # Protected read-only lock and hold-out lock
        self.assertEqual(pc.check_policy("draft_internal", "write", target="tools/git-safety-gate.py", pause_path=self.pause)["decision"], "DENY")
        self.assertEqual(pc.check_policy("read_only", "read", target="tests/routing_holdout.json", pause_path=self.pause)["decision"], "DENY")
        self.assertEqual(pc.check_policy("draft_internal", "write", target="state/PAUSE", pause_path=self.pause)["decision"], "DENY")
        self.assertEqual(pc.check_policy("bogus_tier", "read", pause_path=self.pause)["decision"], "DENY")
        # MSYS, double slash, ADS, trailing dot, and NaN budget bypasses
        self.assertEqual(pc.check_policy("draft_internal", "write", target="/d/AI-Engineering-Platform/tools/git-safety-gate.py", pause_path=self.pause)["decision"], "DENY")
        self.assertEqual(pc.check_policy("draft_internal", "write", target="tools//git-safety-gate.py", pause_path=self.pause)["decision"], "DENY")
        self.assertEqual(pc.check_policy("draft_internal", "write", target="tools/git-safety-gate.py::$DATA", pause_path=self.pause)["decision"], "DENY")
        self.assertEqual(pc.check_policy("draft_internal", "write", target="tools/git-safety-gate.py.", pause_path=self.pause)["decision"], "DENY")
        self.assertEqual(pc.check_policy("read_only", "read", elapsed_seconds=float("nan"), pause_path=self.pause)["decision"], "DENY")
        self.assertEqual(pc.check_policy("read_only", "read", elapsed_seconds=float("inf"), pause_path=self.pause)["decision"], "DENY")


class TestOutboundGateAndApprove(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="og-test-")
        self.root = Path(self.tmp.name)
        self.pol_path = self.root / "outbound-policy.json"
        pol = json.loads((ROOT / "config" / "outbound-policy.json").read_text(encoding="utf-8"))
        pol["allowlisted_domains"] = ["allowed.example"]
        pol["allowlisted_phones"] = ["+1-555-010-1234"]
        self.pol_path.write_text(json.dumps(pol), encoding="utf-8")
        self.token_dir = self.root / "state" / "approvals"
        self.pause = self.root / "state" / "PAUSE"

    def tearDown(self):
        self.tmp.cleanup()

    def _write_draft(self, d, name="draft.json"):
        p = self.root / name
        raw = json.dumps(d, indent=2).encode("utf-8")
        p.write_bytes(raw)
        return p, raw

    def test_valid_approved_single_use_and_edit_invalidates(self):
        with mock.patch.dict(os.environ, {"AI_PLATFORM_ROOT": str(self.root)}):
            d = _email1_draft()
            dp, raw = self._write_draft(d)

            # Missing token -> REJECT
            r0 = og.evaluate_draft(d, raw, require_token=True, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)
            self.assertEqual(r0["outcome"], "REJECT")
            self.assertTrue(any("missing approval token" in x for x in r0["rejects"]))

            # Mint token bound to exact draft SHA-256
            tok_path, tok, _ = ma.mint_token("email-001", dp, policy_path=self.pol_path)
            r1 = og.evaluate_draft(d, raw, require_token=True, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)
            self.assertEqual(r1["outcome"], "PASS", r1)

            # Editing even one character invalidates the token
            tampered_raw = raw.replace(b"checklist", b"checklists")
            r_tamper = og.evaluate_draft(json.loads(tampered_raw.decode()), tampered_raw, require_token=True, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)
            self.assertEqual(r_tamper["outcome"], "REJECT")
            self.assertTrue(any("hash mismatch" in x for x in r_tamper["rejects"]))

            # Consume single-use token -> second use REJECTed
            og.consume_token(tok_path)
            r2 = og.evaluate_draft(d, raw, require_token=True, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)
            self.assertEqual(r2["outcome"], "REJECT")
            self.assertTrue(any("already been used" in x for x in r2["rejects"]))

    def test_all_reject_rules(self):
        cases = [
            ("placeholder", _email1_draft(body="Hello {{FIRST_NAME}} " + "word " * 35), "placeholder"),
            ("banned_phrase", _email1_draft(body="Hope this finds you well " + "word " * 35), "banned phrase"),
            ("too_short", _email1_draft(body="Short note here."), "too short"),
            ("too_long", _email1_draft(body="word " * 60), "over length cap"),
            ("too_many_links", _email1_draft(body=_email1_draft()["body"] + " https://allowed.example/x"), "too many links"),
            ("html_body", _email1_draft(body="<p>" + _email1_draft()["body"] + "</p>"), "html"),
            ("undeliverable", _email1_draft(recipient_record={"email": "alex@allowed.example", "deliverable": False}), "deliverable"),
            ("mismatch", _email1_draft(recipient_record={"email": "other@allowed.example", "deliverable": True}), "does not match"),
            ("suppressed", _email1_draft(recipient="stop@blocked.example", recipient_record={"email": "stop@blocked.example", "deliverable": True}), "suppression"),
            ("secret", _email1_draft(body=_email1_draft()["body"] + " key=AKIA" + "0123456789ABCDEF"), "secret detected"),
        ]
        for label, d, needle in cases:
            with self.subTest(rule=label):
                _, raw = self._write_draft(d, name=f"{label}.json")
                r = og.evaluate_draft(d, raw, require_token=False, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)
                self.assertEqual(r["outcome"], "REJECT", f"{label}: {r}")
                self.assertTrue(any(needle.lower() in x.lower() for x in r["rejects"]), f"{label}: {r['rejects']}")

        # Pause file rejects even clean draft
        self.pause.parent.mkdir(parents=True, exist_ok=True)
        self.pause.write_text("paused", encoding="utf-8")
        d = _email1_draft()
        _, raw = self._write_draft(d)
        r = og.evaluate_draft(d, raw, require_token=False, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)
        self.assertEqual(r["outcome"], "REJECT")
        self.assertTrue(any("PAUSE" in x for x in r["rejects"]))

    def test_all_hold_rules_and_subject_warn_and_no_approve_all(self):
        # HOLD: non-allowlisted domain (in email address or link)
        d_dom = _email1_draft(recipient="lead@unknown.example", recipient_record={"email": "lead@unknown.example", "deliverable": True})
        _, raw = self._write_draft(d_dom)
        self.assertEqual(og.evaluate_draft(d_dom, raw, require_token=False, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)["outcome"], "HOLD")

        # HOLD: non-allowlisted phone
        d_ph = _email1_draft(body=_email1_draft()["body"] + " Call +44 20 7946 0958.")
        _, raw = self._write_draft(d_ph)
        self.assertEqual(og.evaluate_draft(d_ph, raw, require_token=False, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)["outcome"], "HOLD")

        # HOLD: money request
        d_mon = _email1_draft(body=_email1_draft()["body"] + " Please send wire transfer.")
        _, raw = self._write_draft(d_mon)
        self.assertEqual(og.evaluate_draft(d_mon, raw, require_token=False, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)["outcome"], "HOLD")

        # HOLD: quoting mak / system instructions
        d_ins = _email1_draft(body=_email1_draft()["body"] + " See SKILL.md rules.")
        _, raw = self._write_draft(d_ins)
        self.assertEqual(og.evaluate_draft(d_ins, raw, require_token=False, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)["outcome"], "HOLD")

        # HOLD: first reply after opt-out reversed
        d_opt = _email1_draft(recipient_record={"email": "alex@allowed.example", "deliverable": True, "opt_out_reversed_first_reply": True})
        _, raw = self._write_draft(d_opt)
        self.assertEqual(og.evaluate_draft(d_opt, raw, require_token=False, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)["outcome"], "HOLD")

        # WARN only: Email 1 subject uppercase / >5 words still PASSes
        d_warn = _email1_draft(subject="Quick Check On Your Current Umbraco Upgrade Roadmap")
        _, raw = self._write_draft(d_warn)
        rw = og.evaluate_draft(d_warn, raw, require_token=False, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)
        self.assertEqual(rw["outcome"], "PASS")
        self.assertTrue(len(rw["warnings"]) >= 1)

        # No approve-all & HOLD cannot be minted without explicit owner_ack
        with mock.patch.dict(os.environ, {"AI_PLATFORM_ROOT": str(self.root)}):
            d_mon_id = dict(d_mon, draft_id="hold-1")
            dp_h, _ = self._write_draft(d_mon_id, name="hold.json")
            with self.assertRaises(RuntimeError):
                ma.mint_token("hold-1", dp_h, owner_ack=False, policy_path=self.pol_path)
            with self.assertRaises(ValueError):
                ma.mint_token("all", dp_h, policy_path=self.pol_path)
            p_all = subprocess.run([sys.executable, str(TOOLS / "mak-approve.py"), "--all"], capture_output=True, text=True)
            self.assertEqual(p_all.returncode, 2)
            self.assertIn("forbidden", p_all.stdout.lower())

    def test_channel_caps_differ_linkedin_vs_social_vs_email1(self):
        li = {"draft_id": "li-1", "channel": "linkedin", "body": "word " * 80}
        self.assertEqual(og.evaluate_draft(li, json.dumps(li).encode(), require_token=False, policy_path=self.pol_path, pause_path=self.pause)["outcome"], "PASS")
        em1 = _email1_draft(body="word " * 80)
        self.assertEqual(og.evaluate_draft(em1, json.dumps(em1).encode(), require_token=False, policy_path=self.pol_path, pause_path=self.pause)["outcome"], "REJECT")

    def test_schemas_valid_json_and_required_fields(self):
        handoff = json.loads((ROOT / "schemas" / "subagent-handoff.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(set(handoff["required"]), {"original_task_spec", "status", "verified_facts", "files_touched", "open_risks", "next_action"})
        prog = json.loads((ROOT / "schemas" / "progress-state.schema.json").read_text(encoding="utf-8"))
        self.assertIn("budgets", prog["required"])
        self.assertIn("pause_state", prog["required"])

    def test_security_review_regressions(self):
        # Finding 1: draft_id path traversal rejected
        for bad_id in ("../../tmp/fake", "C:/x/tok", "a..b"):
            d = _email1_draft(draft_id=bad_id)
            r = og.evaluate_draft(d, json.dumps(d).encode(), require_token=True, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)
            self.assertEqual(r["outcome"], "REJECT")

        # Finding 5: _norm_domain preserves w.example.com; stale hold_acknowledged cannot clear new HOLD
        self.assertEqual(og._norm_domain("www.example.com"), "example.com")
        self.assertEqual(og._norm_domain("w.example.com"), "w.example.com")

        # Finding 5: locked consume rejects double-spend and honors authoritative records/suppressions
        with mock.patch.dict(os.environ, {"AI_PLATFORM_ROOT": str(self.root)}):
            d = _email1_draft(draft_id="lock-001")
            dp, raw = self._write_draft(d, name="lock.json")
            # Authoritative suppression overrides draft-supplied empty list
            r_sup = og.evaluate_draft(
                d, raw, require_token=False, policy_path=self.pol_path,
                pause_path=self.pause, authoritative_suppressions=["alex@allowed.example"],
            )
            self.assertEqual(r_sup["outcome"], "REJECT")
            # Mint with expected_raw_bytes (TOCTOU safe) + reject mismatched body draft_id
            d_mismatch = _email1_draft(draft_id="other-id")
            with self.assertRaises(ValueError):
                ma.mint_token("lock-001", dp, policy_path=self.pol_path, expected_raw_bytes=json.dumps(d_mismatch).encode())
            tok_path, _, _ = ma.mint_token("lock-001", dp, policy_path=self.pol_path, expected_raw_bytes=raw)
            # Duplicate mint fails with FileExistsError (atomic open 'x')
            with self.assertRaises(FileExistsError):
                ma.mint_token("lock-001", dp, policy_path=self.pol_path, expected_raw_bytes=raw)
            # First locked consume PASSes; second REJECTs
            c1 = og.evaluate_and_consume_locked(d, raw, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)
            self.assertEqual(c1["outcome"], "PASS")
            self.assertTrue(c1.get("token_consumed"))
            c2 = og.evaluate_and_consume_locked(d, raw, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)
            self.assertEqual(c2["outcome"], "REJECT")

            # Stale acknowledged_holds cannot clear a new HOLD condition
            d_hold = _email1_draft(draft_id="hold-002", body=_email1_draft()["body"] + " Please send wire transfer.")
            dp_h, raw_h = self._write_draft(d_hold, name="hold2.json")
            tok_h, _, _ = ma.mint_token("hold-002", dp_h, owner_ack=True, policy_path=self.pol_path, expected_raw_bytes=raw_h)
            tok_obj = json.loads(tok_h.read_text(encoding="utf-8"))
            tok_obj["acknowledged_holds"] = []  # simulate stale/missing specific HOLD ack
            tok_h.write_text(json.dumps(tok_obj), encoding="utf-8")
            rh = og.evaluate_draft(d_hold, raw_h, require_token=True, policy_path=self.pol_path, token_dir=self.token_dir, pause_path=self.pause)
            self.assertEqual(rh["outcome"], "HOLD")

        # Finding 9: SVG/iframe HTML tags, non-str content_type, bool sequence_step, IDN domain
        d_svg = _email1_draft(body=_email1_draft()["body"] + " <svg onload=1>")
        self.assertEqual(og.evaluate_draft(d_svg, json.dumps(d_svg).encode(), require_token=False, policy_path=self.pol_path, pause_path=self.pause)["outcome"], "REJECT")
        d_ct = _email1_draft(content_type=123)
        self.assertIn(og.evaluate_draft(d_ct, json.dumps(d_ct).encode(), require_token=False, policy_path=self.pol_path, pause_path=self.pause)["outcome"], ("PASS", "REJECT", "HOLD"))
        d_seq = _email1_draft(sequence_step=True)
        self.assertEqual(og.evaluate_draft(d_seq, json.dumps(d_seq).encode(), require_token=False, policy_path=self.pol_path, pause_path=self.pause)["outcome"], "REJECT")
        d_idn = _email1_draft(body=_email1_draft()["body"] + " https://exämple.com")
        self.assertEqual(og.evaluate_draft(d_idn, json.dumps(d_idn).encode(), require_token=False, policy_path=self.pol_path, pause_path=self.pause)["outcome"], "HOLD")


if __name__ == "__main__":
    unittest.main()
