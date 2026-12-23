#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for tools/mak_local.py, tools/mak-setup.py and tools/mak-share.py. Uses temporary folders only."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import mak_local  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="mak-setup-")
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name).resolve()
        self.profile = self.base / "local" / "profile.json"
        self.repo = self.base / "repo"
        self.env = {**os.environ, "MAK_PROFILE": str(self.profile), "MAK_SHARE_REPO": str(self.repo), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        self.folders = [f"{k}={(self.base / k).as_posix()}" for k in sorted(mak_local.PATH_KEYS)]

    def tool(self, name, *args, stdin=""):
        p = subprocess.run([sys.executable, str(TOOLS / name), *args], input=stdin.encode(), capture_output=True, env=self.env, timeout=60)
        return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")


class TestSetup(Base):
    def test_interview_saves_the_answers_and_repeats_a_bad_one(self):
        answers = {"owner": "Zoë", "ask_before_commit": "not a full path\n" + (self.base / "Client Work").as_posix(),
                   **{k: (self.base / k).as_posix() for k in mak_local.PATH_KEYS}}
        rc, out = self.tool("mak-setup.py", stdin="".join(answers.get(k, "") + "\n" for k in mak_local.KEYS))
        self.assertEqual((rc, "give a full path" in out), (0, True), out)
        saved = json.loads(self.profile.read_text(encoding="utf-8"))
        self.assertEqual((saved["owner"], saved["ask_before_commit"]), ("Zoë", (self.base / "Client Work").as_posix()))
        self.assertTrue((self.base / "notes_dir").is_dir())

    def test_stopped_interview_and_bad_answers_save_nothing(self):
        for args, stdin in (((), "me\n"), (("--set", "colour=red"), ""), (("--set", "ask_before_commit=Client Work"), ""), (("--set", "notes_dir=notes"), ""), (("--set", "owner={{MAK_ROOT}}"), "")):
            with self.subTest(args=args):
                self.assertEqual(self.tool("mak-setup.py", *args, stdin=stdin)[0], 2)
                self.assertFalse(self.profile.exists())

    def test_set_keeps_earlier_answers_and_questions_are_json(self):
        self.assertEqual(self.tool("mak-setup.py", "--set", "owner=A", *self.folders)[0], 0)
        self.assertEqual(self.tool("mak-setup.py", "--set", "ask_before_commit=Nowhere")[0], 0)
        shown = json.loads(self.tool("mak-setup.py", "--show")[1])
        self.assertEqual((shown["configured"], shown["owner"], shown["ask_before_commit"]), (True, "A", "nowhere"))
        self.assertEqual([q["key"] for q in json.loads(self.tool("mak-setup.py", "--questions")[1])], mak_local.KEYS)

    def test_without_a_profile_every_entry_point_asks_for_the_setup(self):
        self.assertIn("SETUP NEEDED", self.tool("mak-registry.py", "project", str(self.base))[1])
        prompt = json.dumps({"prompt": "please fix the login page of my shop"})
        self.assertIn("SETUP NEEDED", self.tool("mak-prompt-hook.py", stdin=prompt)[1])
        self.assertEqual(self.tool("mak-everywhere.py", "--apply")[0], 2)
        self.tool("mak-setup.py", "--set", "owner=A", *self.folders)
        rc, out = self.tool("mak-prompt-hook.py", stdin=prompt)
        self.assertEqual((rc, "SETUP NEEDED" in out, "{{" in out, "notes_dir/tasks" in out), (0, False, False, True))
        self.profile.write_text("{broken", encoding="utf-8")
        rc, out = self.tool("mak-prompt-hook.py", stdin=prompt)
        self.assertEqual((rc, "cannot read" in out), (0, True))
        self.assertEqual(self.tool("mak-project.py", "show", str(self.base))[0], 2)

    def test_every_placeholder_in_the_repository_is_known(self):
        files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True).stdout.decode().split("\0")
        known = set(mak_local.placeholders())
        for f in files:
            if f.endswith((".md", ".block", ".json")) and (ROOT / f).is_file():
                self.assertLessEqual(set(re.findall(r"\{\{(MAK_\w+)\}\}", (ROOT / f).read_text(encoding="utf-8", errors="replace"))), known, f)


