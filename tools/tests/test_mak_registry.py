#!/usr/bin/env python3
"""Regression tests for tools/mak-registry.py (deterministic; no model involved).
Run: python tools/tests/test_mak_registry.py   (exit 0 only if every test passes; skips are counted and printed)"""
import contextlib, glob, importlib.util, io, json, os, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("mak", HERE / "mak-registry.py")
mak = importlib.util.module_from_spec(spec); spec.loader.exec_module(mak)
REAL_ROOT, REAL_INDEX = mak.ROOT, mak.INDEX
R = {"pass": 0, "fail": 0, "skip": 0}


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = mak.main(argv)
    return rc, buf.getvalue()


def route(task, n=3, extra=()):
    return run(["route", task, "-n", str(n), *extra])


def t(name, cond, detail=""):
    R["pass" if cond else "fail"] += 1
    print(("PASS " if cond else "FAIL ") + name)
    if not cond and detail: print("     " + detail[:400])


def skip(name, why):
    R["skip"] += 1; print(f"SKIP {name}: {why}")


def sandbox(files):
    d = Path(tempfile.mkdtemp(prefix="mak-test-"))
    for rel, text in files.items():
        p = d / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding="utf-8")
    mak.ROOT, mak.INDEX = d, d / "registry" / "skill-index.json"
    return d


def restore():
    mak.ROOT, mak.INDEX = REAL_ROOT, REAL_INDEX


SK = "---\nname: {n}\ndescription: {d}\n---\nbody\n"

# 1-3 Blender / Three.js / WebGL / generic 3D stay separate; aliases never cross technologies
terms = lambda s: {x for x, _ in mak.terms(s)}
t("alias: blender does not expand to three", "three" not in terms("blender") and "three.js" not in terms("blender"))
t("alias: generic 3d does not expand to three", terms("3d") == {"3d"})
t("alias: webgl stays webgl", terms("webgl") == {"webgl"})
t("alias: threejs -> three.js (same technology)", "three.js" in terms("threejs") and "threejs" in terms("threejs"))
for task in ("model a product in Blender", "build a WebGL scene", "three.js product viewer", "3D animation for a website", "leather bag 3D product render"):
    rc, out = route(task)
    t(f"no confident match for unsupported 3D task: {task}", rc == 3 and "NO MATCH" in out and "CONFIDENT" not in out, out)
d = sandbox({"skills/blender-modeling/SKILL.md": SK.format(n="blender-modeling", d="Blender modeling, materials and rendering."),
             "skills/threejs-scenes/SKILL.md": SK.format(n="threejs-scenes", d="Three.js and WebGL scenes for the web.")})
rc, out = route("model a product in Blender"); t("blender task routes to blender skill only", rc == 0 and "blender-modeling" in out and "threejs-scenes" not in out, out)
rc, out = route("three.js scene"); t("three.js task routes to three.js skill only", rc == 0 and "threejs-scenes" in out and "blender-modeling" not in out, out)
rc, out = route("webgl scene"); t("webgl task finds the WebGL skill, not blender", rc == 0 and "threejs-scenes" in out and "blender" not in out.split("body")[0].replace("threejs", ""), out)
restore()

# 4 .NET / C# aliases
rc, out = route("review my .NET architecture"); t(".NET routes to dotnet skills", rc == 0 and "dotnet" in out, out)
rc, out = route("C# async bug"); t("C# routes to csharp reviewer", rc == 0 and "csharp-reviewer" in out, out)
t("alias: net -> dotnet, c# -> csharp", "dotnet" in terms("net") and "csharp" in terms("c#"))

# 5-8 input handling, ambiguity, NO MATCH, limits
rc, out = route(""); t("empty task rejected (exit 2)", rc == 2 and "ERROR" in out, out)
rc, out = route("the and for"); t("filler-only task rejected (exit 2)", rc == 2, out)
rc, out = route("fix"); t("ambiguous one-word task is not recommended confidently", rc == 3 and "very short" in out and "CONFIDENT" not in out, out)
rc, out = route("analyze this dataset"); t("genuine NO MATCH (dataset analysis)", rc == 3 and "NO MATCH" in out, out)
for n in (0, -3, 21):
    rc, out = route("seo", n); t(f"invalid limit -n {n} rejected", rc == 2 and "between 1 and 20" in out, out)
rc, out = route("seo", 1); t("limit -n 1 returns exactly one result", rc == 0 and out.count("CONFIDENT") == 1, out)
rc, out = route("nextjs app router caching"); t("generic name hit 'router' is not confident evidence", "work-router" not in out and "wordpress-router" not in out, out)
rc, out = route("mak orchestrator"); t("mak never routes to itself", " mak " not in out, out)
rc, out = route("SEO audit"); t("scores are labelled estimates", "(estimate, chars/4)" in out, out)

