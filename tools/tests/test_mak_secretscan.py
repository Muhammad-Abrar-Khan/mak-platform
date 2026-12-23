# -*- coding: utf-8 -*-
"""Unit tests for tools/mak_secretscan.py using SYNTHETIC fake secrets only."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "mak_secretscan.py"
spec = importlib.util.spec_from_file_location("mak_secretscan", SCRIPT)
ss = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ss)


class TestMakSecretScan(unittest.TestCase):
    def test_detects_all_required_patterns_and_masks_values(self):
        fakes = {
            "api_sk_key": "sk-" + "TESTFAKEKEY" + "1234567890abcdef",
            "stripe_live_key": "sk_" + "live_" + "FAKE1234567890abcdef",
            "aws_access_key": "AKIA" + "0123456789ABCDEF",
            "github_token": "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz012345",
            "jwt_token": "eyJ" + "hbGciOiJIUzI1NiJ9" + "." + "eyJzdWIiOiIxMjM0NTY3ODkwIn0" + "." + "SflKxwRJSMeKKF2QT4",
            "mongodb_srv_uri": "mongodb+srv://" + "demoUser:FakePass99" + "@cluster0.example.net/db",
            "supabase_service_role": "service_role" + "=" + "FakeSupabaseRoleToken1234567890",
            "private_key_block": "-----BEGIN " + "RSA PRIVATE KEY-----",
            "conn_string_password": "Password=" + "FakeDbPass12345!",
            "uri_with_password": "https://" + "svc:FakeUriPass99" + "@api.example.com/v1",
        }
        text = "\n".join(f"line_{k} = \"{v}\"" for k, v in fakes.items())
        findings, errors = ss.scan_text(text, source="synthetic.txt")
        self.assertEqual(errors, [])
        rules_found = {f["rule"] for f in findings}
        for expected_rule in fakes:
            self.assertIn(expected_rule, rules_found, f"missing rule {expected_rule}; got {rules_found}")
        serialized = json.dumps(findings)
        for rule, raw in fakes.items():
            # Full fake secret must NEVER appear in output
            if rule == "private_key_block":
                continue
            self.assertNotIn(raw, serialized, f"raw secret leaked for {rule}")
        for f in findings:
            self.assertTrue(f["masked"].endswith("***") or f["masked"] == "****")
            self.assertEqual(f["file"], "synthetic.txt")
            self.assertGreater(f["line"], 0)

    def test_high_entropy_and_sha256_non_false_positive(self):
        fake_ent = "Qz8vM2pL9xK4wR7nT5yB1cF6hJ3dN0sA"
        sample = f'my_secret_blob = "{fake_ent}"\n'
        findings, errors = ss.scan_text(sample, source="ent.py")
        self.assertEqual(errors, [])
        self.assertTrue(any(f["rule"] == "high_entropy_string" for f in findings))
        self.assertNotIn(fake_ent, json.dumps(findings))

        sha_line = 'dest_sha256 = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"\n'
        f2, e2 = ss.scan_text(sha_line, source="manifest.json")
        self.assertEqual((f2, e2), ([], []))

    def test_missing_or_unreadable_file_returns_error_not_clean(self):
        with tempfile.TemporaryDirectory(prefix="ss-test-") as tmp:
            t = Path(tmp)
            missing = t / "does-not-exist.txt"
            f, e = ss.scan_file(missing)
            self.assertEqual(f, [])
            self.assertTrue(e and e[0]["kind"] == "ERROR")

            bad_utf8 = t / "bad.bin"
            bad_utf8.write_bytes(b"\xff\xfe\xfa\xfb")
            f2, e2 = ss.scan_file(bad_utf8)
            self.assertEqual(f2, [])
            self.assertTrue(e2 and e2[0]["kind"] == "ERROR")

            # CLI must exit 2 on ERROR
            p = subprocess.run([sys.executable, str(SCRIPT), str(missing), "--json"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 2)
            data = json.loads(p.stdout)
            self.assertEqual(data["status"], "ERROR")

    def test_scanner_exception_returns_error(self):
        f, e = ss.scan_text(None, source="bad-input")  # type: ignore[arg-type]
        self.assertEqual(f, [])
        self.assertTrue(e and e[0]["kind"] == "ERROR")

    def test_cli_clean_and_finding_exit_codes(self):
        with tempfile.TemporaryDirectory(prefix="ss-cli-") as tmp:
            t = Path(tmp)
            clean = t / "clean.txt"
            clean.write_text("hello world\nno secrets here\n", encoding="utf-8")
            p0 = subprocess.run([sys.executable, str(SCRIPT), str(clean)], capture_output=True, text=True)
            self.assertEqual(p0.returncode, 0)
            self.assertIn("PASS", p0.stdout)

            dirty = t / "dirty.txt"
            fake = "AKIA" + "9988776655443322"
            dirty.write_text(f"key={fake}\n", encoding="utf-8")
            p1 = subprocess.run([sys.executable, str(SCRIPT), str(dirty), "--json"], capture_output=True, text=True)
            self.assertEqual(p1.returncode, 1)
            self.assertNotIn(fake, p1.stdout)
            self.assertIn("AKIA***", p1.stdout)

    def test_security_review_regressions(self):
        # Short secrets < 12 chars fully masked
        self.assertEqual(ss.mask_secret("abcd123456"), "****")
        self.assertEqual(ss.mask_secret("abcd12345678"), "abcd***")

        # Span-based entropy dedupe catches a second secret on the same line
        fake_sk = "sk-" + "TESTFAKEKEY" + "1234567890abcdef"
        fake_ent = "Qz8vM2pL9xK4wR7nT5yB1cF6hJ3dN0sA"
        line = f'{{"a":"{fake_sk}","b":"{fake_ent}"}}'
        f, e = ss.scan_text(line, source="j.jsonl")
        self.assertEqual(e, [])
        rules = {x["rule"] for x in f}
        self.assertIn("api_sk_key", rules)
        self.assertIn("high_entropy_string", rules)

        # Exception message does not echo raw error content
        secret_msg = "boom_" + "SECRETVAL999999"
        f2, e2 = ss.scan_text(12345, source="bad")  # type: ignore[arg-type]
        self.assertEqual(f2, [])
        self.assertNotIn(secret_msg, json.dumps(e2))
        self.assertIn("scan failure", e2[0]["message"])


if __name__ == "__main__":
    unittest.main()
