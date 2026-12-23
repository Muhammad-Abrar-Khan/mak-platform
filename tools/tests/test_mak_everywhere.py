#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for tools/mak-everywhere.py. Works only in a temporary home folder."""
import contextlib
import importlib.util
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

spec = importlib.util.spec_from_file_location("everywhere", Path(__file__).resolve().parent.parent / "mak-everywhere.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class TestMakEverywhere(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="mak-home-")
        self.home = Path(self._tmp.name) / "home"
        self.home.mkdir()
        profile = Path(self._tmp.name) / "profile.json"
        profile.write_text("{}")
        patch = mock.patch.dict(os.environ, {"MAK_PROFILE": str(profile)})
        patch.start()
        self.addCleanup(patch.stop)

    def tearDown(self):
        self._tmp.cleanup()

    def run_tool(self, mode):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = mod.main([mode], home=self.home)
        return code, buf.getvalue()

    def files(self):
        return sorted(p.relative_to(self.home).as_posix() for p in self.home.rglob("*") if p.is_file())

    def make_all(self):
        for folder in {t[1] for t in mod.TARGETS}:
            (self.home / folder).mkdir(parents=True)

    def test_only_tools_that_are_present_get_a_file(self):
        (self.home / ".codex").mkdir()
        self.assertEqual(self.run_tool("--status")[0], 1)
        self.assertEqual(self.files(), [])  # status writes nothing
        self.assertEqual(self.run_tool("--apply")[0], 0)
        self.assertEqual(self.files(), [".codex/AGENTS.md"])

    def test_apply_twice_changes_nothing_and_remove_restores(self):
        self.make_all()
        own = self.home / ".codex" / "AGENTS.md"
        original = "# My own rules\r\n\r\nUse tabs.\r\n".encode()
        own.write_bytes(original)
        self.assertEqual(self.run_tool("--apply")[0], 0)
        first = {f: (self.home / f).read_bytes() for f in self.files()}
        self.assertEqual(len(first), len(mod.TARGETS))
        self.assertTrue(first[".codex/AGENTS.md"].startswith(original.rstrip()))
        self.assertNotIn(b"\n", first[".codex/AGENTS.md"].replace(b"\r\n", b""))  # line endings of the owner's file are kept
        code, out = self.run_tool("--apply")
        self.assertEqual((code, out.count("IN SYNC")), (0, len(mod.TARGETS)))
        self.assertEqual({f: (self.home / f).read_bytes() for f in self.files()}, first)
        self.assertEqual(self.run_tool("--remove")[0], 0)
        self.assertEqual(own.read_bytes(), original)
        self.assertNotIn(".continue/rules/mak.md", self.files())
        self.assertFalse([f for f in self.files() if mod.BEGIN.encode() in (self.home / f).read_bytes()])

    def test_text_before_and_after_the_block_survives_an_update(self):
        (self.home / ".codex").mkdir()
        p = self.home / ".codex" / "AGENTS.md"
        p.write_text(f"before\n\n{mod.BEGIN}\nold text\n{mod.END}\nafter\n", encoding="utf-8", newline="\n")
        self.assertEqual(self.run_tool("--status")[0], 1)
        self.assertEqual(self.run_tool("--apply")[0], 0)
        s = p.read_text(encoding="utf-8")
        self.assertTrue(s.startswith("before\n\n" + mod.BEGIN) and s.endswith(mod.END + "\nafter\n"))
        self.assertNotIn("old text", s)

    def test_owner_text_around_our_own_files_survives(self):
        self.make_all()
        self.run_tool("--apply")
        p = self.home / ".continue/rules/mak.md"
        s = p.read_text(encoding="utf-8").replace("alwaysApply: true", "alwaysApply: false").replace(mod.BEGIN, "my line\n" + mod.BEGIN) + "my end\n"
        p.write_text(s, encoding="utf-8", newline="\n")
        self.assertEqual(self.run_tool("--apply")[0], 0)
        self.assertEqual(p.read_text(encoding="utf-8"), s)
        self.run_tool("--remove")
        left = p.read_text(encoding="utf-8")
        self.assertTrue("my line" in left and "my end" in left and "alwaysApply: false" in left and mod.BEGIN not in left)

    def test_mixed_line_endings_and_bom_are_kept(self):
        (self.home / ".codex").mkdir()
        p = self.home / ".codex/AGENTS.md"
        own = b"\xef\xbb\xbfone\r\ntwo\nthree\r\n"
        p.write_bytes(own)
        self.run_tool("--apply")
        self.assertTrue(p.read_bytes().startswith(own))
        self.run_tool("--remove")
        self.assertEqual(p.read_bytes(), own)

    def test_foreign_or_broken_files_are_left_alone(self):
        self.make_all()
        cases = {".cline/rules/mak.md": b"someone else's rule\n", ".rovodev/AGENTS.md": mod.BEGIN.encode() + b"\nno end marker\n", ".codex/AGENTS.md": b"\xff\xfe\x00bad"}
        for rel, data in cases.items():
            (self.home / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.home / rel).write_bytes(data)
        for mode in ("--apply", "--remove"):
            code, out = self.run_tool(mode)
            self.assertEqual((code, out.count("CONFLICT")), (2, len(cases)))
            for rel, data in cases.items():
                self.assertEqual((self.home / rel).read_bytes(), data, rel)

    def test_block_is_short_names_real_files_and_front_matter_comes_first(self):
        self.assertLess(len(mod.block()), 4000)
        for rel in ("skills/mak/SKILL.md", "tools/mak-registry.py"):
            self.assertIn(f"{mod.mak_local.ROOT.as_posix()}/{rel}", mod.block())
            self.assertTrue((mod.mak_local.ROOT / rel).is_file())
        self.make_all()
        self.run_tool("--apply")
        self.assertTrue((self.home / ".copilot/instructions/mak.instructions.md").read_text(encoding="utf-8").startswith("---\napplyTo: '**'\n---\n"))
        self.assertTrue((self.home / ".continue/rules/mak.md").read_text(encoding="utf-8").startswith("---\nname: mak\nalwaysApply: true\n---\n"))

    def test_codex_override_file_is_pointed_out(self):
        (self.home / ".codex").mkdir()
        (self.home / ".codex" / "AGENTS.override.md").write_text("x", encoding="utf-8")
        self.assertIn("reads it instead of AGENTS.md", self.run_tool("--status")[1])


if __name__ == "__main__":
    unittest.main()
