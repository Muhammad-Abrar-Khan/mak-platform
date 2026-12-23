#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stdlib unit tests for tools/optional/*.py (no optional package installs required)."""
import contextlib
import importlib.util
import io
import json
import py_compile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

OPT_DIR = Path(__file__).resolve().parent.parent / "optional"


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, OPT_DIR / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sec = _load("opt_sec", "mak-secret-scan.py")
img = _load("opt_img", "mak-image-audit.py")
seo = _load("opt_seo", "mak-seo-crawl.py")


class TestOptionalTools(unittest.TestCase):
    def test_all_optional_scripts_compile(self):
        for fn in ("mak-secret-scan.py", "mak-image-audit.py", "mak-seo-crawl.py"):
            py_compile.compile(str(OPT_DIR / fn), doraise=True)

    def test_secret_scan_clean_finding_masked_and_missing(self):
        with tempfile.TemporaryDirectory(prefix="opt-sec-") as tmp:
            t = Path(tmp)
            clean = t / "clean.txt"
            clean.write_text("hello world\n", encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = sec.main([str(clean), "--json"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(buf.getvalue())["status"], "PASS")

            fake_tok = "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"
            dirty = t / "dirty.txt"
            dirty.write_text(f"token = '{fake_tok}'\n", encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = sec.main([str(dirty), "--json"])
            self.assertEqual(rc, 1)
            self.assertNotIn(fake_tok, buf.getvalue())
            self.assertEqual(json.loads(buf.getvalue())["status"], "FAIL")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = sec.main([str(t / "missing.txt"), "--json"])
            self.assertEqual(rc, 2)
            self.assertEqual(json.loads(buf.getvalue())["status"], "ERROR")

    def test_secret_scan_walk_onerror_returns_error(self):
        with tempfile.TemporaryDirectory(prefix="opt-sec-err-") as tmp:
            def _boom(path, followlinks=False, onerror=None):
                if onerror:
                    err = PermissionError("denied")
                    err.filename = str(path)
                    onerror(err)
                return iter(())
            with mock.patch("os.walk", side_effect=_boom):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = sec.main([tmp, "--json"])
            self.assertEqual(rc, 2)
            self.assertEqual(json.loads(buf.getvalue())["status"], "ERROR")

    def test_image_audit_guards_and_missing_deps(self):
        with tempfile.TemporaryDirectory(prefix="opt-img-") as tmp:
            t = Path(tmp)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = img.main([str(t / "nope"), "--out-dir", str(t / "out"), "--json"])
            self.assertEqual(rc, 2)
            self.assertEqual(json.loads(buf.getvalue())["status"], "ERROR")

            inp = t / "in"
            inp.mkdir()
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = img.main([str(inp), "--out-dir", str(inp / "sub"), "--json"])
            self.assertEqual(rc, 2)
            self.assertIn("separate", buf.getvalue())

            with mock.patch.object(img, "_load_optional_deps", return_value=(None, None, None, None, None, None, "ModuleNotFoundError: No module named 'cv2'")):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = img.main([str(inp), "--out-dir", str(t / "out"), "--json"])
                self.assertEqual(rc, 2)
                self.assertEqual(json.loads(buf.getvalue())["status"], "CAN'T VERIFY")

    def test_seo_crawl_guards_and_missing_deps(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = seo.main(["https://example.com", "--json"])
        self.assertEqual(rc, 2)
        self.assertEqual(json.loads(buf.getvalue())["status"], "ERROR")

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = seo.main(["file:///etc/passwd", "--authorized", "--json"])
        self.assertEqual(rc, 2)
        self.assertEqual(json.loads(buf.getvalue())["status"], "ERROR")

        with mock.patch.object(seo, "_is_blocked_ip", return_value=False), \
             mock.patch.object(seo, "_load_playwright", return_value=(None, "ModuleNotFoundError: No module named 'playwright'")):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = seo.main(["https://example.com", "--authorized", "--json"])
            self.assertEqual(rc, 2)
            self.assertEqual(json.loads(buf.getvalue())["status"], "CAN'T VERIFY")

    def test_seo_crawl_ssrf_and_xml_entity_guards(self):
        for bad_url in ("http://169.254.169.254/latest/meta-data/", "http://127.0.0.1:8080/", "https://user:pass@example.com/"):
            with self.subTest(url=bad_url):
                url, err = seo._validate_start_url(bad_url, allow_localhost=False)
                self.assertIsNone(url)
                self.assertTrue(err)
        url_ok, err_ok = seo._validate_start_url("http://127.0.0.1:8080/", allow_localhost=True)
        self.assertIsNone(err_ok)
        self.assertIn("127.0.0.1", url_ok)
        with self.assertRaises(ValueError):
            seo._parse_sitemap_xml('<!DOCTYPE foo [<!ENTITY x "boom">]><urlset/>')
        with self.assertRaises(ValueError):
            seo._parse_sitemap_xml('<!ENTITY x "boom"><urlset/>')
        self.assertEqual(seo._parse_sitemap_xml('<urlset><url><loc>https://example.com/</loc></url></urlset>'), 1)

    def test_image_audit_finds_edited_photos_but_not_soft_ones(self):
        _, np, Image, ImageDraw, _, _, err = img._load_optional_deps()
        if err:
            self.skipTest("Pillow or numpy not installed")
        from PIL import ImageFilter

        def photo():
            im = Image.new("RGB", (800, 800), "white")
            d = ImageDraw.Draw(im)
            d.polygon([(250, 80), (560, 90), (600, 700), (230, 690)], fill=(70, 40, 30))
            d.rectangle((560, 200, 700, 660), fill=(75, 42, 30))
            return im.filter(ImageFilter.GaussianBlur(1.5))

        with tempfile.TemporaryDirectory(prefix="opt-img-") as tmp:
            inp, out = Path(tmp) / "in", Path(tmp) / "out"
            inp.mkdir()
            photo().save(inp / "clean.png")
            boxed = photo()
            ImageDraw.Draw(boxed).rectangle((200, 560, 330, 720), fill="white")
            boxed.save(inp / "boxed.png")
            lined = photo()
            ImageDraw.Draw(lined).line((100, 760, 500, 760), fill="black", width=2)
            lined.save(inp / "lined.png")
            for ext, opt in (("jpg", {"quality": 85}), ("webp", {"quality": 80})):  # blurred colour must not hide it
                boxed.save(inp / f"boxed-{ext}.{ext}", **opt)
                photo().save(inp / f"clean-{ext}.{ext}", **opt)
            low = np.asarray(lined.convert("RGB")).min(axis=2).astype(np.int16)
            self.assertGreater(img._stray_line(low, np)[0], 0.4)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = img.main([str(inp), "--out-dir", str(out), "--json"])
            rep = json.loads(buf.getvalue())
            self.assertEqual(rc, 1, rep["errors"])
            for ext in ("jpg", "webp"):
                got = {r["filename"]: r["edited_spot"] for r in rep["records"]}
                self.assertIsNone(got[f"clean-{ext}.{ext}"])
                self.assertIsNotNone(got[f"boxed-{ext}.{ext}"], ext)
            spots = {r["filename"]: r["edited_spot"] for r in rep["records"]}
            self.assertIsNone(spots["clean.png"])
            self.assertTrue(200 <= spots["boxed.png"][0] <= 360 and 530 <= spots["boxed.png"][1] <= 720, spots)
            self.assertTrue(abs(spots["lined.png"][1] - 760) <= 5 or spots["lined.png"][1] > 700, spots)
            self.assertTrue((out / "closeups-01.png").is_file())
            self.assertEqual(len(list(inp.iterdir())), 7)

    def test_image_audit_caps_pixels(self):
        self.assertLessEqual(img.MAX_IMAGE_PIXELS, 50_000_000)


if __name__ == "__main__":
    unittest.main()
