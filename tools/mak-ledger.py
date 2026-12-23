#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak-ledger: nothing-left-behind tracker for sheets, ticket lists and multi-part requests.

Every row of the source (.xlsx all sheets, .csv/.tsv, .md, .txt) becomes one ledger row with a status.
A job is finished only when `status` exits 0. The ledger is a CSV that opens in Excel.

  init   <ledger.csv> <source> [<source> ...]     import every row; re-run any time, known rows keep their status
  next   <ledger.csv> [-n 10]                     the next rows that still need work
  set    <ledger.csv> <id>[,<id>...] --status PASS --evidence "..." [--note "..."] [--area CODE]
  set    <ledger.csv> <ids> --area CODE           label rows only; ids may be ranges: R0040-R0101
  set    <ledger.csv> --sheet "Summary" --status N/A --note "reference only"     every row of one sheet or file
  set    <ledger.csv> --from results.json         bulk: [{"id","status","evidence","note","area"}]
  status <ledger.csv> [--json]                    counts and the ids still open

Status values: OPEN, PASS, FAIL, CAN'T VERIFY, BLOCKED (waiting on someone), N/A.
PASS needs real evidence (tools/mak_evidence.py: a command, an existing file or a URL). Every other status needs a note.
A PASS typed by hand without evidence, or one web address used for more than 10 PASS rows, does not count as closed.
Exit codes: 0 = every row is PASS or N/A, 1 = rows are OPEN or FAIL (or unproven), 2 = only CAN'T VERIFY/BLOCKED rows remain, or an error.
Reads sources read-only, keeps hidden sheets/rows (marked), never sends anything anywhere, and refuses to store a
ledger inside the platform folder because client rows must stay in the client's own project folder.
"""
import argparse
import contextlib
import csv
import datetime
import hashlib
import json
import os
import io
import re
import subprocess
import sys
import tempfile
import time
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mak_evidence import PLATFORM_ROOT, check_evidence  # noqa: E402

FIELDS = ["id", "source", "location", "requirement", "area", "status", "evidence", "note", "updated", "key"]
STATUSES = ("OPEN", "PASS", "FAIL", "CAN'T VERIFY", "BLOCKED", "N/A")
CLOSED = ("PASS", "N/A")
MAX_TEXT = 4000
MAX_ROWS = 100_000
MAX_XML_BYTES = 200 * 1024 * 1024
MAX_COLS = 16_384  # Excel's own limit
MAX_CELLS = 5_000_000
MAX_SAME_URL = 10
csv.field_size_limit(10_000_000)
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


class LedgerError(Exception):
    pass


# ---------------------------------------------------------------- source readers
def _xml(z, name):
    try:
        info = z.getinfo(name)
    except KeyError:
        return None
    if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        raise LedgerError(f"{name} uses a compression that Excel does not write; refusing to read it")
    with z.open(info) as f:
        raw = f.read(MAX_XML_BYTES + 1)  # the size written in the file can be a lie
    if info.file_size > MAX_XML_BYTES or len(raw) > MAX_XML_BYTES:
        raise LedgerError(f"{name} is too large to read safely")
    if b"\0" in raw:
        raise LedgerError(f"{name} is not UTF-8 XML; refusing to parse it")
    if b"<!DOCTYPE" in raw[:4096] or b"<!ENTITY" in raw:
        raise LedgerError(f"{name} contains a DOCTYPE/ENTITY declaration; refusing to parse it")
    return ET.fromstring(raw)


def _si_text(si):
    # direct text and rich-text runs; phonetic hints (rPh) are not cell content
    parts = [t.text or "" for t in si.findall(f"{NS}t")]
    parts += [t.text or "" for r in si.findall(f"{NS}r") for t in r.findall(f"{NS}t")]
    return "".join(parts)


def _col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
        if n > MAX_COLS:
            raise LedgerError(f"cell {ref[:12]} is outside the size of an Excel sheet")
    return n - 1


def _date_styles(z):
    """-> (set of cell style numbers that show a date or time, True when the book counts from 1904)."""
    st, book = _xml(z, "xl/styles.xml"), _xml(z, "xl/workbook.xml")
    pr = book.find(f"{NS}workbookPr") if book is not None else None
    old = pr is not None and pr.get("date1904") in ("1", "true")
    if st is None:
        return set(), old
    custom = {f.get("numFmtId"): re.sub(r'"[^"]*"|\\.|\[[^\]]*\]', "", f.get("formatCode") or "") for f in st.iter(f"{NS}numFmt")}
    dates = {str(i) for i in [*range(14, 23), *range(45, 48)]} | {i for i, c in custom.items() if re.search(r"[ymdhs]", c, re.I)}
    xfs = st.find(f"{NS}cellXfs")
    return {i for i, x in enumerate(xfs if xfs is not None else []) if x.get("numFmtId") in dates}, old


def _date(text, old):
    try:
        d = datetime.datetime(1904, 1, 1) if old else datetime.datetime(1899, 12, 30)
        d += datetime.timedelta(seconds=round(float(text) * 86400))
    except (ValueError, OverflowError):
        return text
    if 0 <= float(text) < 1:
        return d.strftime("%H:%M")
    return d.strftime("%Y-%m-%d" if (d.hour, d.minute) == (0, 0) else "%Y-%m-%d %H:%M")


def read_xlsx(path):
    """-> [(sheet_name, hidden, [(row_number, hidden, [cell, ...]), ...])]. Vertical merges are filled down."""
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise LedgerError(f"not a readable .xlsx file: {path}")
    with z:
        book = _xml(z, "xl/workbook.xml")
        rels = _xml(z, "xl/_rels/workbook.xml.rels")
        if book is None or rels is None:
            raise LedgerError(f"not a readable .xlsx file: {path}")
        target = {r.get("Id"): r.get("Target") for r in rels}
        sst = _xml(z, "xl/sharedStrings.xml")
        shared = [_si_text(si) for si in sst.findall(f"{NS}si")] if sst is not None else []
        dates, old = _date_styles(z)
        out = []
        for sh in book.iter(f"{NS}sheet"):
            t = (target.get(sh.get(REL)) or "").lstrip("/")
            root = _xml(z, t if t.startswith("xl/") else "xl/" + t)
            if root is None:
                raise LedgerError(f"sheet {sh.get('name')!r} could not be read")
            rows, total = {}, 0
            for auto, r in enumerate(root.iter(f"{NS}row"), 1):
                num = int(r.get("r") or auto)
                cells = {}
                for pos, c in enumerate(r.findall(f"{NS}c")):
                    kind, v = c.get("t"), c.find(f"{NS}v")
                    if kind == "inlineStr":
                        node = c.find(f"{NS}is")
                        val = _si_text(node) if node is not None else ""
                    elif v is None or v.text is None:
                        f = c.find(f"{NS}f")  # a formula that was saved without its result
                        val = "" if f is None else "=" + (f.text or "(formula)") + "  [no saved result: open and save the file in Excel]"
                    elif kind == "s":
                        val = shared[int(v.text)]
                    elif kind == "b":
                        val = "TRUE" if v.text == "1" else "FALSE"
                    else:
                        val = _date(v.text, old) if kind in (None, "n") and int(c.get("s") or 0) in dates else v.text
                    cells[_col(c.get("r")) if c.get("r") else pos] = " ".join(val.split())
                rows[num] = (r.get("hidden") in ("1", "true"), cells)
                total += max(cells, default=0) + 1
                if len(rows) > MAX_ROWS or total > MAX_CELLS:
                    raise LedgerError(f"sheet {sh.get('name')!r} has more than {MAX_ROWS} rows")
            for m in root.iter(f"{NS}mergeCell"):
                a, _, b = (m.get("ref") or "").partition(":")
                ra, rb = re.match(r"([A-Z]+)(\d+)", a), re.match(r"([A-Z]+)(\d+)", b or a)
                if not ra or not rb:
                    continue
                top, bottom, col = int(ra.group(2)), int(rb.group(2)), _col(ra.group(1))
                val = rows.get(top, (False, {}))[1].get(col, "")
                for n in range(top + 1, min(bottom, top + MAX_ROWS) + 1):
                    if val and n in rows and any(rows[n][1].values()):
                        rows[n][1].setdefault(col, val)
                        rows[n][1][col] = rows[n][1][col] or val
            table = []
            for num in sorted(rows):
                hidden, cells = rows[num]
                table.append((num, hidden, [cells.get(i, "") for i in range(max(cells) + 1)] if cells else []))
            out.append((sh.get("name") or "sheet", (sh.get("state") or "visible") != "visible", table))
        return out


def _text(path):
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def read_table(path):
    txt = _text(path)
    if path.suffix.lower() == ".tsv":
        delim = "\t"
    else:
        first = next((ln for ln in txt.splitlines() if ln.strip()), "")
        delim = max(",;\t|", key=first.count) if any(d in first for d in ",;\t|") else ","
    rows = [(n, False, [" ".join(c.split()) for c in r]) for n, r in enumerate(csv.reader(io.StringIO(txt, newline=""), delimiter=delim), 1)]
    return [(path.name, False, rows)]


def read_lines(path):
    """Markdown or text: every non-empty line is a row; headings give context; table rules are skipped.
    A heading with nothing below it is a row of its own (tickets are often written as headings)."""
    out, heading, bare = [], "", None  # bare = (line, level, text) of a heading that has no text yet
    for n, ln in enumerate(_text(path).splitlines(), 1):
        s = ln.strip()
        if not s or re.fullmatch(r"[|\s:+=_*-]+", s):
            continue
        h = re.match(r"^(#{1,6})\s+(.*)$", s) if path.suffix.lower() == ".md" else None
        if h:
            if bare and (len(h.group(1)) <= bare[1] or bare[1] > 1):  # only the document title may stand alone
                out.append((bare[0], bare[2]))
            heading = h.group(2).strip()
            bare = (n, len(h.group(1)), heading)
            continue
        s = re.sub(r"^(?:[-*+•]\s+|\d{1,4}[.)]\s+)?(?:\[[ xX]\]\s+)?", "", s).strip().strip("|").strip()
        if s:
            bare = None
            out.append((n, f"[{heading}] {s}" if heading else s))
    if bare:
        out.append((bare[0], bare[2]))
    return out


def _header_index(table):
    """Index of the column-header row, or None. It is a guess, so the row is still imported as OPEN."""
    filled = [sum(1 for c in cells if c) for _, _, cells in table[:60]]
    widest = max(filled, default=0)
    if widest < 2:
        return None
    for i, (_, _, cells) in enumerate(table[:15]):
        have = [c for c in cells if c]
        if len(have) >= 2 and len(have) >= 0.6 * widest:
            wordy = all(len(c) <= 60 and not re.fullmatch(r"[\d.,%/:\s-]+", c) for c in have)
            return i if wordy and i + 1 < len(table) else None
    return None


def read_source(path):
    """-> (rows, notes). rows: dicts with location, requirement, status, note."""
    p = Path(path)
    if not p.is_file():
        raise LedgerError(f"source not found: {p}")
    ext = p.suffix.lower()
    if ext in (".md", ".txt"):
        rows = [{"location": f"line {n}", "requirement": t, "status": "OPEN", "note": ""} for n, t in read_lines(p)]
        return rows, [f"{p.name}: {len(rows)} lines"]
    if ext in (".xlsx", ".xlsm"):
        sheets = read_xlsx(p)
    elif ext in (".csv", ".tsv"):
        sheets = read_table(p)
    else:
        raise LedgerError(f"unsupported source type {ext!r}: export it to .xlsx, .csv, .md or .txt first")
    rows, notes = [], []
    for name, sheet_hidden, table in sheets:
        table = [r for r in table if any(r[2])]
        h = _header_index(table)
        names = table[h][2] if h is not None else []
        items = heads = hidden_rows = 0
        for i, (num, hidden, cells) in enumerate(table):
            loc = f"{name}!{num}" if ext in (".xlsx", ".xlsm") else f"row {num}"
            flag = "hidden in the source" if (hidden or sheet_hidden) else ""
            hidden_rows += bool(flag)
            if h is not None and i <= h:
                text = " | ".join(c for c in cells if c)
                why = "column header row" if i == h else "title above the table"
                rows.append({"location": loc, "requirement": text, "status": "OPEN", "note": f"looks like a {why}: set N/A if it asks for nothing"})
                heads += 1
                continue
            text = " | ".join(f"{names[j]}: {c}" if j < len(names) and names[j] else c for j, c in enumerate(cells) if c)
            rows.append({"location": loc, "requirement": text, "status": "OPEN", "note": flag})
            items += 1
        note = f"{p.name} / {name}: {items} rows + {heads} heading rows"
        if h is not None:
            note += f"; header = {' | '.join(c for c in names if c)[:160]}"
        if hidden_rows:
            note += f"; {hidden_rows} hidden rows included"
        notes.append(note)
    return rows, notes


# ---------------------------------------------------------------- ledger file
def _guard(path):
    p = Path(path).resolve()
    if p.suffix.lower() != ".csv":
        raise LedgerError("the ledger must be a .csv file")
    if p == PLATFORM_ROOT or PLATFORM_ROOT in p.parents:
        raise LedgerError("refusing to keep a ledger inside the platform folder: put it in the project it belongs to")
    return p


def _safe(v):
    # a client cell such as =HYPERLINK(...) must stay text when the ledger is opened in Excel
    v = re.sub(r"(;\s*)(?=[=+@-])", r"\1'", v)  # Excel may split at ";" in some countries
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def _unsafe(v):
    v = re.sub(r"(;\s*)'(?=[=+@-])", r"\1", v)
    return v[1:] if v[:1] == "'" and v[1:2] in ("=", "+", "-", "@", "\t", "\r") else v


def load(path):
    p = _guard(path)
    if not p.is_file():
        raise LedgerError(f"ledger not found: {p} (run init first)")
    txt = _text(p)  # Excel may have saved it again with another encoding or with ";"
    first = txt.split("\n", 1)[0]
    rd = csv.DictReader(io.StringIO(txt, newline=""), delimiter=max(",;\t", key=first.count))
    if not rd.fieldnames or not set(FIELDS) <= set(rd.fieldnames):
        raise LedgerError(f"not a mak ledger: {p}")
    names = FIELDS + [k for k in rd.fieldnames if k and k not in FIELDS]  # columns a person added stay
    return [{k: _unsafe(r.get(k) or "") for k in names} for r in rd]


def _retry(action):
    """Windows refuses for a moment while another process or a virus scanner has the file open."""
    for attempt in range(40):
        try:
            return action()
        except PermissionError:
            if attempt == 39:
                raise
            time.sleep(0.05)


@contextlib.contextmanager
def _lock(path):
    """Only one process may change a ledger at a time, otherwise one of two updates is lost."""
    p = _guard(path)
    lock = p.with_name(p.name + ".lock")
    p.parent.mkdir(parents=True, exist_ok=True)
    end = time.monotonic() + 30
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError):
            if time.monotonic() > end:
                raise LedgerError(f"another process is using the ledger; if none is running, delete {lock}")
            time.sleep(0.05)
    try:
        yield
    finally:
        _retry(lambda: lock.unlink(missing_ok=True))


def _ignored_by_git(p):
    """True or False inside a Git repository, None outside one or without git."""
    try:
        r = subprocess.run(["git", "-C", str(p.parent), "check-ignore", "-q", str(p)], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return {0: True, 1: False}.get(r.returncode)


def save(path, rows):
    p = _guard(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    # every row knows the highest id ever used, so rows cut off at the end are noticed too
    ids = [int(x) for r in rows for x in (str(r.get("last_id", "")), str(r.get("id", ""))[1:]) if x.isdigit()]
    rows = [{**r, "last_id": str(max(ids, default=0))} for r in rows]
    fd, tmp = tempfile.mkstemp(prefix=".mak-ledger-", suffix=".csv", dir=p.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8-sig", newline="") as f:
            names = FIELDS + [k for k in (rows[0] if rows else {}) if k not in FIELDS]
            w = csv.DictWriter(f, fieldnames=names)
            w.writeheader()
            for r in rows:
                w.writerow({k: _safe(str(r.get(k, ""))) for k in names})
        _retry(lambda: os.replace(tmp, p))
    except PermissionError:
        raise LedgerError(f"cannot write {p}: close it in Excel and try again")
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _key(source, location, text, seen):
    sheet = location.split("!", 1)[0] if "!" in location else ""
    base = f"{source}\0{sheet}\0{' '.join(text.lower().split())}"
    seen[base] = seen.get(base, 0) + 1
    return hashlib.sha256(f"{base}\0{seen[base]}".encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- commands
def cmd_init(ledger, sources):
    p = _guard(ledger)
    rows = load(p) if p.exists() else []
    known = {r["key"]: r for r in rows}
    nums = [int(m.group(1)) for r in rows if (m := re.fullmatch(r"R(\d+)", r["id"]))]
    nxt, added, fresh = max(nums, default=0) + 1, 0, set()
    paths = list({str(Path(s).resolve()): Path(s) for s in sources}.values())
    base = [q.name for q in paths]
    label = {q: q.name if base.count(q.name) == 1 else f"{q.resolve().parent.name}/{q.name}" for q in paths}
    if len(set(label.values())) < len(paths):
        raise LedgerError("two sources have the same folder and file name: rename one, so that no row is mixed up")
    names = set(label.values())
    for src in paths:
        got, notes = read_source(src)
        if not got:
            raise LedgerError(f"no rows found in {src}")
        seen, name = {}, label[src]
        for g in got:
            text = g["requirement"]
            k = _key(name, g["location"], text, seen)
            fresh.add(k)
            if k in known:
                known[k]["location"] = g["location"]
                continue
            if len(text) > MAX_TEXT:
                text = text[:MAX_TEXT] + " ... (cut: read the full cell in the source)"
            row = dict.fromkeys(FIELDS, "")
            row.update(id=f"R{nxt:04d}", source=name, location=g["location"], requirement=text, status=g["status"], note=g["note"], key=k)
            rows.append(row)
            known[k] = row
            nxt += 1
            added += 1
        for n in notes:
            print("read  " + n)
    gone = [r["id"] for r in rows if r["source"] in names and r["key"] not in fresh]
    save(p, rows)
    print(f"ledger {p}: {added} new rows, {len(rows)} in total")
    if gone:
        print(f"note  {len(gone)} rows are no longer in the source (kept, check them): {', '.join(gone[:30])}")
    if _ignored_by_git(p) is False:
        print("WARNING  Git does not ignore this ledger. If the source is confidential, add its folder to .git/info/exclude now")
    if added:
        print("next step: label every sheet FIX, CHECK, REFERENCE or DUPLICATE; close the last two as N/A with a note (set --sheet)")
    return 0


def _expand(ids, by_id):
    out = []
    for part in (i.strip() for i in ids.split(",")):
        m = re.fullmatch(r"R(\d+)-R(\d+)", part)
        if m:
            hit = [i for i in by_id if (n := re.fullmatch(r"R(\d+)", i)) and int(m.group(1)) <= int(n.group(1)) <= int(m.group(2))]
            if not hit:
                raise LedgerError(f"no rows in {part}")
            out += hit
        elif part:
            out.append(part)
    return out


def cmd_set(ledger, ids, status, evidence, note, area, bulk, sheet=""):
    rows = load(ledger)
    by_id = {r["id"]: r for r in rows}
    if bulk:
        try:
            updates = json.loads(_text(bulk))
        except (OSError, ValueError) as exc:
            raise LedgerError(f"cannot read {bulk}: {type(exc).__name__}")
        if not isinstance(updates, list) or not all(isinstance(u, dict) for u in updates):
            raise LedgerError("--from needs a JSON list of objects")
    else:
        chosen = _expand(ids, by_id)
        if sheet:
            hit = [r["id"] for r in rows if sheet in (r["source"], r["location"].split("!", 1)[0] if "!" in r["location"] else "")]
            if not hit:
                raise LedgerError(f"no sheet or source is called {sheet!r}")
            chosen = [i for i in chosen if i in hit] if chosen else hit
        if not chosen or not (status or area):
            raise LedgerError("give row ids or --sheet, and --status or --area; or use --from results.json")
        updates = [{"id": i, "status": status, "evidence": evidence, "note": note, "area": area} for i in chosen]
    roots, errors, done = [Path(ledger).resolve().parent], [], 0
    for u in updates:
        rid, st = str(u.get("id", "")), str(u.get("status", "")).strip().upper()
        ev, nt, ar = (str(u.get(k) or "").strip() for k in ("evidence", "note", "area"))
        if rid not in by_id:
            errors.append(f"{rid or '(no id)'}: not in the ledger")
        elif not st and ar:
            by_id[rid].update(area=ar, note=nt or by_id[rid]["note"])
            done += 1
        elif st not in STATUSES:
            errors.append(f"{rid}: status must be one of {', '.join(STATUSES)}")
        elif st == "PASS" and not check_evidence(ev, roots)[0]:
            errors.append(f"{rid}: PASS refused: {check_evidence(ev, roots)[2]}")
        elif st not in ("PASS", "OPEN") and not (nt or ev):
            errors.append(f"{rid}: {st} needs a --note that says why")
        else:
            r = by_id[rid]
            r.update(status=st, evidence=ev, note=nt or r["note"], area=ar or r["area"], updated=time.strftime("%Y-%m-%d %H:%M"))
            done += 1
    if done:
        save(ledger, rows)
    print(f"updated {done} rows")
    for e in errors:
        print("REFUSED  " + e)
    return 2 if errors else 0


def _unproven(rows):
    """PASS rows that prove nothing: no evidence, or one web address for many rows."""
    done = [r for r in rows if r["status"] == "PASS"]
    same = {}
    for r in done:
        same.setdefault(r["evidence"].strip(), []).append(r["id"])
    vague = re.compile(r"https?://|git (?:status|log|diff)\b|(?:ls|dir|cat|echo)\b", re.I)
    # one command cannot prove dozens of different points either
    weak = {i for text, ids in same.items() if not text or len(ids) > (MAX_SAME_URL if vague.match(text) else 2 * MAX_SAME_URL) for i in ids}
    return weak | {r["id"] for r in rows if r["status"] == "N/A" and not r["note"].strip() and not r["evidence"].strip()}


def summary(rows):
    unproven = _unproven(rows)
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in STATUSES}
    unknown = [r["id"] for r in rows if r["status"] not in STATUSES]
    nums = [int(m.group(1)) for r in rows if (m := re.fullmatch(r"R(\d+)", r["id"]))]
    last = max([*nums, *(int(r["last_id"]) for r in rows if str(r.get("last_id", "")).isdigit())], default=0)
    lost = sorted(set(range(1, last + 1)) - set(nums))  # ids are never reused, so a hole is a deleted row
    groups = {}
    for r in rows:
        g = r["source"] + (" / " + r["location"].split("!", 1)[0] if "!" in r["location"] else "")
        a = groups.setdefault(g, [0, 0])
        a[1] += 1
        a[0] += r["status"] in CLOSED and r["id"] not in unproven
    left = [r["id"] for r in rows if r["status"] not in CLOSED or r["id"] in unproven]
    code = (1 if lost else 0) if not left else (1 if counts["OPEN"] or counts["FAIL"] or unknown or unproven else 2)
    return {"rows": len(rows), "counts": counts, "sources": {g: {"closed": a, "total": b} for g, (a, b) in groups.items()},
            "not_closed": left, "unproven": sorted(unproven), "deleted": [f"R{n:04d}" for n in lost], "complete": code == 0, "exit_code": code}


def cmd_status(ledger, as_json):
    s = summary(load(ledger))
    if s["rows"] == 0:
        raise LedgerError("the ledger is empty")
    if as_json:
        print(json.dumps(s, indent=1, ensure_ascii=False))
        return s["exit_code"]
    print(" | ".join(f"{k} {v}" for k, v in s["counts"].items() if v) + f"   (rows {s['rows']})")
    for g, c in s["sources"].items():
        print(f"  {c['closed']}/{c['total']} closed  {g}")
    if s["unproven"]:
        print(f"UNPROVEN: {len(s['unproven'])} closed rows prove nothing: PASS without evidence, one web address or 'git status' for many rows, or N/A without a note")
    if s["deleted"]:
        print(f"DELETED: {len(s['deleted'])} rows were removed from the file: {', '.join(s['deleted'][:20])}. Run init again")
    if s["complete"]:
        print("COMPLETE: every row is PASS or N/A")
    else:
        ids = s["not_closed"]
        print(f"NOT COMPLETE: {len(ids)} rows left: {', '.join(ids[:40])}{' ...' if len(ids) > 40 else ''}")
    return s["exit_code"]


def cmd_next(ledger, n):
    rows = load(ledger)
    unproven = _unproven(rows)
    left = [r for r in rows if r["status"] not in CLOSED or r["id"] in unproven]
    order = {"OPEN": 0, "FAIL": 1, "CAN'T VERIFY": 2, "BLOCKED": 3}
    left.sort(key=lambda r: order.get(r["status"], 0))
    for r in left[:max(1, n)]:
        extra = f"  [{r['note']}]" if r["note"] else ""
        print(f"{r['id']}  {r['status']}  {r['source']} {r['location']}{extra}\n    {r['requirement']}")
    print(f"{len(left)} rows left" if left else "nothing left: run status")
    return 0


def main(argv=None):
    for st in (sys.stdout, sys.stderr):
        if hasattr(st, "reconfigure"):
            st.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("ledger"); p.add_argument("sources", nargs="+")
    p = sub.add_parser("next"); p.add_argument("ledger"); p.add_argument("-n", type=int, default=10)
    p = sub.add_parser("status"); p.add_argument("ledger"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("set"); p.add_argument("ledger"); p.add_argument("ids", nargs="?", default="")
    p.add_argument("--status", default=""); p.add_argument("--evidence", default=""); p.add_argument("--note", default="")
    p.add_argument("--sheet", default="", help="all rows of this sheet or source file")
    p.add_argument("--area", default="", help="who acts on it, e.g. CODE, CONTENT, INFRA, OWNER"); p.add_argument("--from", dest="bulk", default="")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "init":
            with _lock(a.ledger):
                return cmd_init(a.ledger, a.sources)
        if a.cmd == "next":
            return cmd_next(a.ledger, a.n)
        if a.cmd == "status":
            return cmd_status(a.ledger, a.json)
        with _lock(a.ledger):
            return cmd_set(a.ledger, a.ids, a.status, a.evidence, a.note, a.area, a.bulk, a.sheet)
    except LedgerError as exc:
        print(f"ERROR: {exc}")
        return 2
    except (ET.ParseError, OSError, ValueError, LookupError, csv.Error, zipfile.BadZipFile, zlib.error, EOFError, RuntimeError) as exc:
        print(f"ERROR: the file could not be read ({type(exc).__name__}: {exc})")
        return 2


if __name__ == "__main__":
    sys.exit(main())
