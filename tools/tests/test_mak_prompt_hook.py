#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for tools/mak-prompt-hook.py and its place in the settings merge."""
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent


def run(raw):
    r = subprocess.run([sys.executable, str(TOOLS / "mak-prompt-hook.py")], input=raw, capture_output=True, timeout=20)
    return r.returncode, r.stdout.decode("utf-8")


class TestPromptHook(unittest.TestCase):
    def test_speaks_only_for_real_requests_and_never_fails(self):
        for prompt, speaks in (("site ke product pictures kati hui lagti hain, check karo", True), ("ok", False), ("/mak fix the site and everything else", False),
                               ("no-mak: just explain this regular expression to me", False), ("<task-notification> something long enough here", False), ("", False)):
            with self.subTest(prompt=prompt):
                rc, out = run(json.dumps({"prompt": prompt}).encode())
                self.assertEqual((rc, "/mak is on" in out), (0, speaks))
        for raw in (b"", b"{bad", b"[]", b"\xff"):
            self.assertEqual(run(raw), (0, ""))

    def test_merge_adds_the_hook_once_and_keeps_the_owners_settings(self):
        spec = importlib.util.spec_from_file_location("sync", TOOLS / "sync.py")
        sync = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sync)
        own = {"permissions": {"ask": ["Bash(my-tool*)", "Bash(git push*)"]}, "hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": "echo hi"}]}]}}
        one = sync.merge_claude_settings(own)
        self.assertEqual(sync.merge_claude_settings(one), one)
        cmds = [h["command"] for e in one["hooks"]["UserPromptSubmit"] for h in e["hooks"]]
        self.assertEqual((cmds[0], len(cmds), "mak-prompt-hook" in cmds[1]), ("echo hi", 2, True))
        self.assertEqual(one["permissions"]["ask"], ["Bash(my-tool*)"])


if __name__ == "__main__":
    unittest.main()
