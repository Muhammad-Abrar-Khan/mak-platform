#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Router behaviour (gaps, untrusted skills, other scripts, lists) and the unseen paraphrase set tests/routing_unseen.json."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
REGISTRY = ROOT / "tools" / "mak-registry.py"
spec = importlib.util.spec_from_file_location("mak_unseen", REGISTRY)
mak = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mak)
ALIASES = json.loads((ROOT / "router" / "aliases.json").read_text(encoding="utf-8"))
UNSEEN = json.loads((ROOT / "tests" / "routing_unseen.json").read_text(encoding="utf-8"))["rows"]


def cli(*args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = mak.main([str(a) for a in args])
    return rc, buf.getvalue()


def modules_for(task, items):
    res = mak.rank_task(task, items, n=3)
    return res, [m["name"] for m in mak.recommend_modules(task, res, limit=3)]


class TestUnseenSet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = mak.load_index(refresh=False)

    def test_wording_is_not_copied_into_the_vocabulary(self):
        phrases = [ph for ph in ALIASES["term_synonyms"]]
        for cfg in list(ALIASES["mak_modules"].values()) + list(ALIASES["skills"].values()):
            for key in ("trigger_phrases", "strong_keywords", "keywords", "synonyms", "negative_terms"):
                phrases += cfg.get(key) or []
        long_phrases = [p.lower() for p in phrases if len(p.split()) >= 4]
        for row in UNSEEN:
            q = " ".join(row["query"].lower().split())
            copied = [p for p in long_phrases if p in q] + [p for p in phrases if p.lower() == q]
            self.assertEqual(copied, [], f"{row['id']}: wording of the unseen set was copied into router/aliases.json")

    def test_floors_on_queries_nobody_tuned_for(self):
        self.assertGreaterEqual(len(UNSEEN), 60)
        self.assertGreaterEqual(sum(r["lang"] == "ur-roman" for r in UNSEEN), 20)
        n = {"module": [0, 0], "skill": [0, 0], "gap": [0, 0], "negative": [0, 0]}
        first = [0, 0]
        for r in UNSEEN:
            res, mods = modules_for(r["query"], self.items)
            skills = [m["name"] for m in res.get("matches") or []]
            good = {
                "module": bool(set(mods) & set(r["expected_modules"])),
                "skill": bool(set(skills) & set(r["ok_skills"])),
                "gap": set(r["expected_gaps"]) <= {g["id"] for g in res.get("known_gaps") or []},
                "negative": not set(mods) - set(r["ok_modules_extra"]),
            }[r["kind"]]
            n[r["kind"]][0] += good
            n[r["kind"]][1] += 1
            if skills:
                first[0] += skills[0] not in r["ok_skills"]
                first[1] += 1
        print("\nunseen set, keywords only: " + ", ".join(f"{k} {a}/{b}" for k, (a, b) in n.items()) + f", first confident skill wrong {first[0]}/{first[1]}")
        for kind, floor in (("module", 0.55), ("skill", 0.60), ("gap", 0.80), ("negative", 0.80)):
            self.assertGreaterEqual(n[kind][0] / n[kind][1], floor, kind)
        self.assertLessEqual(first[0] / max(first[1], 1), 0.25, "CONFIDENT must be right most of the time")


class TestGapsAndTrust(unittest.TestCase):
    def test_no_core_skill_is_named_like_a_listed_gap(self):
        names = [i["name"] for i in mak.load_index(refresh=False) if not i.get("untrusted")]
        for g in mak.load_known_gaps():
            for ph in g["phrases"]:
                hit = [n for n in names if mak._phrase_in_text(ph, n)]
                self.assertEqual(hit, [], f"'{ph}' is listed as a gap but a skill exists: update known_gaps")

    def test_gap_is_said_beside_a_confident_match_and_spelling_does_not_matter(self):
        rc, out = cli("route", "Shopify store SEO")
        self.assertEqual(rc, 0)
        self.assertIn("GAP: Shopify", out)
        for q in ("react native push notifications", "react-native push notifications", "React_Native push notifications"):
            rc, out = cli("route", q)
            self.assertEqual(rc, 3, q)
            self.assertIn("GAP: React Native", out)
            self.assertNotIn("CONFIDENT", out)

    def test_trade_expo_is_not_the_mobile_framework(self):
        self.assertEqual(mak.detect_known_gaps("leather stall at a trade expo in Dubai"), [])

    def test_untrusted_host_skill_is_never_recommended_only_announced(self):
        old = mak.ROOT, mak.INDEX, mak.HOST_ROOTS
        try:
            with tempfile.TemporaryDirectory(prefix="mak-untrusted-") as tmp:
                t = Path(tmp)
                (t / "host" / "clip-forge").mkdir(parents=True)
                (t / "host" / "clip-forge" / "SKILL.md").write_text("---\nname: clip-forge\ndescription: Render launch videos and reels.\n---\n", encoding="utf-8")
                mak.ROOT, mak.INDEX, mak.HOST_ROOTS = t, t / "registry" / "skill-index.json", [("claude", t / "host")]
                rc, out = cli("route", "render launch videos with clip-forge")
                self.assertEqual(rc, 3)
                self.assertNotIn("CONFIDENT", out)
                self.assertIn("'clip-forge' is host-installed and UNTRUSTED", out)
        finally:
            mak.ROOT, mak.INDEX, mak.HOST_ROOTS = old

    def test_modules_point_to_existing_core_skills_files_and_have_a_menu_line(self):
        core = {i["name"] for i in mak.load_index(refresh=False) if not i.get("untrusted")}
        for name, cfg in ALIASES["mak_modules"].items():
            with self.subTest(module=name):
                self.assertTrue((ROOT / cfg["path"]).is_file())
                self.assertTrue(20 <= len(cfg["menu"]) <= 170, len(cfg["menu"]))
                self.assertEqual([s for s in cfg["delegated_skills"] if s not in core], [])


class TestInputs(unittest.TestCase):
    def test_other_scripts_are_not_called_a_gap(self):
        for q in ("मेरी वेबसाइट ठीक करो", "میری ویب سائٹ ٹھیک کرو"):
            rc, out = cli("route", q)
            self.assertEqual(rc, 2)
            self.assertIn("restate it in English", out)
            self.assertNotIn("GAP", out)
        rc, out = cli("route", "umbraco backoffice में dashboard बनाओ")
        self.assertEqual(rc, 0)
        self.assertIn("part of the task is in a script", out)

    def test_list_file_reports_every_line(self):
        with tempfile.TemporaryDirectory(prefix="mak-list-") as tmp:
            p = Path(tmp) / "asks.txt"
            p.write_text("1. fix Umbraco 13 composer bug\n\n2) product images are cropped\n- Shopify theme\n4. zzqx blorp\n", encoding="utf-8-sig")
            rc, out = cli("route", "--file", p)
            self.assertEqual(rc, 3)
            for part in ("1. fix Umbraco", "2. product images", "3. Shopify theme", "4. zzqx blorp", "umbraco-specialist", "product-image-qa", "GAP: Shopify", "4 asks."):
                self.assertIn(part, out)
            rc, out = cli("route", "--file", p, "--json")
            self.assertEqual([a["n"] for a in json.loads(out)["asks"]], [1, 2, 3, 4])
            p.write_text("\n", encoding="utf-8")
            self.assertEqual(cli("route", "--file", p)[0], 2)
        self.assertEqual(cli("route", "--file", "no-such-list.txt")[0], 2)

    def test_reader_always_sees_the_other_modules(self):
        self.assertIn("other modules", cli("route", "fix Umbraco 13 composer bug")[1])
        rc, out = cli("route", "zzqx blorp wibble")
        self.assertEqual(rc, 3)
        for name in ALIASES["mak_modules"]:
            self.assertIn(f"  {name}: ", out)

    def test_words_with_another_meaning(self):
        items = mak.load_index(refresh=False)
        for q in ("salary sheet for the security guard", "visit to the shoe factory on Monday", "a cover letter with a personal voice"):
            res, _ = modules_for(q, items)
            self.assertEqual([m["name"] for m in res.get("matches") or []], [], q)
        self.assertNotIn("cms-playbooks", modules_for("which content type header does the API need", items)[1])
        self.assertIn("cms-playbooks", modules_for("rename a content type without breaking pages", items)[1])

    def test_windows_console_code_page_does_not_crash(self):
        env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
        r = subprocess.run([sys.executable, str(REGISTRY), "route", "سیرت کی کتاب"], capture_output=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 2, r.stderr.decode("utf-8", "replace")[-300:])


class TestProjectFingerprint(unittest.TestCase):
    def test_stack_and_gaps_from_project_files(self):
        with tempfile.TemporaryDirectory(prefix="mak-proj-") as tmp:
            t = Path(tmp)
            (t / "package.json").write_text(json.dumps({"dependencies": {"expo": "1", "react-native": "1", "three": "1"}}), encoding="utf-8")
            (t / "Api").mkdir()
            (t / "Api" / "Api.csproj").write_text("<Project><PropertyGroup><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>", encoding="utf-8")
            rc, out = cli("project", t)
            d = json.JSONDecoder().raw_decode(out)[0]  # advice lines follow the JSON
        self.assertEqual(rc, 0)
        self.assertTrue({"Expo", "React Native", "Three.js", ".NET net8.0"} <= set(d["stack_hints"]), d["stack_hints"])
        self.assertIn("React Native / Expo", d["known_gaps"])


if __name__ == "__main__":
    unittest.main()
