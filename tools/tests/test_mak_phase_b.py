#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for /mak v2 Phase B extensions (stdlib + unittest, synthetic fixtures)."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS = ROOT / "tools"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mak_reg = _load("mak_reg_b", TOOLS / "mak-registry.py")
skill_lint = _load("skill_lint_b", TOOLS / "skill-lint.py")


class TestPhaseBFingerprinting(unittest.TestCase):
    def test_detects_all_eight_cms_and_framework_fingerprints(self):
        cases = [
            ("Umbraco", {"Web/Site.csproj": '<PackageReference Include="Umbraco.Cms" Version="13.5.0" />'}),
            ("Sitecore", {"src/Feature/Hero/Feature.Hero.csproj": '<PackageReference Include="Sitecore.Mvc" Version="10.3.0" />'}),
            ("Sanity", {"sanity.config.ts": "export default {}"}),
            ("WordPress", {"wp-config.php": "<?php // dummy"}),
            ("Contentful", {"package.json": json.dumps({"dependencies": {"contentful": "^10.0.0"}})}),
            ("Strapi", {"package.json": json.dumps({"dependencies": {"@strapi/strapi": "5.0.0"}}), "src/api/post/content-types/post/schema.json": "{}"}),
            ("AEM", {"ui.apps/pom.xml": "<project/>", "ui.content/pom.xml": "<project/>"}),
            ("Next.js", {"next.config.mjs": "export default {}"}),
        ]
        for expected_stack, files in cases:
            with self.subTest(stack=expected_stack), tempfile.TemporaryDirectory(prefix="fp-") as tmp:
                base = Path(tmp)
                for rel, body in files.items():
                    fp = base / rel
                    fp.parent.mkdir(parents=True, exist_ok=True)
                    fp.write_text(body, encoding="utf-8")
                fps = mak_reg.detect_cms_fingerprints(base)
                stacks = {f["stack"] for f in fps}
                self.assertIn(expected_stack, stacks, f"{expected_stack} missing in {fps}")
                if expected_stack == "Sitecore":
                    self.assertIn("Feature.Hero.csproj", fps[0]["evidence"])
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = mak_reg.cmd_project(str(base))
                self.assertEqual(rc, 0)
                self.assertIn(expected_stack, buf.getvalue())

    def test_negative_clean_empty_and_generic_feature_dir(self):
        with tempfile.TemporaryDirectory(prefix="fp-empty-") as tmp:
            self.assertEqual(mak_reg.detect_cms_fingerprints(tmp), [])
        with tempfile.TemporaryDirectory(prefix="fp-cleanarch-") as tmp:
            (Path(tmp) / "src" / "Feature").mkdir(parents=True)
            self.assertEqual(mak_reg.detect_cms_fingerprints(tmp), [])


class TestPhaseBModuleRouting(unittest.TestCase):
    def test_recommend_modules_does_not_alter_skill_match_or_print_self_marker(self):
        items = mak_reg.load_index(refresh=False)
        res = mak_reg.rank_task("audit and fix security on this Umbraco site", items, n=3)
        mods = mak_reg.recommend_modules("audit and fix security on this Umbraco site", res, limit=3)
        names = [m["name"] for m in mods]
        self.assertIn("security-shield", names)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = mak_reg.cmd_route("check all product images", 3, refresh=False)
        out = buf.getvalue()
        self.assertEqual(rc, 3)  # existing skill ranking stays NO MATCH (untouched)
        self.assertIn("product-image-qa", out)
        self.assertNotIn("CONFIDENT", out)
        self.assertNotIn(" mak ", out)

    def test_negative_terms_and_single_word_non_false_positive(self):
        items = mak_reg.load_index(refresh=False)
        res = mak_reg.rank_task("write a short poem about monsoon rain", items, n=3)
        self.assertEqual(mak_reg.recommend_modules("write a short poem about monsoon rain", res, limit=3), [])
        res2 = mak_reg.rank_task("team leads standup notes", items, n=3)
        self.assertNotIn("outreach-and-lead-gen", [m["name"] for m in mak_reg.recommend_modules("team leads standup notes", res2, limit=3)])

    def test_module_path_traversal_and_missing_active_status(self):
        old_root = mak_reg.ROOT
        try:
            with tempfile.TemporaryDirectory(prefix="mod-sec-") as tmp:
                t = Path(tmp)
                (t / "router").mkdir()
                (t / "router" / "aliases.json").write_text(json.dumps({
                    "term_synonyms": {},
                    "skills": {},
                    "mak_modules": {
                        "demo-escape": {
                            "path": "../../outside.md",
                            "status": "active",
                            "trigger_phrases": ["demo escape"],
                            "keywords": [],
                            "delegated_skills": [],
                            "intent_tags": [],
                            "negative_terms": [],
                        }
                    }
                }), encoding="utf-8")
                mak_reg.ROOT = t
                recs = mak_reg.recommend_modules("demo escape", {"status": "NO_MATCH", "matches": []}, limit=3)
                self.assertEqual(recs[0]["status"], "missing")
        finally:
            mak_reg.ROOT = old_root


