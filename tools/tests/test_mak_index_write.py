"""The index is replaced in one step, also while another session reads it."""
import contextlib, importlib.util, io, json, os, tempfile, unittest
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parents[1] / "mak-registry.py"


class TestIndexWrite(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("mak_registry_write", SRC)
        self.mak = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mak)
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.mak.ROOT, self.mak.INDEX, self.mak.HOST_ROOTS = root, root / "registry" / "skill-index.json", []

    def build(self, fail_times):
        real, calls = os.replace, []
        def replace(a, b):
            calls.append(a)
            if len(calls) <= fail_times: raise PermissionError("in use")
            real(a, b)
        with mock.patch.object(os, "replace", replace), mock.patch("time.sleep"), contextlib.redirect_stdout(io.StringIO()):
            self.mak.cmd_build()
        return len(calls)

    def leftovers(self):
        return list(self.mak.INDEX.parent.glob("*.tmp"))

    def test_a_file_in_use_is_tried_again(self):
        self.assertEqual(self.build(3), 4)
        json.loads(self.mak.INDEX.read_text(encoding="utf-8"))
        self.assertEqual(self.leftovers(), [])

    def test_giving_up_is_reported_and_leaves_nothing_behind(self):
        with self.assertRaises(PermissionError): self.build(99)
        self.assertEqual(self.leftovers(), [])


if __name__ == "__main__":
    unittest.main()