# 9-10 freshness (sandbox only; real index is never modified here)
d = sandbox({"skills/alpha/SKILL.md": SK.format(n="alpha", d="Alpha widgets and gadgets for testing freshness.")})
mak.cmd_build(quiet=True)
rc, out = route("alpha widgets"); t("fresh index: no refresh message", rc == 0 and "STALE" not in out and "alpha" in out, out)
(d / "skills/beta").mkdir(); (d / "skills/beta/SKILL.md").write_text(SK.format(n="beta", d="Beta sprockets for testing freshness."), encoding="utf-8")
rc, out = route("beta sprockets", extra=["--no-refresh"]); t("added skill with --no-refresh: STALE warning, no silent stale routing", "STALE" in out and "WARNING" in out, out)
rc, out = route("beta sprockets"); t("added skill: index auto-refreshed and routable", "STALE" in out and "refreshed" in out and "beta" in out and rc == 0, out)
(d / "skills/alpha/SKILL.md").write_text(SK.format(n="alpha", d="Gamma turbines now."), encoding="utf-8")
rc, out = route("gamma turbines"); t("modified skill detected (~1) and refreshed", "~1 modified" in out and "alpha" in out, out)
(d / "skills/beta/SKILL.md").unlink(); (d / "skills/beta").rmdir()
rc, out = route("alpha turbines"); t("removed skill detected (-1)", "-1 removed" in out, out)
old = json.loads(mak.INDEX.read_text(encoding="utf-8")); [i.pop("sha256") for i in old["items"]]; old.pop("fingerprint")
mak.INDEX.write_text(json.dumps(old), encoding="utf-8")
rc, out = route("gamma turbines"); t("old-schema index (no hashes) is treated as stale, no crash", rc == 0 and "refreshed" in out, out)
restore()

# 11 frontmatter: actual formats from platform + installed skills
fmt = {"CRLF": "---\r\nname: x\r\ndescription: hello world\r\n---\r\nbody", "quoted": "---\nname: \"x\"\ndescription: 'quoted text'\n---\n",
       "folded": "---\nname: x\ndescription: >-\n  line one\n  line two\nmetadata:\n  author: me\n---\n", "block-literal": "---\nname: x\ndescription: |\n  a\n  b\n---\n"}
t("frontmatter: CRLF", mak.frontmatter(fmt["CRLF"])[0].get("description") == "hello world")
t("frontmatter: quoted", mak.frontmatter(fmt["quoted"])[0] == {"name": "x", "description": "quoted text"})
fm, _ = mak.frontmatter(fmt["folded"]); t("frontmatter: folded scalar + nested metadata ignored for description", fm["description"] == "line one line two")
t("frontmatter: block literal", mak.frontmatter(fmt["block-literal"])[0]["description"] == "a b")
t("frontmatter: missing detected", mak.frontmatter("no front matter")[1] == ["no frontmatter"])
t("frontmatter: flow collection in description flagged", "flow collection in description" in mak.frontmatter("---\nname: x\ndescription: [a, b]\n---\n")[1])
t("frontmatter: duplicate key flagged", "duplicate key name" in mak.frontmatter("---\nname: a\nname: b\n---\n")[1])
hostfiles = glob.glob(os.path.expandvars(r"%USERPROFILE%\.claude\skills\*\SKILL.md")) + glob.glob(os.path.expandvars(r"%USERPROFILE%\.gemini\config\skills\*\SKILL.md"))
if hostfiles:
    bad = [f for f in hostfiles if not (lambda fm: fm.get("name") and fm.get("description"))(mak.frontmatter(Path(f).read_text(encoding="utf-8", errors="replace"))[0])]
    t(f"all {len(hostfiles)} installed host skill files parse with name+description", not bad, str(bad[:3]))
else:
    skip("installed host skill formats", "no host skill folders found")
rc, out = run(["check"]); t("real platform: check has no frontmatter/name problems", rc == 0 and "FRONTMATTER" not in out, out[-300:])

# 12-13 duplicates + overlap (sandbox)
d = sandbox({"skills/dup/SKILL.md": SK.format(n="dup", d="One."), "references/x/skills/dup/SKILL.md": SK.format(n="dup", d="Two."),
             "skills/seo/SKILL.md": SK.format(n="seo", d="SEO."), "skills/seo-audit/SKILL.md": SK.format(n="seo-audit", d="SEO audit."),
             "skills/wrong-dir/SKILL.md": SK.format(n="other-name", d="Mismatch."), "skills/stray/deep/SKILL.md": SK.format(n="deep", d="Nested unindexed.")})
rc, out = run(["check"])
t("duplicate skill names detected (hard failure)", rc == 1 and "DUPLICATE" in out and "dup" in out, out)
t("overlap cluster reported", "OVERLAP    seo:" in out, out)
t("name != folder detected", "NAME!=DIR" in out, out)
t("skill outside known locations reported as UNINDEXED (limitation made visible)", "UNINDEXED  skills/stray/deep/SKILL.md" in out, out)
restore()

# 14 existing routing behaviour (real ecosystem)
for task, want in [("fix a bug in Umbraco 13 composer", "umbraco-specialist"), ("audit my Next.js website performance", "nextjs-typescript-engineering"),
                   ("smoke test https://example.com", "web-qa"), ("SEO audit", "seo-audit"), ("Sitecore Unicorn serialization problem", "sitecore")]:
    rc, out = route(task, 5); t(f"existing routing: {task} -> {want}", rc == 0 and want in out, out)
t("real index is fresh after tests (sandbox did not touch it)", mak.stale_report(json.loads(REAL_INDEX.read_text(encoding="utf-8"))) is None if REAL_INDEX.exists() else True)

total = R["pass"] + R["fail"] + R["skip"]
print(f"\n{total} tests: {R['pass']} passed, {R['fail']} failed, {R['skip']} skipped")
sys.exit(0 if R["fail"] == 0 else 1)