class TestSkillLintMakModules(unittest.TestCase):
    def test_mak_module_rules_and_legacy_ref_behavior(self):
        with tempfile.TemporaryDirectory(prefix="sl-mod-") as tmp:
            refs = Path(tmp) / "skills" / "mak" / "references"
            refs.mkdir(parents=True)
            (refs / "good-mod.md").write_text(
                "---\nname: good-mod\ndescription: Use when testing valid module lint rules.\n---\n"
                "Load when: testing.\n\n## Section\nBody.\n\n## Gotchas\n- Watch edge.\n",
                encoding="utf-8",
            )
            (refs / "bad-mod.md").write_text(
                "---\nname: wrong-name\ndescription: Missing trigger phrase.\n---\n"
                + ("line\n" * 260),
                encoding="utf-8",
            )
            (refs / "permissions.md").write_text("# Legacy\nNo frontmatter.\n", encoding="utf-8")
            rep = skill_lint.run_lint(root=tmp, include_mak_modules=True)
            by_name = {r["name"]: r for r in rep["results"]}
            self.assertEqual(by_name["good-mod"]["issues"], [])
            self.assertTrue(by_name["good-mod"]["path"].startswith("mak_module:"))
            bad_codes = {i["code"] for i in by_name["wrong-name"]["issues"]}
            self.assertIn("name_dir_mismatch", bad_codes)
            self.assertIn("lines_near_limit", bad_codes)
            self.assertIn("missing_load_when", bad_codes)
            self.assertIn("missing_gotchas", bad_codes)
            leg_issues = by_name["permissions"]["issues"]
            self.assertTrue(all(i["severity"] == "WARN" for i in leg_issues))

    def test_real_phase_b_mak_and_batch1_files_have_zero_issues(self):
        rep = skill_lint.run_lint(root=ROOT, include_mak_modules=True)
        checked = {
            r["path"]: r
            for r in rep["results"]
            if r["path"] == "skills/mak/SKILL.md" or r["provenance"] == "mak_module"
        }
        expected_paths = {
            "skills/mak/SKILL.md",
            "skills/mak/references/lessons.md",
            "skills/mak/references/security-shield.md",
            "skills/mak/references/seo-geo-aeo-playbook.md",
            "skills/mak/references/design-motion-visual-qa.md",
            "skills/mak/references/product-image-qa.md",
            "skills/mak/references/performance-playbook.md",
            "skills/mak/references/motion-recipes/scroll-zipper-progress.md",
            "skills/mak/references/motion-recipes/gift-box-assembly.md",
            "skills/mak/references/motion-recipes/product-tilt-zoom.md",
            "skills/mak/references/free-first-advisor.md",
            "skills/mak/references/cms-playbooks.md",
            "skills/mak/references/marketing-social-automation.md",
            "skills/mak/references/outreach-and-lead-gen.md",
            "skills/mak/references/multi-agent-designer.md",
            "skills/mak/references/video-and-media-production.md",
            "skills/mak/references/system-and-workspace-cleanup.md",
            "skills/mak/references/audit-sheet-ledger.md",
            "skills/mak/references/seerah-research-and-dawah.md",
            "skills/mak/references/website-workflow.md",
        }
        self.assertEqual(set(checked.keys()), expected_paths)
        for path, item in checked.items():
            self.assertEqual(item["issues"], [], f"Issues in {path}: {item['issues']}")


if __name__ == "__main__":
    unittest.main()
