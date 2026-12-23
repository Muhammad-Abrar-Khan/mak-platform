#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for tools/mak-project-report.py (stdlib + unittest)."""
import contextlib
import importlib.util
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

REPORT_TOOL = Path(__file__).resolve().parent.parent / "mak-project-report.py"
spec = importlib.util.spec_from_file_location("mak_project_report", REPORT_TOOL)
rep_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rep_mod)


class TestMakProjectReport(unittest.TestCase):
    def test_all_types_list_every_required_check_without_skipping(self):
        for page_type, expected in rep_mod.AUTO_CHECKS.items():
            with self.subTest(page_type=page_type):
                rep = rep_mod.build_report(page_type, project_path="/demo")
                ids = [c["id"] for c in rep["checks"]]
                self.assertEqual(ids, [cid for cid, _ in expected])
                self.assertEqual(rep["summary"]["total"], len(expected))
                self.assertEqual(rep["summary"]["cant_verify"], len(expected))
                self.assertEqual(rep["overall"], "CAN'T VERIFY")
                for c in rep["checks"]:
                    self.assertIn(c["status"], rep_mod.VALID_STATUSES)

    def test_check_lists_match_skill_md_section_4(self):
        text = (REPORT_TOOL.parent.parent / "skills" / "mak" / "SKILL.md").read_text(encoding="utf-8")
        section = text.split("## 4.", 1)[1].split("\n## ", 1)[0]
        found = {m.group(1): [x.strip() for x in m.group(2).rstrip(".").split(" + ")]
                 for m in re.finditer(r"^- \*\*[^*]+\*\* \(`([a-z]+)`\): (.+)$", section, re.M)}
        self.assertEqual(found, {t: [label for _, label in checks] for t, checks in rep_mod.AUTO_CHECKS.items()})

    def test_pass_without_evidence_downgrades_to_cant_verify(self):
        with tempfile.TemporaryDirectory(prefix="mak-rep-ev-") as tmp:
            (Path(tmp) / "reports").mkdir()
            (Path(tmp) / "reports" / "visual-qa.md").write_text("5 sheets checked", encoding="utf-8")
            supplied = {
                "checks": {
                    "seo_geo_aeo": {"status": "PASS", "evidence": ""},
                    "schema_eligibility": {"status": "PASS", "evidence": "looks good"},
                    "product_image_qa": {"status": "PASS", "evidence": "python tools/optional/mak-image-audit.py imgs"},
                    "product_data_match": {"status": "PASS", "evidence": "I looked at the git and it seems fine"},
                    "mobile_performance": {"status": "PASS", "evidence": "https://example.com/lighthouse.html"},
                    "minimalist_visual_qa": {"status": "PASS", "evidence": "reports/visual-qa.md"},
                    "forms_flows": {"status": "PASS", "evidence": "reports/this-file-does-not-exist.md"},
                    "security_quick_pass": {"status": "FAIL", "evidence": "src/api.ts:42", "reason": "missing authz check"},
                    "conversion_tracking": {"status": "UNKNOWN", "evidence": ""},
                }
            }
            rep = rep_mod.build_report("ecommerce", project_path=tmp, supplied=supplied)
        by_id = {c["id"]: c for c in rep["checks"]}
        want = {"seo_geo_aeo": "CAN'T VERIFY", "schema_eligibility": "CAN'T VERIFY", "product_image_qa": "PASS",
                "product_data_match": "CAN'T VERIFY", "mobile_performance": "PASS", "minimalist_visual_qa": "PASS",
                "forms_flows": "CAN'T VERIFY", "security_quick_pass": "FAIL", "conversion_tracking": "CAN'T VERIFY"}
        self.assertEqual({k: v["status"] for k, v in by_id.items()}, want)
        self.assertIn("file not found", by_id["forms_flows"]["reason"])
        self.assertEqual(rep["overall"], "FAIL")
        self.assertEqual((rep["summary"]["pass"], rep["summary"]["fail"], rep["summary"]["cant_verify"]), (3, 1, 5))

    def test_cli_json_and_all_pass_exit_0(self):
        with tempfile.TemporaryDirectory(prefix="mak-rep-") as tmp:
            checks = {}
            for cid, _ in rep_mod.AUTO_CHECKS["portfolio"]:
                (Path(tmp) / f"{cid}.md").write_text("checked", encoding="utf-8")
                checks[cid] = {"status": "PASS", "evidence": f"{cid}.md"}
            ev = Path(tmp) / "ev.json"
            ev.write_text(json.dumps({"checks": checks}), encoding="utf-8-sig")  # PowerShell writes a BOM
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = rep_mod.main(["--type", "portfolio", "--project", tmp, "--evidence", str(ev), "--json"])
            self.assertEqual(rc, 0)
            data = json.loads(buf.getvalue())
            self.assertEqual(data["overall"], "PASS")
            self.assertEqual(data["summary"]["pass"], len(rep_mod.AUTO_CHECKS["portfolio"]))

    def test_missing_and_invalid_evidence_and_markdown_escape(self):
        with tempfile.TemporaryDirectory(prefix="mak-rep-err-") as tmp:
            t = Path(tmp)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = rep_mod.main(["--type", "saas", "--evidence", str(t / "missing.json"), "--json"])
            self.assertEqual(rc, 2)
            self.assertEqual(json.loads(buf.getvalue())["status"], "ERROR")

            bad = t / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = rep_mod.main(["--type", "saas", "--evidence", str(bad), "--json"])
            self.assertEqual(rc, 2)
            self.assertEqual(json.loads(buf.getvalue())["status"], "ERROR")

        rep = rep_mod.build_report("local", supplied={"checks": [{"id": "local_seo_gbp", "status": "PASS", "evidence": "reports/gbp.md\nline2|x"}]})
        md = rep_mod.render_markdown(rep)
        self.assertIn("reports/gbp.md line2\\|x", md)


if __name__ == "__main__":
    unittest.main()
