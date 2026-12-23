#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""skill-telemetry: privacy-safe JSONL usage logger & reporter (never stores raw queries).

Writes to gitignored logs/skill-telemetry.jsonl:
  {"timestamp", "skill_name", "query_hash", "outcome", "duration_ms"}

CLI (reads query from stdin to keep shell history, process list, and audit logs clean):
  echo "sample task" | python tools/skill-telemetry.py --log --skill my-skill --query-stdin --outcome ok --duration-ms 42
  python tools/skill-telemetry.py --log --skill my-skill --query-hash <64-hex-sha256> --outcome ok
  python tools/skill-telemetry.py --report [--json]
"""
import argparse
import hashlib
import hmac
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VALID_OUTCOMES = {"ok", "fail", "timeout", "skip", "cant_verify", "error"}
SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,80}$")
SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
MAX_LOG_BYTES = 50 * 1024 * 1024


def log_path():
    env_p = os.environ.get("AI_PLATFORM_TELEMETRY_LOG")
    if env_p:
        return Path(env_p)
    return Path(os.environ.get("AI_PLATFORM_ROOT", str(ROOT))) / "logs" / "skill-telemetry.jsonl"


def hash_query(raw_query):
    msg = (raw_query or "").strip().lower().encode("utf-8")
    salt = os.environ.get("AI_PLATFORM_TELEMETRY_SALT", "")
    if salt:
        return hmac.new(salt.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return hashlib.sha256(msg).hexdigest()


def record_event(skill_name, raw_query="", query_hash="", outcome="ok", duration_ms=0, target_log=None):
    """Append one privacy-safe JSONL telemetry record. Never persists raw query text."""
    out = (outcome or "ok").lower().strip()
    if out not in VALID_OUTCOMES:
        raise ValueError(f"invalid outcome '{outcome}' (allowed: {sorted(VALID_OUTCOMES)})")
    sn = (skill_name or "").strip()
    if not sn or not SKILL_NAME_RE.match(sn):
        raise ValueError("invalid skill_name (lowercase alphanumeric, '-', '_', '.')")
    if query_hash:
        qhl = query_hash.strip().lower()
        if not SHA256_HEX_RE.match(qhl):
            raise ValueError("query_hash must be a 64-char lowercase hex SHA-256 digest")
        qh = qhl
    else:
        qh = hash_query(raw_query)
    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "skill_name": sn,
        "query_hash": qh,
        "outcome": out,
        "duration_ms": int(max(0, duration_ms)),
    }
    lp = Path(target_log) if target_log else log_path()
    lp.parent.mkdir(parents=True, exist_ok=True)
    with open(lp, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def build_report(target_log=None, index_path=None):
    lp = Path(target_log) if target_log else log_path()
    ip = Path(index_path) if index_path else (ROOT / "registry" / "skill-index.json")
    indexed_skills = set()
    errors = []
    if ip.exists():
        try:
            idx = json.loads(ip.read_text(encoding="utf-8"))
            indexed_skills = {i["name"] for i in idx.get("items", []) if i.get("kind") in ("skill", "workflow") and i.get("name")}
        except Exception as e:
            errors.append(f"index load error: {type(e).__name__}")

    if not lp.exists():
        return {
            "status": "ERROR" if errors else "NO_DATA",
            "total_events": 0,
            "top_used": [],
            "dead_skills": sorted(indexed_skills),
            "high_failure": [],
            "errors": errors,
        }
    if lp.stat().st_size > MAX_LOG_BYTES:
        return {
            "status": "ERROR",
            "total_events": 0,
            "top_used": [],
            "dead_skills": sorted(indexed_skills),
            "high_failure": [],
            "errors": errors + [f"telemetry log exceeds {MAX_LOG_BYTES} bytes"],
        }

    total = Counter()
    fails = Counter()
    durations = defaultdict(list)
    n_events = 0
    for lineno, line in enumerate(lp.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
            name = rec["skill_name"]
            out = rec.get("outcome", "ok")
            total[name] += 1
            if out in ("fail", "timeout", "error"):
                fails[name] += 1
            if isinstance(rec.get("duration_ms"), (int, float)):
                durations[name].append(rec["duration_ms"])
            n_events += 1
        except Exception as e:
            errors.append(f"line {lineno}: {type(e).__name__}")

    top_used = [
        {"skill_name": n, "count": c, "avg_ms": round(sum(durations[n]) / len(durations[n]), 1) if durations[n] else 0.0}
        for n, c in total.most_common(15)
    ]
    dead_skills = sorted(indexed_skills - set(total.keys()))
    high_failure = []
    for n, c in total.items():
        fc = fails.get(n, 0)
        if fc > 0:
            rate = round(100.0 * fc / c, 1)
            high_failure.append({"skill_name": n, "failures": fc, "total": c, "failure_rate_pct": rate})
    high_failure.sort(key=lambda x: (-x["failure_rate_pct"], -x["failures"], x["skill_name"]))

    return {
        "status": "ERROR" if errors else "OK",
        "total_events": n_events,
        "top_used": top_used,
        "dead_skills": dead_skills,
        "high_failure": high_failure,
        "errors": errors,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--log", action="store_true")
    g.add_argument("--report", action="store_true")
    ap.add_argument("--skill", default="")
    ap.add_argument("--query-stdin", action="store_true", help="read raw query from stdin (avoids shell history / ps leaks)")
    ap.add_argument("--query-hash", default="", help="precomputed 64-char lowercase hex SHA-256 digest")
    ap.add_argument("--outcome", default="ok")
    ap.add_argument("--duration-ms", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    if a.log:
        try:
            raw_q = sys.stdin.read() if a.query_stdin else ""
            rec = record_event(a.skill, raw_query=raw_q, query_hash=a.query_hash, outcome=a.outcome, duration_ms=a.duration_ms)
            if a.json:
                print(json.dumps(rec))
            return 0
        except BaseException as e:
            sys.stderr.write(f"skill-telemetry error: {type(e).__name__}: {e}\n")
            return 2

    rep = build_report()
    if a.json:
        print(json.dumps(rep, indent=2))
    else:
        print(f"skill-telemetry report: status={rep['status']} total_events={rep['total_events']}")
        print(f"  top_used ({len(rep['top_used'])}): {rep['top_used'][:10]}")
        print(f"  dead_skills ({len(rep['dead_skills'])}): {rep['dead_skills'][:15]}")
        print(f"  high_failure ({len(rep['high_failure'])}): {rep['high_failure'][:10]}")
        for e in rep["errors"]:
            print(f"  ERROR: {e}")
    return 2 if rep["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
