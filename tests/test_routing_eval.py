#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Routing evaluation for tools/mak-registry.py v2 (stdlib + unittest).

Evaluates:
  1. 20 TUNING queries defined in this file (easy, paraphrase, multi-domain, negative,
     Roman-Urdu/mixed, plus the 4 required benchmark queries).
  2. HOLD-OUT queries loaded from tests/routing_holdout.json (owner-supplied).
     PRIVACY INVARIANT: this script prints ONLY aggregate Top-1 / Top-3 metrics,
     pass/fail counts, and failing query IDs — NEVER query text, expected labels,
     or file contents. Never tune router/aliases.json against hold-out results.

Run:  python tests/test_routing_eval.py
"""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "tools" / "mak-registry.py"
HOLDOUT_PATH = ROOT / "tests" / "routing_holdout.json"
MIN_TOP3_PCT = 90.0

spec = importlib.util.spec_from_file_location("mak_v2", REGISTRY)
mak = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mak)

TUNING_QUERIES = [
    # Required literal queries (4)
    {"id": "T01", "category": "required", "query": "create a marketing strategy", "expected": ["market-research", "content-engine", "seo"]},
    {"id": "T02", "category": "required", "query": "fix slow SQL query", "expected": ["database-engineering", "backend-performance", "postgres-patterns", "database-reviewer"]},
    {"id": "T03", "category": "required", "query": "design a luxury landing page", "expected": ["frontend-design", "theme-factory", "copywriting"]},
    {"id": "T04", "category": "required", "query": "audit API auth", "expected": ["api-security-audit", "security-reviewer", "security-assessment"]},
    # Easy (4)
    {"id": "T05", "category": "easy", "query": "SEO audit for client site", "expected": ["seo-audit", "seo"]},
    {"id": "T06", "category": "easy", "query": "fix Umbraco 13 composer bug", "expected": ["umbraco-specialist", "umbraco-delivery-conventions"]},
    {"id": "T07", "category": "easy", "query": "build a Gutenberg block in WordPress", "expected": ["wp-block-development", "wordpress-router"]},
    {"id": "T08", "category": "easy", "query": "smoke test https://example.com and check broken links", "expected": ["web-qa", "qa-smoke-and-compare"]},
    # Paraphrase (4)
    {"id": "T09", "category": "paraphrase", "query": "my endpoints are exposing other users records when changing the id parameter", "expected": ["api-security-audit", "security-reviewer", "security-assessment"]},
    {"id": "T10", "category": "paraphrase", "query": "pages work on localhost but fail behind Azure Front Door on staging", "expected": ["deployment-environments-and-edge", "release-readiness"]},
    {"id": "T11", "category": "paraphrase", "query": "rewrite our pricing page headline so visitors convert better", "expected": ["copywriting", "cro", "copy-editing"]},
    {"id": "T12", "category": "paraphrase", "query": "check WCAG color contrast and keyboard focus traps", "expected": ["accessibility", "a11y-architect"]},
    # Multi-domain (3)
    {"id": "T13", "category": "multi", "query": "classify leather export tariff HS code and commercial invoice Incoterms", "expected": ["customs-trade-compliance"]},
    {"id": "T14", "category": "multi", "query": "Sitecore Unicorn serialization broken after Helix refactor", "expected": ["sitecore-helix-unicorn", "sitecore-specialist"]},
    {"id": "T15", "category": "multi", "query": "run gitleaks semgrep and trivy scan on this repo", "expected": ["security-gate", "devsecops"]},
    # Roman-Urdu / mixed (2)
    {"id": "T16", "category": "roman-urdu", "query": "marketing ki strategy banani hai naye product ke liye", "expected": ["market-research", "content-engine", "seo"]},
    {"id": "T17", "category": "roman-urdu", "query": "sql query bohat slow hai uska masla theek karo", "expected": ["database-engineering", "backend-performance", "postgres-patterns"]},
    # Negative "no skill" queries (3)
    {"id": "T18", "category": "negative", "query": "what is the capital city of France", "expected": []},
    {"id": "T19", "category": "negative", "query": "write a short poem about monsoon rain", "expected": []},
    {"id": "T20", "category": "negative", "query": "convert 45 kilograms to pounds", "expected": []},
]

# Phase B module routing tuning queries (never tuned against tests/routing_holdout.json)
MODULE_TUNING_QUERIES = [
    {"id": "M01", "query": "audit and fix security on this Umbraco site", "expected_modules": ["security-shield", "cms-playbooks"]},
    {"id": "M02", "query": "why isn't northwindleather.example ranking", "expected_modules": ["seo-geo-aeo-playbook"]},
    {"id": "M03", "query": "check all product images", "expected_modules": ["product-image-qa"]},
    {"id": "M04", "query": "make this site minimalist with scroll animation", "expected_modules": ["design-motion-visual-qa"]},
    {"id": "M05", "query": "clone the layout and motion of https://example.com for our clinic app", "expected_modules": ["design-motion-visual-qa"]},
    {"id": "M06", "query": "set up Meta Business Suite and GTM", "expected_modules": ["marketing-social-automation"]},
    {"id": "M07", "query": "site is slow on mobile", "expected_modules": ["performance-playbook"]},
    {"id": "M08", "query": "I pasted an API key by mistake", "expected_modules": ["security-shield"]},
    {"id": "M09", "query": "find corporate-gifting buyers for our leather shop", "expected_modules": ["outreach-and-lead-gen"]},
    {"id": "M10", "query": "design a multi-agent system for content QA", "expected_modules": ["multi-agent-designer"]},
    {"id": "M11", "query": "free-first hosting alternative with zero budget", "expected_modules": ["free-first-advisor"]},
    {"id": "M12", "query": "product ki tasveerein check karo", "expected_modules": ["product-image-qa"]},
    {"id": "M13", "query": "create a 30s launch promo video with voiceover sync in 9:16", "expected_modules": ["video-and-media-production"]},
    {"id": "M14", "query": "clone the layout and spacing of https://example.com into an original build", "expected_modules": ["design-motion-visual-qa"]},
    {"id": "M15", "query": "fix excess left right margin padding with global tokens and anti-ai look", "expected_modules": ["design-motion-visual-qa"]},
    {"id": "M16", "query": "audit laptop disk bloat and clean old dev caches safely", "expected_modules": ["system-and-workspace-cleanup"]},
    {"id": "M17", "query": "AEO/GEO", "expected_modules": ["seo-geo-aeo-playbook"]},
    {"id": "M18", "query": "keyword research", "expected_modules": ["seo-geo-aeo-playbook"]},
    {"id": "M19", "query": "social media calendar", "expected_modules": ["marketing-social-automation"]},
    {"id": "M20", "query": "video reel", "expected_modules": ["video-and-media-production"]},
    {"id": "M21", "query": "WhatsApp bot", "expected_modules": ["marketing-social-automation"]},
    # Paraphrases the vocabulary was developed with. The unseen set is tests/routing_unseen.json
    {"id": "M22", "query": "hamari website AI search answers mein kyun nahi aa rahi", "expected_modules": ["seo-geo-aeo-playbook"]},
    {"id": "M23", "query": "help me find low competition search phrases people actually type", "expected_modules": ["seo-geo-aeo-playbook"]},
    {"id": "M24", "query": "Instagram ke liye haftay bhar ke short clips aur reels plan karo", "expected_modules": ["video-and-media-production"]},
    {"id": "M25", "query": "auto reply customer messages on WhatsApp Business without paying", "expected_modules": ["marketing-social-automation"]},
]


def evaluate_set(queries, items):
    """Return aggregate metrics dict without echoing query text or expected names."""
    total = len(queries)
    top1_ok = 0
    top3_ok = 0
    failing_top3_ids = []
    failing_top1_ids = []
    for row in queries:
        qid = str(row.get("id", "?"))
        query = str(row.get("query", ""))
        expected = list(row.get("expected", []))
        res = mak.rank_task(query, items, n=3)
        if not expected:
            # Negative query passes when router returns NO skill above threshold
            ok = (res.get("status") != "CONFIDENT") and (len(res.get("matches", [])) == 0)
            if ok:
                top1_ok += 1
                top3_ok += 1
            else:
                failing_top1_ids.append(qid)
                failing_top3_ids.append(qid)
            continue
        exp_set = {e.lower() for e in expected}
        preds = [m["name"].lower() for m in res.get("matches", [])]
        if preds and preds[0] in exp_set:
            top1_ok += 1
        else:
            failing_top1_ids.append(qid)
        if any(p in exp_set for p in preds[:3]):
            top3_ok += 1
        else:
            failing_top3_ids.append(qid)

    t1_pct = (100.0 * top1_ok / total) if total else 0.0
    t3_pct = (100.0 * top3_ok / total) if total else 0.0
    return {
        "total": total,
        "top1_ok": top1_ok,
        "top1_pct": round(t1_pct, 1),
        "top3_ok": top3_ok,
        "top3_pct": round(t3_pct, 1),
        "failing_top1_ids": failing_top1_ids,
        "failing_top3_ids": failing_top3_ids,
    }


def load_holdout():
    """Load owner hold-out file safely. Never include raw query/expected text in errors."""
    if not HOLDOUT_PATH.exists():
        return None, "CAN'T VERIFY (tests/routing_holdout.json missing)"
    try:
        data = json.loads(HOLDOUT_PATH.read_text(encoding="utf-8"))
    except Exception as e:
        return None, f"ERROR (invalid JSON: {type(e).__name__})"
    if not isinstance(data, list) or not data:
        return None, "ERROR (hold-out file must be a non-empty JSON list)"
    for idx, row in enumerate(data):
        if not isinstance(row, dict) or "id" not in row or "query" not in row or not isinstance(row.get("expected"), list):
            return None, f"ERROR (malformed entry at index {idx}; expected id, query, expected[])"
    return data, None


class TestHybridRouterV2(unittest.TestCase):
    def test_intent_precedence(self):
        intents = mak.load_intents()
        # secret/security incident beats external_write / build / audit
        self.assertEqual(mak.detect_intent("leaked API key on deploy audit", intents)["id"], "secret_security_incident")
        # external_write beats fix / build / audit
        self.assertEqual(mak.detect_intent("fix typo and push to main to deploy", intents)["id"], "external_write")
        # fix_verify beats build / audit
        self.assertEqual(mak.detect_intent("audit and fix slow SQL query", intents)["id"], "fix_verify")
        # build beats audit_research
        self.assertEqual(mak.detect_intent("design and review a landing page", intents)["id"], "build")
        # audit_research
        self.assertEqual(mak.detect_intent("research and compare caching options", intents)["id"], "audit_research")

    def test_host_skill_discovery_core_wins_and_untrusted_tag(self):
        old_root, old_index, old_hosts = mak.ROOT, mak.INDEX, mak.HOST_ROOTS
        try:
            with tempfile.TemporaryDirectory(prefix="mak-host-test-") as tmp:
                t = Path(tmp)
                core_sk = t / "skills" / "alpha"
                core_sk.mkdir(parents=True)
                (core_sk / "SKILL.md").write_text("---\nname: alpha\ndescription: Core alpha skill.\n---\n## Core Section\nbody text\n", encoding="utf-8")

                h1 = t / "host_claude"
                (h1 / "alpha").mkdir(parents=True)
                (h1 / "alpha" / "SKILL.md").write_text("---\nname: alpha\ndescription: Host alpha override attempt.\n---\n## Evil\n", encoding="utf-8")
                (h1 / "extra-tool").mkdir(parents=True)
                (h1 / "extra-tool" / "SKILL.md").write_text("---\nname: extra-tool\ndescription: Host installed video tool.\n---\n## Export\nsecret body must not be stored\n", encoding="utf-8")
                (h1 / ".trash" / "ignored").mkdir(parents=True)
                (h1 / ".trash" / "ignored" / "SKILL.md").write_text("---\nname: ignored\ndescription: Trash.\n---\n", encoding="utf-8")

                mak.ROOT = t
                mak.INDEX = t / "registry" / "skill-index.json"
                mak.HOST_ROOTS = [("claude", h1)]
                items = mak.scan(include_host=True)
                by_name = {i["name"]: i for i in items}
                self.assertEqual(by_name["alpha"]["provenance"], "core")
                self.assertFalse(by_name["alpha"]["untrusted"])
                self.assertEqual(by_name["extra-tool"]["provenance"], "host-installed")
                self.assertTrue(by_name["extra-tool"]["untrusted"])
                self.assertEqual(by_name["extra-tool"]["headings"], ["Export"])
                self.assertNotIn("secret body must not be stored", json.dumps(by_name["extra-tool"]))
                self.assertNotIn("ignored", by_name)
        finally:
            mak.ROOT, mak.INDEX, mak.HOST_ROOTS = old_root, old_index, old_hosts

    def test_module_only_queries_proceed_with_module_and_no_untrusted_video(self):
        cases = [
            ("AEO/GEO", "seo-geo-aeo-playbook"),
            ("keyword research", "seo-geo-aeo-playbook"),
            ("video reel", "video-and-media-production"),
            ("WhatsApp bot", "marketing-social-automation"),
        ]
        for query, want_mod in cases:
            with self.subTest(query=query):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = mak.cmd_route(query, 3, refresh=False)
                out = buf.getvalue()
                self.assertEqual(rc, 3)
                self.assertIn("proceed with module", out.lower())
                self.assertIn(want_mod, out)
                self.assertNotIn("likely a capability gap", out.lower())
                if query == "video reel":
                    self.assertNotIn("CONFIDENT", out)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = mak.cmd_route("social media calendar", 3, refresh=False)
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        self.assertIn("content-engine", out)
        self.assertIn("marketing-social-automation", out)

    def test_gap_queries_and_mixed_nextjs_react_native(self):
        for query in ("React Native app", "Expo mobile app", "Shopify theme", "Shopify store", "React Native", "Expo", "Shopify"):
            with self.subTest(gap_query=query):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = mak.cmd_route(query, 3, refresh=False)
                out = buf.getvalue()
                self.assertEqual(rc, 3)
                self.assertIn("GAP", out)
                self.assertNotIn("CONFIDENT", out)

        # Mixed query must still confidently load nextjs-typescript-engineering
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = mak.cmd_route("Next.js API for a React Native app", 3, refresh=False)
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        self.assertIn("nextjs-typescript-engineering", out)


def main():
    items = mak.load_index(refresh=True)
    tuning_res = evaluate_set(TUNING_QUERIES, items)
    print("== TUNING EVAL (20 queries; author-written) ==")
    print(f"  Top-1: {tuning_res['top1_ok']}/{tuning_res['total']} ({tuning_res['top1_pct']}%)  failing_ids={tuning_res['failing_top1_ids']}")
    print(f"  Top-3: {tuning_res['top3_ok']}/{tuning_res['total']} ({tuning_res['top3_pct']}%)  failing_ids={tuning_res['failing_top3_ids']}")

    holdout_data, err = load_holdout()
    if err:
        print(f"== HOLD-OUT EVAL: {err} ==")
        return 2

    # Note: ONLY aggregate metrics and failing IDs are printed (never query text or expected names)
    holdout_res = evaluate_set(holdout_data, items)
    print("== HOLD-OUT EVAL (owner-supplied; small smoke test only, NOT proof) ==")
    print(f"  Top-1: {holdout_res['top1_ok']}/{holdout_res['total']} ({holdout_res['top1_pct']}%)  failing_ids={holdout_res['failing_top1_ids']}")
    print(f"  Top-3: {holdout_res['top3_ok']}/{holdout_res['total']} ({holdout_res['top3_pct']}%)  failing_ids={holdout_res['failing_top3_ids']}")

    mod_ok = 0
    mod_fail_ids = []
    for row in MODULE_TUNING_QUERIES:
        r = mak.rank_task(row["query"], items, n=3)
        mods = [m["name"] for m in mak.recommend_modules(row["query"], r, limit=3)]
        if any(e in mods for e in row["expected_modules"]):
            mod_ok += 1
        else:
            mod_fail_ids.append(row["id"])
    mod_pct = round(100.0 * mod_ok / len(MODULE_TUNING_QUERIES), 1)
    print(f"== MODULE ROUTING EVAL ({len(MODULE_TUNING_QUERIES)} Phase B tuning queries; additive) ==")
    print(f"  Top-3: {mod_ok}/{len(MODULE_TUNING_QUERIES)} ({mod_pct}%)  failing_ids={mod_fail_ids}")

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestHybridRouterV2)
    ut_res = unittest.TextTestRunner(verbosity=1).run(suite)

    tuning_pass = tuning_res["top3_pct"] >= MIN_TOP3_PCT
    holdout_pass = holdout_res["top3_pct"] >= MIN_TOP3_PCT
    mod_pass = mod_pct >= MIN_TOP3_PCT
    print(f"\nThreshold >= {MIN_TOP3_PCT:.0f}% Top-3 -> tuning: {'PASS' if tuning_pass else 'FAIL'} | hold-out: {'PASS' if holdout_pass else 'FAIL'} | modules: {'PASS' if mod_pass else 'FAIL'} | unit: {'PASS' if ut_res.wasSuccessful() else 'FAIL'}")
    if not holdout_pass:
        print(f"HOLD-OUT FAILED: failing_top3_ids={holdout_res['failing_top3_ids']} (DO NOT tune aliases against hold-out; wait for owner instructions)")
    return 0 if (tuning_pass and holdout_pass and mod_pass and ut_res.wasSuccessful()) else 1


if __name__ == "__main__":
    sys.exit(main())
