# -*- coding: utf-8 -*-
"""Unit tests for Phase 1 /mak v2 tools/sync.py requirements (unittest, stdlib only).

Runs in isolated temp directories with fake USERPROFILE, manifest, and backup roots.
Never touches real host configs.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SYNC = Path(__file__).resolve().parent.parent / "sync.py"


def load_sync():
    spec = importlib.util.spec_from_file_location("sync_v2", SYNC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.real_exe_exists, mod._exe_exists = mod._exe_exists, lambda exe: True  # the paths in these tests are invented
    return mod


class TestSyncV2(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="sync-v2-test-")
        self.root = Path(self.tmp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        (self.root / "profile.json").write_text("{}")
        self.backups = self.root / "backups"
        self.manifest = self.root / "manifest.json"
        self.env = dict(
            os.environ,
            USERPROFILE=str(self.home),
            MAK_PROFILE=str(self.root / "profile.json"),
            AI_PLATFORM_MANIFEST=str(self.manifest),
            AI_PLATFORM_BACKUPS=str(self.backups),
        )

    def tearDown(self):
        self.tmp.cleanup()

    def run_sync(self, *args):
        p = subprocess.run([sys.executable, str(SYNC), *args], capture_output=True, text=True, env=self.env)
        return p.returncode, p.stdout + p.stderr

    def test_merge_agy_hooks_preserves_python_path_and_user_hooks(self):
        sync = load_sync()
        existing = {
            "user-protected": {
                "enabled": True,
                "PreToolUse": [{"matcher": ".*", "hooks": [{"type": "command", "command": "echo keep"}]}],
            },
            "ai-platform-git-safety": {
                "PreToolUse": [
                    {
                        "matcher": "run_command",
                        "hooks": [
                            {
                                "type": "command",
                                "command": '"C:\\Python314\\python.exe" "D:/mak/tools/git-safety-gate.py" --host antigravity',
                                "timeout": 10,
                            }
                        ],
                    }
                ]
            },
        }
        merged = sync.merge_agy_hooks(existing)
        self.assertIn("user-protected", merged)
        self.assertEqual(merged["user-protected"], existing["user-protected"])
        cmds = [
            h["command"]
            for grp in merged["ai-platform-git-safety"]["PreToolUse"]
            for h in grp["hooks"]
        ]
        self.assertTrue(cmds)
        for c in cmds:
            self.assertIn(r"C:\Python314\python.exe", c)
            self.assertNotIn("API_KEY", c)
            self.assertNotIn("TOKEN", c)
        # Idempotent
        self.assertEqual(sync.merge_agy_hooks(merged), merged)

    def test_merge_claude_settings_preserves_python_path_and_user_hooks(self):
        sync = load_sync()
        existing = {
            "hooks": {
                "PreToolUse": [
                    {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo custom"}]},
                    {
                        "matcher": "Bash",
                        "hooks": [
                            {
                                "type": "command",
                                "command": 'C:/Python314/python.exe "D:/mak/tools/git-safety-gate.py" --host claude',
                                "timeout": 10,
                            }
                        ],
                    },
                ]
            }
        }
        merged = sync.merge_claude_settings(existing)
        pre = merged["hooks"]["PreToolUse"]
        self.assertTrue(any("echo custom" in h["command"] for e in pre for h in e["hooks"]))
        gate_cmds = [h["command"] for e in pre for h in e["hooks"] if "git-safety-gate.py" in h["command"]]
        self.assertEqual(len(gate_cmds), 1)
        self.assertIn("C:/Python314/python.exe", gate_cmds[0])
        self.assertEqual(sync.merge_claude_settings(merged), merged)

    def test_a_python_that_is_gone_is_replaced_in_both_hooks_and_reported(self):
        sync = load_sync()
        sync._exe_exists = sync.real_exe_exists
        gone = (self.root / "gone" / "python.exe").as_posix()
        hook = lambda tool: [{"matcher": "Bash", "hooks": [{"type": "command", "command": f'{gone} "D:/mak/tools/{tool}"'}]}]
        old = {"hooks": {"PreToolUse": hook("git-safety-gate.py"), "UserPromptSubmit": hook("mak-prompt-hook.py")}}
        self.assertEqual(sync.missing_hook_python(old), [gone, gone])
        new = sync.merge_claude_settings(old)
        self.assertEqual((sync.missing_hook_python(new), gone in json.dumps(new)), ([], False))
        self.assertEqual(sync.merge_claude_settings(new), new)

    def test_merge_agy_hooks_does_not_overwrite_protected_flag(self):
        sync = load_sync()
        existing = {
            "ai-platform-git-safety": {
                "protected": True,
                "PreToolUse": [{"matcher": "run_command", "hooks": [{"type": "command", "command": "echo owner-locked"}]}],
            }
        }
        merged = sync.merge_agy_hooks(existing)
        self.assertEqual(merged["ai-platform-git-safety"], existing["ai-platform-git-safety"])

    def test_diff_shown_and_backup_created_and_remove_restores(self):
        (self.home / ".claude").mkdir(parents=True)
        (self.home / ".gemini" / "config").mkdir(parents=True)
        c_settings = self.home / ".claude" / "settings.json"
        a_hooks = self.home / ".gemini" / "config" / "hooks.json"
        c_settings.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo user-c"}]}]}}), encoding="utf-8")
        a_hooks.write_text(json.dumps({"user-a": {"PreToolUse": [{"matcher": "run_command", "hooks": [{"type": "command", "command": "echo user-a"}]}]}}), encoding="utf-8")

        rc, out = self.run_sync("--dry-run", "--only", "safety")
        self.assertEqual(rc, 0, out)
        self.assertIn("---", out)
        self.assertIn("+++", out)

        rc, out = self.run_sync("--apply", "--only", "safety")
        self.assertEqual(rc, 0, out)
        self.assertIn("---", out)
        self.assertTrue(self.backups.exists())
        self.assertTrue(list(self.backups.rglob("hooks.json")))
        self.assertIn("ai-platform-git-safety", json.loads(a_hooks.read_text(encoding="utf-8")))

        # Remove restores only platform entries, preserving user hooks, with backup
        rc, out = self.run_sync("--remove", "--only", "safety")
        self.assertEqual(rc, 0, out)
        after_a = json.loads(a_hooks.read_text(encoding="utf-8"))
        after_c = json.loads(c_settings.read_text(encoding="utf-8"))
        self.assertIn("user-a", after_a)
        self.assertNotIn("ai-platform-git-safety", after_a)
        self.assertTrue(any("user-c" in h["command"] for e in after_c["hooks"]["PreToolUse"] for h in e["hooks"]))
        self.assertFalse(any("git-safety-gate.py" in h["command"] for e in after_c["hooks"]["PreToolUse"] for h in e["hooks"]))

        # Second remove is idempotent
        rc, out = self.run_sync("--remove", "--only", "safety")
        self.assertEqual(rc, 0, out)
        self.assertIn("nothing to remove", out.lower())

    def test_remove_from_backup_rejects_outside_backup_root(self):
        outside = self.root / "outside-bak"
        outside.mkdir()
        rc, out = self.run_sync("--remove", "--from-backup", str(outside))
        self.assertNotEqual(rc, 0)
        self.assertIn("backup root", out.lower())

    def test_security_review_regressions(self):
        sync = load_sync()
        # Reject shell-injection python tokens; allow safe py.exe
        self.assertIsNone(sync._extract_python_exe("python;evil.exe script.py"))
        self.assertIsNone(sync._extract_python_exe(r'"C:\x"$(calc)"\python.exe" script.py'))
        self.assertEqual(sync._extract_python_exe(r'"C:\Windows\py.exe" script.py'), r"C:\Windows\py.exe")

        # Preserve sibling user hooks inside same Claude PreToolUse entry
        claude_ex = {
            "hooks": {
                "PreToolUse": [
                    {
                        "matcher": "Bash",
                        "hooks": [
                            {"type": "command", "command": "echo sibling-keep"},
                            {"type": "command", "command": r'"C:\Python314\python.exe" "D:/mak/tools/git-safety-gate.py" --host claude'},
                        ],
                    }
                ]
            }
        }
        merged_c = sync.merge_claude_settings(claude_ex)
        cmds_c = [h["command"] for e in merged_c["hooks"]["PreToolUse"] for h in e["hooks"]]
        self.assertTrue(any("sibling-keep" in c for c in cmds_c))
        self.assertTrue(any(r"C:\Python314\python.exe" in c for c in cmds_c))
        gate_entries = [e for e in merged_c["hooks"]["PreToolUse"] if any("git-safety-gate.py" in h["command"] for h in e["hooks"])]
        self.assertEqual(len(gate_entries), 1)
        self.assertIn("Edit", gate_entries[0]["matcher"])
        self.assertEqual(sync.merge_claude_settings(merged_c), merged_c)

        # Preserve inner protected: true hook in Antigravity & ignore non-gate entry under HOOK_NAME in remove
        agy_prot = {
            "ai-platform-git-safety": {
                "PreToolUse": [{"matcher": "run_command", "hooks": [{"type": "command", "command": "echo locked", "protected": True}]}]
            }
        }
        self.assertEqual(sync.merge_agy_hooks(agy_prot), agy_prot)
        agy_foreign = {"ai-platform-git-safety": {"PreToolUse": [{"matcher": "run_command", "hooks": [{"type": "command", "command": "echo unrelated"}]}]}}
        self.assertEqual(sync.remove_agy_hook(agy_foreign), agy_foreign)

        # Diff redacts sensitive keys (env, apiKey, token, secret, password)
        fake_tok = "sk-" + "DIFFSECRET" + "9999999"
        d = sync.json_diff({"env": {"API_KEY": fake_tok}}, {"env": {"API_KEY": fake_tok}, "ok": True}, "settings.json")
        self.assertNotIn(fake_tok, d)
        self.assertIn("<REDACTED>", d)

        # --from-backup rejects non-object backup JSON
        bdir = self.backups / "sync-bad"
        rel_dir = bdir / ".gemini" / "config"
        rel_dir.mkdir(parents=True)
        (rel_dir / "hooks.json").write_text("[]", encoding="utf-8")
        (self.home / ".gemini" / "config").mkdir(parents=True, exist_ok=True)
        (self.home / ".gemini" / "config" / "hooks.json").write_text("{}", encoding="utf-8")
        rc, out = self.run_sync("--remove", "--host", "antigravity", "--from-backup", str(bdir))
        self.assertNotEqual(rc, 0)
        self.assertIn("object", out.lower())


if __name__ == "__main__":
    unittest.main()
