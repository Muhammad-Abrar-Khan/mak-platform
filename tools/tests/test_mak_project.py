#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for tools/mak-project.py and the delete rules of tools/storage-audit.py. Works only in temporary folders."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent


class TestMakProject(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="mak-project-")
        self.base = Path(self._tmp.name).resolve()
        self.shop = self.base / "Projects" / "shop"
        (self.shop / "src").mkdir(parents=True)
        profile = self.base / "profile.json"
        profile.write_text(json.dumps({"ask_before_commit": (self.base / "Client Work").as_posix()}), encoding="utf-8")
        self.env = {**os.environ, "MAK_PROFILE": str(profile), "MAK_HISTORY_DIR": str(self.base / "history"), "MAK_SCRATCH_DIR": str(self.base / "scratch")}

    def tearDown(self):
        self._tmp.cleanup()

    def start(self, *args):
        return subprocess.Popen([sys.executable, str(TOOLS / "mak-project.py"), *map(str, args)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=self.env)

    def run_tool(self, *args):
        p = self.start(*args)
        out = p.communicate(timeout=30)[0].decode("utf-8")
        return p.returncode, out

    def test_second_tool_sees_and_extends_what_the_first_one_wrote(self):
        self.assertEqual(self.run_tool("show", self.shop)[0], 1)
        self.assertEqual(self.run_tool("log", self.shop / "src", "--tool", "Antigravity", "--done", "cart built", "--next", "add payment", "--flow", "Visitor --> Cart")[0], 0)
        self.assertEqual(self.run_tool("log", self.shop, "--tool", "Claude", "--done", "payment built", "--closed", "add payment", "--plan", "loyalty points", "--now", "شاپ live")[0], 0)
        out = self.run_tool("show", self.shop)[1]
        for text in ("Antigravity: cart built", "Claude: payment built", "Visitor --> Cart", "loyalty points", "شاپ live"):
            self.assertIn(text, out)
        self.assertNotIn("- add payment", out)
        self.assertEqual(len(list((self.base / "history").glob("*.md"))), 1)

    def test_parallel_writers_lose_nothing(self):
        procs = [self.start("log", self.shop, "--tool", f"t{i}", "--done", f"job {i}", "--next", f"step {i}") for i in range(6)]
        self.assertEqual([(p.communicate(timeout=30), p.returncode)[1] for p in procs], [0] * 6)
        out = self.run_tool("show", self.shop)[1]
        for i in range(6):
            self.assertIn(f"job {i}", out)
            self.assertIn(f"- step {i}", out)

    def test_same_name_elsewhere_gets_its_own_file_and_secrets_are_refused(self):
        other = self.base / "Client Work" / "shop"
        other.mkdir(parents=True)
        self.run_tool("log", self.shop, "--tool", "a", "--done", "first")
        self.run_tool("log", other, "--tool", "a", "--done", "second")
        self.assertNotIn("second", self.run_tool("show", self.shop)[1])
        self.assertIn("second", self.run_tool("show", other)[1])
        code, out = self.run_tool("log", self.shop, "--tool", "a", "--done", "key ghp_" + "aB3dE5fG7h" * 4)
        self.assertEqual((code, "refused" in out), (2, True))
        self.assertEqual(self.run_tool("log", self.base / "typo", "--tool", "a", "--done", "x")[0], 2)

    def test_hand_written_text_survives_and_a_third_same_name_stays_apart(self):
        self.run_tool("log", self.shop, "--tool", "a", "--done", "first", "--next", "add payment", "--next", "fix address form")
        f = self.base / "history" / "shop.md"
        f.write_bytes((f.read_text(encoding="utf-8") + "\n## Decisions\n* keep it simple\n  - indented\nUpdated: the contract\n").encode())
        out = self.run_tool("log", self.shop, "--tool", "b", "--done", "second", "--closed", "add")[1]
        self.assertIn("not closed, 2 lines match", out)
        text = f.read_text(encoding="utf-8")
        for x in ("## Decisions\n* keep it simple\n  - indented\nUpdated: the contract", "- add payment", "- fix address form", "a: first", "b: second"):
            self.assertIn(x, text)
        for i in (1, 2):
            d = self.base / f"client{i}" / "Projects" / "shop"
            d.mkdir(parents=True)
            self.run_tool("log", d, "--tool", "a", "--done", f"client number {i}")
        self.assertNotIn("client number 2", self.run_tool("show", self.base / "client1/Projects/shop")[1])

    def test_unquoted_credentials_are_refused_and_plain_talk_is_not(self):
        for bad in ("password: Winter24x", "OPENAI_API_KEY=abc123def", "DB_PASS=abc123def", "Authorization: Bearer abcdefghij1234567", "token is q1w2e3r4"):
            self.assertEqual(self.run_tool("log", self.shop, "--tool", "a", "--done", bad)[0], 2, bad)
        self.assertEqual(self.run_tool("log", self.shop, "--tool", "a", "--done", "password reset works, token is missing")[0], 0)

    def test_open_or_foreign_encoded_file(self):
        self.run_tool("log", self.shop, "--tool", "a", "--done", "first")
        f = self.base / "history" / "shop.md"
        with open(f, "rb"):
            p = self.start("log", self.shop, "--tool", "a", "--done", "second")
            time.sleep(1)
        self.assertEqual((p.communicate(timeout=30), p.returncode)[1], 0)
        self.assertIn("second", f.read_text(encoding="utf-8"))
        f.write_bytes(b"caf\xe9")
        code, out = self.run_tool("log", self.shop, "--tool", "a", "--done", "x")
        self.assertEqual((code, "UTF-8" in out, f.read_bytes()), (2, True, b"caf\xe9"))

    def test_read_only_files_do_not_block_finish(self):
        path = Path(self.run_tool("scratch", self.shop)[1].strip())
        for f in (path / "a.txt", path / "sub" / "b.txt"):
            f.parent.mkdir(exist_ok=True)
            f.write_text("x")
            f.chmod(0o444)
        self.assertEqual(self.run_tool("finish", path)[0], 0)
        self.assertFalse(path.exists())

    def test_scratch_removes_only_its_own_old_folders(self):
        path = Path(self.run_tool("scratch", self.shop)[1].strip())
        self.assertEqual(path.parent, self.base / "scratch")
        old = Path(self.run_tool("scratch", self.shop)[1].strip())
        foreign = self.base / "scratch" / "owner-files"
        foreign.mkdir()
        past = time.time() - 5 * 86400
        for p in (old / ".mak-scratch", old, foreign):
            os.utime(p, (past, past))
        self.assertEqual(self.run_tool("finish", foreign)[0], 2)
        self.assertEqual(self.run_tool("finish", self.shop)[0], 2)
        self.run_tool("sweep")
        self.assertEqual((path.exists(), old.exists(), foreign.exists(), self.shop.exists()), (True, False, True, True))
        self.assertEqual(self.run_tool("finish", path)[0], 0)
        self.assertFalse(path.exists())


class TestStorageAuditGuards(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("audit", TOOLS / "storage-audit.py")
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)

    def test_claude_memory_is_never_listed(self):
        with tempfile.TemporaryDirectory() as t:
            project = Path(t) / "D--"
            (project / "memory").mkdir(parents=True)
            (project / "a.jsonl").write_text("x")
            self.assertEqual([p.name for p in self.mod.entries("claude-transcripts", Path(t))], ["a.jsonl"])

    @unittest.skipUnless(sys.platform == "win32", "creation time is only reliable on Windows")
    def test_new_file_with_an_old_date_counts_as_new(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "unpacked.txt"
            f.write_text("x")
            os.utime(f, (1, 1))
            self.assertLess(self.mod.age_days(self.mod.entry_info(f)[1]), 1)


    def test_new_empty_folder_counts_as_new(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertLess(self.mod.age_days(self.mod.entry_info(Path(t))[1]), 1)


if __name__ == "__main__":
    unittest.main()
