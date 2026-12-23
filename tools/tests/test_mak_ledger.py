#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for tools/mak-ledger.py and tools/mak_evidence.py (stdlib + unittest, synthetic data only)."""
import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import mak_evidence as ev  # noqa: E402

spec = importlib.util.spec_from_file_location("mak_ledger", TOOLS / "mak-ledger.py")
led = importlib.util.module_from_spec(spec)
spec.loader.exec_module(led)


def make_xlsx(path, sheets):
    """sheets: [(name, state, sheet_xml_body)] with shared strings ['Page', 'Fix']."""
    main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", f"<workbook {main} {rel}><sheets>" + "".join(
            f'<sheet name="{n}" sheetId="{i}" {f"state={chr(34)}{st}{chr(34)}" if st else ""} r:id="rId{i}"/>'
            for i, (n, st, _) in enumerate(sheets, 1)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", "<Relationships>" + "".join(
            f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1)) + "</Relationships>")
        z.writestr("xl/sharedStrings.xml", f"<sst {main}><si><t>Page</t></si><si><r><t>F</t></r><r><t>ix</t></r><rPh><t>no</t></rPh></si></sst>")
        for i, (_, _, body) in enumerate(sheets, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", f"<worksheet {main}>{body}</worksheet>")


SHEET = (
    '<sheetData>'
    '<row r="1"><c r="A1" t="inlineStr"><is><t>SEO fixes for the client</t></is></c></row>'
    '<row r="2"><c r="A2" t="s"><v>0</v></c><c r="B2" t="s"><v>1</v></c></row>'
    '<row r="3"><c r="A3" t="inlineStr"><is><t>/about</t></is></c><c r="B3" t="inlineStr"><is><t>add H1</t></is></c></row>'
    '<row r="4"><c r="B4" t="inlineStr"><is><t>shorten title</t></is></c></row>'
    '<row r="5" hidden="1"><c r="A5" t="inlineStr"><is><t>/contact</t></is></c><c r="B5" t="inlineStr"><is><t>=1+1</t></is></c></row>'
    '<row r="6"/>'
    '</sheetData><mergeCells><mergeCell ref="A3:A4"/></mergeCells>'
)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="mak-ledger-")
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.ledger = self.dir / "ledger.csv"

    def run_cli(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = led.main([str(a) for a in args])
        return rc, buf.getvalue()

    def rows(self):
        return led.load(self.ledger)


class TestLedger(Base):
    def test_every_sheet_row_is_imported_including_headings_hidden_and_merged(self):
        x = self.dir / "client.xlsx"
        make_xlsx(x, [("Fixes", "", SHEET), ("Old", "hidden", '<sheetData><row r="1"><c r="A1"><v>7</v></c></row></sheetData>')])
        rc, out = self.run_cli("init", self.ledger, x)
        self.assertEqual(rc, 0, out)
        r = self.rows()
        self.assertEqual([i["location"] for i in r], ["Fixes!1", "Fixes!2", "Fixes!3", "Fixes!4", "Fixes!5", "Old!1"])
        self.assertEqual([i["status"] for i in r], ["OPEN"] * 6)  # a heading is only a guess, so a person closes it
        self.assertIn("looks like a column header row", r[1]["note"])
        self.assertEqual(r[2]["requirement"], "Page: /about | Fix: add H1")
        self.assertEqual(r[3]["requirement"], "Page: /about | Fix: shorten title")  # merged cell filled down
        self.assertIn("hidden", r[4]["note"])
        self.assertIn("hidden", r[5]["note"])
        self.assertIn("header = Page | Fix", out)

    def test_rerun_keeps_status_adds_new_rows_and_reports_removed_ones(self):
        src = self.dir / "list.md"
        src.write_text("# Home\n- [ ] fix title\n- [x] add alt text\n\n1. compress hero\n|---|---|\n", encoding="utf-8")
        self.assertEqual(self.run_cli("init", self.ledger, src)[0], 0)
        self.assertEqual([r["requirement"] for r in self.rows()], ["[Home] fix title", "[Home] add alt text", "[Home] compress hero"])
        proof = self.dir / "proof.txt"
        proof.write_text("title is 54 characters", encoding="utf-8")
        self.assertEqual(self.run_cli("set", self.ledger, "R0001", "--status", "PASS", "--evidence", "proof.txt")[0], 0)
        src.write_text("# Home\n- fix title\n- compress hero\n- new point\n", encoding="utf-8")
        rc, out = self.run_cli("init", self.ledger, src)
        self.assertEqual(rc, 0)
        self.assertIn("1 new rows, 4 in total", out)
        self.assertIn("no longer in the source (kept, check them): R0002", out)
        by = {r["id"]: r for r in self.rows()}
        self.assertEqual((by["R0001"]["status"], by["R0004"]["requirement"]), ("PASS", "[Home] new point"))

    def test_identical_rows_are_not_merged_into_one(self):
        src = self.dir / "a.txt"
        src.write_text("check link\ncheck link\n", encoding="utf-8")
        self.run_cli("init", self.ledger, src)
        self.run_cli("init", self.ledger, src)
        self.assertEqual(len(self.rows()), 2)

    def test_pass_needs_evidence_other_statuses_need_a_note_and_status_exit_codes(self):
        src = self.dir / "a.csv"
        src.write_text("Page;Issue\n/a;one\n/b;two\n/c;three\n", encoding="utf-8")
        self.run_cli("init", self.ledger, src)
        self.assertEqual([r["requirement"] for r in self.rows()][1:], ["Page: /a | Issue: one", "Page: /b | Issue: two", "Page: /c | Issue: three"])
        self.assertEqual(self.run_cli("set", self.ledger, "R0001", "--status", "N/A", "--note", "column names")[0], 0)
        self.assertEqual(self.run_cli("status", self.ledger)[0], 1)
        rc, out = self.run_cli("set", self.ledger, "R0002", "--status", "PASS", "--evidence", "looks good to me")
        self.assertEqual(rc, 2)
        self.assertIn("PASS refused", out)
        self.assertEqual(self.rows()[1]["status"], "OPEN")
        self.assertEqual(self.run_cli("set", self.ledger, "R0002", "--status", "BLOCKED")[0], 2)
        self.assertEqual(self.run_cli("set", self.ledger, "R0002,R0003", "--status", "PASS", "--evidence", "https://uat.example.com/a -> 200")[0], 0)
        self.assertEqual(self.run_cli("set", self.ledger, "R0004", "--status", "BLOCKED", "--note", "waiting for client text")[0], 0)
        self.assertEqual(self.run_cli("status", self.ledger)[0], 2)
        self.assertEqual(self.run_cli("set", self.ledger, "R0004", "--status", "N/A", "--note", "page removed by client")[0], 0)
        rc, out = self.run_cli("status", self.ledger, "--json")
        self.assertEqual((rc, json.loads(out)["complete"]), (0, True))
        self.assertEqual(self.run_cli("set", self.ledger, "R9999", "--status", "N/A", "--note", "x")[0], 2)

    def test_bulk_set_and_next(self):
        src = self.dir / "a.txt"
        src.write_text("one\ntwo\nthree\n", encoding="utf-8")
        self.run_cli("init", self.ledger, src)
        res = self.dir / "r.json"
        res.write_text(json.dumps([{"id": "R0001", "status": "PASS", "evidence": "git diff --stat -> 2 files"},
                                   {"id": "R0002", "status": "PASS", "evidence": "done"}]), encoding="utf-8")
        rc, out = self.run_cli("set", self.ledger, "--from", res)
        self.assertEqual(rc, 2)
        self.assertIn("updated 1 rows", out)
        self.assertIn("R0002: PASS refused", out)
        rc, out = self.run_cli("next", self.ledger, "-n", "1")
        self.assertIn("R0002", out)
        self.assertNotIn("R0003", out)
        self.assertIn("2 rows left", out)

    def test_formula_cells_stay_text_and_round_trip(self):
        src = self.dir / "a.txt"
        src.write_text('=HYPERLINK("http://x","y")\n', encoding="utf-8")
        self.run_cli("init", self.ledger, src)
        self.assertIn("'=HYPERLINK", self.ledger.read_text(encoding="utf-8-sig"))
        self.assertTrue(self.rows()[0]["requirement"].startswith("=HYPERLINK"))

    def test_tickets_written_as_headings_are_rows(self):
        src = self.dir / "t.md"
        src.write_text("# Sprint\n## Fix login\n### Detail\n### T-1 Login\n### T-2 Phone\nsee the footer\n### T-3 Hero\n", encoding="utf-8")
        self.run_cli("init", self.ledger, src)
        self.assertEqual([r["requirement"] for r in self.rows()], ["Fix login", "Detail", "T-1 Login", "[T-2 Phone] see the footer", "T-3 Hero"])

    def test_same_file_name_in_two_folders_keeps_all_rows(self):
        for d in ("en", "ar"):
            (self.dir / d).mkdir()
            (self.dir / d / "list.txt").write_text(f"one\ntwo\n{d}\n", encoding="utf-8")
        self.run_cli("init", self.ledger, self.dir / "en/list.txt", self.dir / "ar/list.txt")
        self.assertEqual(len(self.rows()), 6)
        self.assertEqual({r["source"] for r in self.rows()}, {"en/list.txt", "ar/list.txt"})

    def test_formula_without_result_dates_and_hostile_files(self):
        x = self.dir / "f.xlsx"
        make_xlsx(x, [("A", "", '<sheetData><row r="1"><c r="A1"><f>HYPERLINK("u","t")</f></c></row><row r="2"><c r="A2" s="1"><v>46399</v></c></row></sheetData>')])
        with zipfile.ZipFile(x, "a") as z:
            z.writestr("xl/styles.xml", f'<styleSheet xmlns="{led.NS[1:-1]}"><cellXfs><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>')
        self.assertEqual(self.run_cli("init", self.ledger, x)[0], 0)
        r = [i["requirement"] for i in self.rows()]
        self.assertTrue(r[0].startswith('=HYPERLINK("u","t")'), r)
        self.assertEqual(r[1], "2027-01-12")
        wide = self.dir / "wide.xlsx"
        make_xlsx(wide, [("A", "", '<sheetData><row r="1"><c r="ZZZZZ1"><v>1</v></c></row></sheetData>')])
        rc, out = self.run_cli("init", self.dir / "w.csv", wide)
        self.assertEqual(rc, 2)
        self.assertIn("outside the size", out)
        bz = self.dir / "bz.xlsx"
        with zipfile.ZipFile(bz, "w", zipfile.ZIP_BZIP2) as z:
            z.writestr("xl/workbook.xml", "<workbook/>")
        self.assertEqual(self.run_cli("init", self.dir / "w.csv", bz)[0], 2)

    def test_line_break_inside_a_csv_cell(self):
        src = self.dir / "a.csv"
        src.write_text('Page,Issue\n/a,"Change title\nand description"\n', encoding="utf-8")
        self.run_cli("init", self.ledger, src)
        self.assertEqual(self.rows()[1]["requirement"], "Page: /a | Issue: Change title and description")

    def test_own_columns_stay_and_unproven_pass_is_not_complete(self):
        src = self.dir / "a.txt"
        src.write_text("".join(f"item {i}\n" for i in range(12)), encoding="utf-8")
        self.run_cli("init", self.ledger, src)
        rows = self.rows()
        for r in rows:
            r["Client comment"] = "ok"
        rows[0]["status"] = "PASS"
        led.save(self.ledger, rows)
        self.assertEqual(self.run_cli("set", self.ledger, "R0002-R0012", "--status", "PASS", "--evidence", "https://uat.example.com/a -> 200")[0], 0)
        self.assertEqual({r["Client comment"] for r in self.rows()}, {"ok"})
        rc, out = self.run_cli("status", self.ledger)
        self.assertEqual(rc, 1)
        self.assertIn("UNPROVEN: 12", out)
        self.assertEqual(self.run_cli("set", self.ledger, "R0003", "--area", "CODE")[0], 0)
        self.assertEqual((self.rows()[2]["area"], self.rows()[2]["status"]), ("CODE", "PASS"))
        self.assertEqual(self.run_cli("set", self.ledger, "--sheet", "a.txt", "--status", "N/A", "--note", "reference")[0], 0)
        self.assertEqual(self.run_cli("status", self.ledger)[0], 0)

    def test_deleted_rows_and_na_without_a_note_are_not_complete(self):
        src = self.dir / "a.txt"
        src.write_text("one\ntwo\nthree\n", encoding="utf-8")
        self.run_cli("init", self.ledger, src)
        rows = self.rows()
        for r in rows:
            r["status"] = "N/A"
        led.save(self.ledger, rows)
        self.assertEqual(self.run_cli("status", self.ledger)[0], 1)
        for r in rows:
            r["note"] = "not wanted"
        led.save(self.ledger, [rows[0], rows[2]])
        rc, out = self.run_cli("status", self.ledger)
        self.assertEqual(rc, 1)
        self.assertIn("R0002", out)
        text = Path(self.ledger).read_text(encoding="utf-8-sig").splitlines()
        Path(self.ledger).write_text("\n".join(text[:2]) + "\n", encoding="utf-8")  # cut off by hand
        self.assertEqual(self.run_cli("status", self.ledger)[0], 1)

    def test_a_file_in_use_for_a_moment_is_tried_again(self):
        answers = [PermissionError(), PermissionError(), "done"]
        def action():
            x = answers.pop(0)
            if isinstance(x, Exception): raise x
            return x
        self.assertEqual(led._retry(action), "done")

    def test_parallel_updates_are_not_lost(self):
        src = self.dir / "a.txt"
        src.write_text("".join(f"item {i}\n" for i in range(6)), encoding="utf-8")
        self.run_cli("init", self.ledger, src)
        ps = [subprocess.Popen([sys.executable, str(TOOLS / "mak-ledger.py"), "set", str(self.ledger), f"R000{i}", "--status", "FAIL", "--note", "x"], stdout=subprocess.DEVNULL) for i in range(1, 7)]
        self.assertEqual([p.wait(60) for p in ps], [0] * 6)
        self.assertEqual({r["status"] for r in self.rows()}, {"FAIL"})
        self.assertFalse(list(self.dir.glob("*.lock")))

    def test_refusals(self):
        src = self.dir / "a.txt"
        src.write_text("one\n", encoding="utf-8")
        rc, out = self.run_cli("init", led.PLATFORM_ROOT / "reports" / "x.csv", src)
        self.assertEqual(rc, 2)
        self.assertIn("platform folder", out)
        self.assertEqual(self.run_cli("init", self.dir / "x.txt", src)[0], 2)
        self.assertEqual(self.run_cli("init", self.ledger, self.dir / "missing.xlsx")[0], 2)
        (self.dir / "bad.xlsx").write_bytes(b"not a zip")
        self.assertEqual(self.run_cli("init", self.ledger, self.dir / "bad.xlsx")[0], 2)
        (self.dir / "a.docx").write_bytes(b"x")
        self.assertEqual(self.run_cli("init", self.ledger, self.dir / "a.docx")[0], 2)
        evil = self.dir / "evil.xlsx"
        make_xlsx(evil, [("A", "", SHEET)])
        with zipfile.ZipFile(evil, "a") as z:
            z.writestr("xl/_rels/x", "")
        self.assertEqual(self.run_cli("status", self.ledger)[0], 2)  # no ledger was created by the refusals

    def test_xml_entity_declarations_are_refused(self):
        x = self.dir / "e.xlsx"
        with zipfile.ZipFile(x, "w") as z:
            z.writestr("xl/workbook.xml", '<!DOCTYPE a [<!ENTITY b "c">]><workbook/>')
            z.writestr("xl/_rels/workbook.xml.rels", "<Relationships/>")
        rc, out = self.run_cli("init", self.ledger, x)
        self.assertEqual(rc, 2)
        self.assertIn("DOCTYPE/ENTITY", out)


class TestEvidence(Base):
    def test_prose_missing_files_and_bare_home_page_are_refused(self):
        for text in ("", "looks good", "I looked at the git and it seems fine", "every node on the page looked ok", "no axe problems I think",
                     "should be ok in docker", "git looks fine to me", "python is fine", "reports/none.md", "proof.png",
                     "python tools/no-such-script.py", "Lighthouse 95", "axe 0 violations", "node 20 works", "playwright test not run yet", "npm audit was skipped",
                     "npm run build -> exit 1, 14 errors", "README.md", "src/(shop)/missing.tsx", "desktop / mobile both look good", "//cdn.example.com/a.png",
                     "https://user:secret@example.com/a", "curl -u me:secret https://example.com/a", "npm test failed", "npm run build crashed", "https://x.example/about returns 404", "npm run build -> error TS2304", "curl -I https://x.example/a -> 500",
                     "https://x.example/about not checked", "https://example.com/", "http://nope"):
            with self.subTest(text=text):
                ok, kind, why = ev.check_evidence(text, [self.dir])
                self.assertFalse(ok)
                self.assertTrue(why)

    def test_files_commands_and_urls_are_accepted(self):
        (self.dir / "report 1.md").write_text("ok", encoding="utf-8")
        (self.dir / "shot.png").write_bytes(b"x")
        (self.dir / "Screenshot (2) 101530.png").write_bytes(b"x")
        for text, kind in (("Screenshot (2) 101530.png", "file"), ("Screenshot (2) 101530.png -> header fixed", "file"), ("tsc --noEmit -> 0 errors", "command"),
                           ("npm test -> 12 passed, 0 failed", "command"), ("npm test -> 41 passed, 1 skipped", "command"), ("python -m pytest -> 402 passed", "command"), ("cd app && npm test -> 4 passed", "command"),
                           ("go test ./... -> ok", "command"), ('rg "not done" src -> 0 matches', "command"), ("shot.png", "file"), ("shot.png:12", "file"), ("see `report 1.md`", "file"), (str(self.dir / "shot.png"), "file"),
                           ("npm run build -> exit 0", "command"), ("`dotnet test` -> 53 passed", "command"), ("$ git status --short", "command"),
                           ("https://example.com/products/a", "url"), ("https://example.com/ -> 200, title 54 characters", "url")):
            with self.subTest(text=text):
                self.assertEqual(ev.check_evidence(text, [self.dir])[:2], (True, kind))

    def test_empty_file_is_not_evidence(self):
        (self.dir / "empty.md").write_text("", encoding="utf-8")
        ok, _, why = ev.check_evidence("empty.md", [self.dir])
        self.assertFalse(ok)
        self.assertIn("empty", why)


if __name__ == "__main__":
    unittest.main()