class TestShare(Base):
    def setUp(self):
        super().setUp()
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "A")
        self.git("config", "user.email", "a@example.com")
        self.tool("mak-setup.py", "--set", "private_words=Acme Bank, zq-portal", f"ask_before_commit={(self.base / 'Client Work').as_posix()}", *self.folders)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True, text=True, env=self.env, check=True).stdout.strip()

    def commit(self, name, text, message="change"):
        (self.repo / name).write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def test_finds_words_folders_and_secrets_without_printing_them(self):
        for text in ("built for ACME BANK", "see ZQ-Portal.Web", "in " + str(self.base / "Client Work" / "x"), "C:" + "\\\\Users\\\\Kim\\\\x", "key ghp_" + "aB3dE5fG7h" * 4, "/Users" + "/kim/x", "/mnt/c/Users" + "/kim/x", "class ZQ-PortalService"):
            with self.subTest(text=text):
                self.commit("a.md", text)
                rc, out = self.tool("mak-share.py", "check")
                self.assertEqual((rc, "a.md:1" in out), (1, True), out)
                self.assertNotIn(text, out)
        self.commit("a.md", "bank and portal, C:\\Users\\<name>\\x, ~/work")
        self.assertEqual(self.tool("mak-share.py", "check")[0], 0)
        self.commit("zq-portal.md", "x")
        self.assertEqual(self.tool("mak-share.py", "check")[0], 1)

    def test_snapshot_leaves_the_private_history_behind_and_can_be_updated(self):
        self.commit("a.md", "built for Acme Bank")
        self.assertEqual(self.tool("mak-share.py", "snapshot", "public")[0], 2)
        self.commit("a.md", "clean")
        self.assertEqual(self.tool("mak-share.py", "check")[0], 0)
        self.assertEqual(self.tool("mak-share.py", "check", "--history", "HEAD")[0], 1)
        rc, out = self.tool("mak-share.py", "snapshot", "public")
        self.assertEqual((rc, "a@example.com" in out), (0, True), out)
        self.commit("b.md", "more")
        self.assertEqual(self.tool("mak-share.py", "snapshot", "public", "--message", "for Acme Bank")[0], 2)
        self.assertEqual(self.tool("mak-share.py", "snapshot", "public", "--message", "second")[0], 0)
        self.assertEqual((self.git("rev-list", "--count", "public"), self.git("rev-parse", "public^{tree}")), ("2", self.git("rev-parse", "HEAD^{tree}")))
        self.assertEqual(self.tool("mak-share.py", "check", "--history", "public")[0], 0)
        self.assertEqual(self.tool("mak-share.py", "snapshot", "main")[0], 2)
        (self.repo / "b.md").write_text("open change", encoding="utf-8")
        self.assertEqual(self.tool("mak-share.py", "snapshot", "public")[0], 2)

    def test_utf16_files_authors_and_tags_are_read_and_no_words_means_no_snapshot(self):
        (self.repo / "u.txt").write_bytes("for Acme Bank".encode("utf-16"))
        self.commit("a.md", "x")
        self.assertIn("u.txt:1", self.tool("mak-share.py", "check")[1])
        self.git("rm", "-qf", "u.txt")
        self.git("config", "user.email", "me@zq-portal.example")
        self.commit("a.md", "y")
        self.assertEqual(self.tool("mak-share.py", "snapshot", "public")[0], 2)
        self.assertEqual(self.tool("mak-share.py", "snapshot", "public", "--email", "me@users.noreply.example")[0], 0)
        self.assertEqual(self.tool("mak-share.py", "check", "--history", "public")[0], 0)
        self.git("tag", "-a", "v1", "public", "-m", "for acme bank")
        self.assertIn("tag v1", self.tool("mak-share.py", "check", "--history", "public")[1])
        self.assertRegex(self.tool("mak-share.py", "check", "--history", "main")[1], "commit [0-9a-f]{9}:1 ")
        self.profile.write_text("{}", encoding="utf-8")
        self.assertEqual(self.tool("mak-share.py", "snapshot", "other")[0], 2)

    def test_private_word_in_an_old_message_is_found(self):
        self.commit("a.md", "x", "fix for acme bank")
        self.assertEqual((self.tool("mak-share.py", "check")[0], self.tool("mak-share.py", "check", "--history", "HEAD")[0]), (0, 1))


if __name__ == "__main__":
    unittest.main()
