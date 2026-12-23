#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak-seo-crawl: optional Python Playwright same-origin SEO crawler for MY sites only.

Requires explicit --authorized confirmation and isolated optional venv (playwright).
Checks status, redirects, title, H1, meta description, canonical, img alt, JSON-LD schema,
internal links, duplicate titles/descriptions/canonicals, robots.txt, and sitemap.xml.
Stops on CAPTCHA/anti-bot gates (never bypasses). Missing deps, timeouts, or crawl errors
return ERROR / CAN'T VERIFY (exit 2) — never a clean PASS.

Exit codes: 0 = PASS, 1 = ISSUES_FOUND, 2 = ERROR / CAN'T VERIFY.
"""
import argparse
import ipaddress
import json
import re
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, deque
from pathlib import Path

CAPTCHA_MARKERS = (
    "verify you are human", "captcha", "cf-turnstile", "checking your browser",
    "recaptcha", "hcaptcha", "attention required! | cloudflare",
)
XML_ENTITY_RE = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.I)
MAX_REDIRECTS = 5


def _load_playwright():
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
        return sync_playwright, None
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


def _norm_url(url):
    p = urllib.parse.urlsplit(url)
    path = p.path or "/"
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), path, p.query, ""))


def _is_blocked_ip(host, allow_localhost=False):
    h = (host or "").strip().strip("[]").lower()
    if not h:
        return True
    try:
        ip_list = [ipaddress.ip_address(h)]
    except ValueError:
        try:
            infos = socket.getaddrinfo(h, None)
            ip_list = [ipaddress.ip_address(info[4][0]) for info in infos]
        except OSError:
            return True
    if not ip_list:
        return True
    for ip in ip_list:
        if allow_localhost and ip.is_loopback:
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
            return True
    return False


def _validate_start_url(raw_url, allow_localhost=False):
    p = urllib.parse.urlsplit((raw_url or "").strip())
    if p.scheme.lower() not in ("http", "https") or not p.netloc:
        return None, "start URL must be an absolute http:// or https:// URL"
    if p.username or p.password:
        return None, "credentials in URL are forbidden"
    if _is_blocked_ip(p.hostname, allow_localhost=allow_localhost):
        return None, f"target host did not resolve, or resolves to a blocked/private/metadata IP ({p.hostname})"
    return _norm_url(raw_url), None


def _parse_sitemap_xml(raw_xml):
    if XML_ENTITY_RE.search(raw_xml or ""):
        raise ValueError("DOCTYPE/ENTITY declarations are rejected in sitemap XML")
    root = ET.fromstring(raw_xml)
    return sum(1 for el in root.iter() if el.tag.endswith("loc"))


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _fetch_text_same_origin(url, expected_scheme, expected_netloc, timeout_s=10, allow_localhost=False):
    opener = urllib.request.build_opener(_NoRedirectHandler())
    cur = url
    for _ in range(MAX_REDIRECTS + 1):
        p = urllib.parse.urlsplit(cur)
        if p.scheme.lower() != expected_scheme or p.netloc.lower() != expected_netloc or p.username or p.password:
            return 0, cur, "", f"blocked off-origin/scheme redirect: {cur}"
        if _is_blocked_ip(p.hostname, allow_localhost=allow_localhost):
            return 0, cur, "", f"blocked private/metadata IP: {p.hostname}"
        req = urllib.request.Request(cur, headers={"User-Agent": "mak-seo-crawl/1.0 (owner-authorized audit)"})
        try:
            with opener.open(req, timeout=timeout_s) as resp:
                raw = resp.read(2 * 1024 * 1024)
                return resp.getcode(), cur, raw.decode("utf-8", errors="replace"), None
        except urllib.error.HTTPError as he:
            if he.code in (301, 302, 303, 307, 308):
                loc = he.headers.get("Location", "")
                if not loc:
                    return he.code, cur, "", f"redirect missing Location ({he.code})"
                cur = urllib.parse.urljoin(cur, loc)
                continue
            return he.code, cur, "", f"HTTPError {he.code}"
        except Exception as exc:
            return 0, cur, "", f"{type(exc).__name__}: {exc}"
    return 0, cur, "", "too many redirects"


def _check_robots_and_sitemap(origin, expected_scheme, expected_netloc, timeout_s=10, allow_localhost=False):
    out = {"robots_url": f"{origin}/robots.txt", "sitemap_urls": [], "errors": []}
    code, _, body, err = _fetch_text_same_origin(out["robots_url"], expected_scheme, expected_netloc, timeout_s=timeout_s, allow_localhost=allow_localhost)
    out["robots_status"] = code
    if err and code == 0:
        out["errors"].append(f"robots.txt fetch failed: {err}")
    elif code == 200:
        for line in body.splitlines():
            if line.lower().startswith("sitemap:"):
                out["sitemap_urls"].append(line.split(":", 1)[1].strip())
    sm_candidates = out["sitemap_urls"] or [f"{origin}/sitemap.xml"]
    sm_checks = []
    for sm in sm_candidates[:5]:
        sm_p = urllib.parse.urlsplit(sm)
        if sm_p.scheme.lower() != expected_scheme or sm_p.netloc.lower() != expected_netloc:
            msg = f"off-origin/scheme sitemap rejected: {sm}"
            sm_checks.append({"url": sm, "status": 0, "error": msg})
            out["errors"].append(msg)
            continue
        sc, _, sbody, serr = _fetch_text_same_origin(sm, expected_scheme, expected_netloc, timeout_s=timeout_s, allow_localhost=allow_localhost)
        entry = {"url": sm, "status": sc, "url_count": 0, "error": serr}
        if sc == 200 and sbody:
            try:
                entry["url_count"] = _parse_sitemap_xml(sbody)
                entry["error"] = None
            except Exception as pe:
                entry["error"] = f"invalid/unsafe XML: {pe}"
                out["errors"].append(f"sitemap invalid/unsafe XML: {sm}")
        elif sc != 200:
            out["errors"].append(f"sitemap HTTP {sc}: {sm}")
        sm_checks.append(entry)
    out["sitemaps"] = sm_checks
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", help="starting http(s) URL of your authorized site")
    ap.add_argument("--authorized", action="store_true", help="confirm you own or have written authorization to crawl this site")
    ap.add_argument("--allow-localhost", action="store_true", help="permit loopback targets for local dev/staging tests only")
    ap.add_argument("--max-pages", type=int, default=25)
    ap.add_argument("--timeout-ms", type=int, default=15000)
    ap.add_argument("--out", default="", help="optional JSON report output path")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    if not a.authorized:
        msg = {"tool": "mak-seo-crawl", "status": "ERROR", "errors": ["missing --authorized flag (only crawl owner-authorized sites)"]}
        print(json.dumps(msg, indent=2) if a.json else f"mak-seo-crawl: ERROR - {msg['errors'][0]}")
        return 2
    start_url, uerr = _validate_start_url(a.url, allow_localhost=a.allow_localhost)
    if uerr:
        msg = {"tool": "mak-seo-crawl", "status": "ERROR", "errors": [uerr]}
        print(json.dumps(msg, indent=2) if a.json else f"mak-seo-crawl: ERROR - {uerr}")
        return 2
    if a.max_pages < 1 or a.max_pages > 200:
        msg = {"tool": "mak-seo-crawl", "status": "ERROR", "errors": ["--max-pages must be 1..200"]}
        print(json.dumps(msg, indent=2) if a.json else f"mak-seo-crawl: ERROR - {msg['errors'][0]}")
        return 2

    sync_playwright, dep_err = _load_playwright()
    if dep_err:
        msg = {
            "tool": "mak-seo-crawl",
            "status": "CAN'T VERIFY",
            "errors": [f"optional dependency missing ({dep_err}). Install manually in an isolated venv from tools/optional/requirements-optional.txt."],
        }
        print(json.dumps(msg, indent=2) if a.json else f"mak-seo-crawl: CAN'T VERIFY - {msg['errors'][0]}")
        return 2

    sp = urllib.parse.urlsplit(start_url)
    expected_scheme, expected_netloc = sp.scheme.lower(), sp.netloc.lower()
    origin = f"{expected_scheme}://{expected_netloc}"
    robots_info = _check_robots_and_sitemap(origin, expected_scheme, expected_netloc, timeout_s=max(5, a.timeout_ms // 1000), allow_localhost=a.allow_localhost)

    pages, errors = [], list(robots_info["errors"])
    seen, queue = set(), deque([start_url])
    internal_edges = []
    captcha_hit = False

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            context = browser.new_context(user_agent="mak-seo-crawl/1.0 (owner-authorized audit)")

            def _route_guard(route):
                rp = urllib.parse.urlsplit(route.request.url)
                if rp.scheme.lower() not in ("http", "https") or rp.username or rp.password:
                    route.abort()
                    return
                if _is_blocked_ip(rp.hostname, allow_localhost=a.allow_localhost):
                    route.abort()
                    return
                if route.request.is_navigation_request() and (rp.scheme.lower() != expected_scheme or rp.netloc.lower() != expected_netloc):
                    route.abort()
                    return
                route.continue_()

            context.route("**/*", _route_guard)
            page = context.new_page()
            try:
                while queue and len(pages) < a.max_pages:
                    cur = queue.popleft()
                    if cur in seen:
                        continue
                    seen.add(cur)
                    try:
                        resp = page.goto(cur, wait_until="domcontentloaded", timeout=a.timeout_ms)
                    except BaseException as exc:
                        errors.append(f"navigation failed for {cur}: {type(exc).__name__}")
                        continue
                    if resp is None:
                        errors.append(f"no HTTP response for {cur}")
                        continue
                    # Redirect chain
                    chain = []
                    r = resp.request
                    while r is not None:
                        chain.append(r.url)
                        r = r.redirected_from
                    chain.reverse()
                    status_code = resp.status
                    final_url = _norm_url(page.url)
                    fp_u = urllib.parse.urlsplit(final_url)
                    if fp_u.scheme.lower() != expected_scheme or fp_u.netloc.lower() != expected_netloc:
                        errors.append(f"off-origin/scheme redirect blocked: {cur} -> {final_url}")
                        continue
                    data = page.evaluate("""() => {
                        const title = (document.title || '').trim();
                        const descEl = document.querySelector('meta[name="description"]');
                        const canEl = document.querySelector('link[rel="canonical"]');
                        const h1s = Array.from(document.querySelectorAll('h1')).map(e => (e.innerText || '').trim());
                        const imgs = Array.from(document.querySelectorAll('img')).map(e => ({src: e.getAttribute('src') || '', alt: e.getAttribute('alt')}));
                        const ld = Array.from(document.querySelectorAll('script[type="application/ld+json"]')).map(e => e.textContent || '');
                        const links = Array.from(document.querySelectorAll('a[href]')).map(e => e.href).filter(Boolean);
                        const iframeSrcs = Array.from(document.querySelectorAll('iframe[src]')).map(e => (e.getAttribute('src') || '').toLowerCase()).join(' ');
                        const bodySample = (document.body ? document.body.innerText : '').slice(0, 4000).toLowerCase();
                        return {title, description: descEl ? (descEl.getAttribute('content') || '').trim() : '', canonical: canEl ? (canEl.getAttribute('href') || '').trim() : '', h1s, imgs, ld, links, iframeSrcs, bodySample};
                    }""")
                    if any(mk in (data["title"].lower() + " " + data["iframeSrcs"] + " " + data["bodySample"]) for mk in CAPTCHA_MARKERS):
                        errors.append(f"CAPTCHA/anti-bot gate detected at {cur}; stopping without bypass (CAN'T VERIFY)")
                        captcha_hit = True
                        break
                    ld_errors = 0
                    for raw_ld in data["ld"]:
                        try:
                            json.loads(raw_ld)
                        except Exception:
                            ld_errors += 1
                    missing_alt = sum(1 for im in data["imgs"] if im["alt"] is None or im["alt"].strip() == "")
                    rec = {
                        "url": cur,
                        "final_url": final_url,
                        "status": status_code,
                        "redirect_chain": chain if len(chain) > 1 else [],
                        "title": data["title"],
                        "h1_count": len(data["h1s"]),
                        "h1_first": data["h1s"][0][:120] if data["h1s"] else "",
                        "meta_description": data["description"],
                        "canonical": data["canonical"],
                        "images_total": len(data["imgs"]),
                        "images_missing_alt": missing_alt,
                        "jsonld_blocks": len(data["ld"]),
                        "jsonld_invalid": ld_errors,
                    }
                    pages.append(rec)
                    for lk in data["links"]:
                        lp = urllib.parse.urlsplit(lk)
                        if lp.scheme.lower() == expected_scheme and lp.netloc.lower() == expected_netloc:
                            nlk = _norm_url(lk)
                            internal_edges.append((cur, nlk))
                            if nlk not in seen and len(seen) + len(queue) < a.max_pages * 3:
                                queue.append(nlk)
            finally:
                browser.close()
    except BaseException as exc:
        errors.append(f"browser runtime error: {type(exc).__name__}: {exc}")

    title_counts = Counter(p["title"] for p in pages if p["title"])
    desc_counts = Counter(p["meta_description"] for p in pages if p["meta_description"])
    can_counts = Counter(p["canonical"] for p in pages if p["canonical"])
    status_by_url = {p["url"]: p["status"] for p in pages}
    broken_internal = []
    seen_bi = set()
    for src, dst in internal_edges:
        if dst in status_by_url and status_by_url[dst] >= 400 and (src, dst) not in seen_bi:
            seen_bi.add((src, dst))
            broken_internal.append({"from": src, "to": dst, "status": status_by_url[dst]})

    issues = {
        "pages_error_status": [p["url"] for p in pages if p["status"] >= 400],
        "missing_title": [p["url"] for p in pages if not p["title"]],
        "missing_or_multi_h1": [p["url"] for p in pages if p["h1_count"] != 1],
        "missing_meta_description": [p["url"] for p in pages if not p["meta_description"]],
        "missing_canonical": [p["url"] for p in pages if not p["canonical"]],
        "pages_with_missing_alt": [p["url"] for p in pages if p["images_missing_alt"] > 0],
        "invalid_jsonld": [p["url"] for p in pages if p["jsonld_invalid"] > 0],
        "duplicate_titles": {k: v for k, v in title_counts.items() if v > 1},
        "duplicate_descriptions": {k: v for k, v in desc_counts.items() if v > 1},
        "duplicate_canonicals": {k: v for k, v in can_counts.items() if v > 1},
        "broken_internal_links": broken_internal,
    }
    has_issues = any(bool(v) for v in issues.values())
    status = "CAN'T VERIFY" if captcha_hit else ("ERROR" if errors else ("ISSUES_FOUND" if has_issues else "PASS"))
    rep = {
        "tool": "mak-seo-crawl",
        "status": status,
        "start_url": start_url,
        "pages_crawled": len(pages),
        "robots_and_sitemap": robots_info,
        "issues": issues,
        "errors": errors,
        "pages": pages,
    }
    if a.out:
        outp = Path(a.out)
        try:
            if outp.is_symlink():
                raise RuntimeError(f"refusing to overwrite symlink output: {outp}")
            outp.parent.mkdir(parents=True, exist_ok=True)
            outp.write_text(json.dumps(rep, indent=2), encoding="utf-8")
        except BaseException as exc:
            rep["errors"].append(f"output write failed: {type(exc).__name__}: {exc}")
            rep["status"] = "ERROR"
            status = "ERROR"
    if a.json:
        print(json.dumps(rep, indent=2))
    else:
        print(f"mak-seo-crawl: {status} (pages={len(pages)}, errors={len(errors)}, broken_links={len(broken_internal)})")
        for e in errors:
            print(f"  ERROR: {e}")
    return 2 if status in ("ERROR", "CAN'T VERIFY") else (1 if status == "ISSUES_FOUND" else 0)


if __name__ == "__main__":
    sys.exit(main())
