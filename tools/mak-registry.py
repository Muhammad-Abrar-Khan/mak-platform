#!/usr/bin/env python3
"""mak-registry v2: deterministic two-stage hybrid skill index, router, and project resolver for /mak.

Writes only registry/skill-index.json (generated). Host skill folders are read-only.
  build                         regenerate registry/skill-index.json (core + read-only host metadata)
  route "<task>" [-n 5] [--no-refresh] [--json]
                                two-stage BM25 + rerank router with confidence threshold & intent precedence;
                                exit 0 confident match, 2 bad input, 3 AMBIGUOUS / NO MATCH
  route --file <list.txt>       route a numbered list, one ask per line; no line is skipped silently
  check                         index freshness, duplicates, name/folder mismatch, frontmatter issues, overlap clusters
  project <path>                instruction files and stack markers for a project folder

Discovery:
  Core (trusted): skills/*/SKILL.md, workflows/*/SKILL.md, agents/*.md,
                  references/*/skills/*/SKILL.md, references/*/agents/*.md
  Host-installed (untrusted, metadata ONLY: name, description, H2/H3 headings):
                  ~/.claude/skills/*/SKILL.md, ~/.gemini/config/skills/*/SKILL.md
Dedupe rule: by skill name (case-insensitive); core always wins over host-installed.
Host-installed skills are never recommended by the router; naming one in the task only prints a notice.
Not scanned: project-level skills (e.g. <repo>/.agents), references/_candidates (untrusted).
Token numbers are ESTIMATES (characters / 4), not tokenizer measurements.
"""
import argparse, functools, hashlib, json, math, os, re, sys, time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mak_local  # noqa: E402

REAL_ROOT = Path(__file__).resolve().parent.parent
ROOT = REAL_ROOT
INDEX = ROOT / "registry" / "skill-index.json"
HOST_ROOTS = None  # None -> auto-discover real host dirs only when ROOT == REAL_ROOT
MAX_N = 20
CONF_THRESHOLD = 0.45
WEAK_THRESHOLD = 0.14
BM25_K1 = 1.5
BM25_B = 0.75
SATURATION_SCALE = 5.5

EN_FUNCTION = set("a an and are as at be by do for from how i in is it me my of on or the this to use when with you your can should will not into any all".split())
EN_FUNCTION_MORE = set((
    "we our us they them their he she his her its that these those there here what which who why where was were been being am has have had does did "
    "would could may might must if then than but so because while about over again just only very too also more most some such no same other each "
    "both between through during before after above below up down out off without please get got let lets like it's i'm don't doesn't isn't im dont"
).split())
# Roman Urdu grammar words, common spellings. Content words (tasveer, sust, ...) live in router/aliases.json.
UR_FUNCTION = set((
    "ka ki ke ko se ne mein mai main par pe pr hai hain hy he tha thi the ho hota hoti hote hua hui hue huay raha rahi rahe rha rhi rhe "
    "kar karo karna karne karni karke karta karti karte karein karen kr kro krna krne krni krke krta krti krte karwao karwana karwani karwa "
    "do dena deni dedo dein den de diya diye di gaya gayi gaye gya gyi gye jata jati jate jaye jayen jayein jao ja aa aata aati aate aaye aao aana aani "
    "wala wali wale ye yeh yah woh wo voh isko iska iski iske usko uska uski uske inka inki inke unka unki unke mera meri mere hamara hamari hamare "
    "apna apni apne tum tumhara aap ap aapka aapki hum ham mujhe mujhko hume humein hamein hamen kya kyun kyu kyon kiun kaise kese kaisa kaisi "
    "kab kahan kidhar kitna kitni kitne kaun kon konsa konsi kaunsa kaunsi jo jab jahan jaise jese jaisa aise ese aisa waise agar lekin magar aur bhi hi "
    "to toh tou na nahi nahin nai nhi mat bas sirf abhi ab phir fir pehle pehlay baad sab sabhi saare sari saari sara har kuch koi ek teen bohat bahut bhot "
    "buhat zyada ziada ziyada kam thora thoda thori thodi chahiye chahie chaiye chahta chahti sakta sakti sakte skta skti skte liye lie lye saath sath tak "
    "wajah acha achha accha achi haan han ji plz zara yaar bhai rakho rakhna lagta lagti lagte lag laga lagi lagao wahan yahan idhar udhar"
).split())
# Everyday words that say nothing about which skill is needed (skill ranking only; modules may use look, time, first, ...).
EN_COMMON = set((
    "one two three four five six seven eight nine ten half first second third last next new old good bad better best great nice big bigger small little long short "
    "many much few lot lots thing things something anything everything nothing someone anyone everyone people person guy man woman way ways every another others "
    "day days week weeks month months year years hour hours minute minutes time times today tomorrow yesterday now yet still always never ever already once twice "
    "tell say says said ask asks asked know think give gives given take takes took go goes going gone come comes came see look looks looking show shows use used using "
    "want wants like likes put puts keep keeps really actually maybe sort kind stuff myself yourself itself around back away properly sure please thanks hi hello "
    "happen happens happened start started stop stopped call called work works working job set sets change changed changes add added move moved turn hold add"
).split())
GENERIC_TASK = set("audit review build create make improve write check help need want new site website app project task code strategy product analyze analyse prepare research".split())
STOP = EN_FUNCTION | EN_FUNCTION_MORE | EN_COMMON | GENERIC_TASK | UR_FUNCTION
MODULE_STOP = EN_FUNCTION | EN_FUNCTION_MORE | UR_FUNCTION  # modules may use words like product, page, site
DEFAULT_ALIASES = {
    "net": ["dotnet"], "c#": ["csharp"], "nextjs": ["next.js"], "threejs": ["three.js"],
    "react.js": ["react"], "reactjs": ["react"], "tailwindcss": ["tailwind"],
    "postgresql": ["postgres"], "k8s": ["kubernetes"], "ts": ["typescript"],
}
GENERIC_NAME_TERMS = {"router", "engineering", "patterns", "workflow", "conventions", "assessment", "delivery", "theme"}
# Ordinary English words inside skill names ("factory", "guard", "voice"): one such hit alone proves nothing.
ORDINARY_NAME_WORDS = set((
    "advisor architect architecture article block brand budget cause checks compact compare compliance component content context conversion copy dashboard "
    "decision deep demand deployment design development doc docs documentation edge editing editor engine engineer enterprise entry environments exception "
    "explorer extension factory failure feature gate guard hunter independent literature lookup loop management market modeling onboarding ops planner planning "
    "plugin point principal property readiness records record registry release repository rest reviewer root scientific search silent smoke specialist strategic "
    "template tester themes thinking token tracking trade triage ui updater verification version voice web writing"
).split())
SELF = {"mak"}
ALIAS_WEIGHT = 0.5
OVERLAP = [
    ("seo", ["seo", "seo-audit"], "seo-audit for audits; seo for implementation"),
    ("security", ["security-assessment", "security-gate", "devsecops", "api-security-audit"], "security-gate runs scanners; security-assessment reviews a change"),
    ("research", ["deep-research", "research-ops", "market-research", "scientific-thinking-literature-review"], "deep-research for cited reports; market-research for business"),
    ("browser-testing", ["web-qa", "webapp-testing", "e2e-testing", "qa-smoke-and-compare"], "web-qa for URL smoke/compare; e2e-testing to write tests"),
    ("dotnet", ["dotnet-enterprise-engineering", "dotnet-patterns", "csharp-testing"], "dotnet-enterprise-engineering first"),
]
SPOTS = [
    ("skill", "skills/*/SKILL.md"),
    ("workflow", "workflows/*/SKILL.md"),
    ("agent", "agents/*.md"),
    ("skill", "references/*/skills/*/SKILL.md"),
    ("agent", "references/*/agents/*.md"),
]


def tok(s):
    return len(s) // 4


# ------------------------------------------------------------ router config loaders
def load_aliases():
    """Return (term_synonyms_dict, per_skill_dict) from ROOT/router/aliases.json or defaults."""
    p = ROOT / "router" / "aliases.json"
    if not p.exists():
        return dict(DEFAULT_ALIASES), {}
    data = json.loads(p.read_text(encoding="utf-8"))
    raw_ts = data.get("term_synonyms", {})
    ts = {}
    for k, v in raw_ts.items():
        if isinstance(v, list):
            ts[k.lower()] = [str(x).lower() for x in v if str(x).strip()]
        elif isinstance(v, str):
            ts[k.lower()] = v.lower().split()
    skills = data.get("skills", {}) if isinstance(data.get("skills"), dict) else {}
    return ts, skills


def load_mak_modules():
    """Return mak_modules dict from ROOT/router/aliases.json (additive; does not alter skill ranking)."""
    p = ROOT / "router" / "aliases.json"
    if not p.exists():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    mods = data.get("mak_modules", {})
    return mods if isinstance(mods, dict) else {}


def load_known_gaps():
    """Platforms with no skill or module: [{id, label, phrases[], not_phrases[]}] from ROOT/router/aliases.json."""
    p = ROOT / "router" / "aliases.json"
    if not p.exists():
        return []
    gaps = json.loads(p.read_text(encoding="utf-8")).get("known_gaps", [])
    return [g for g in gaps if isinstance(g, dict) and g.get("label") and g.get("phrases")]


def load_intents():
    p = ROOT / "router" / "intents.json"
    if not p.exists():
        return []
    data = json.loads(p.read_text(encoding="utf-8"))
    prec = data.get("precedence", [])
    return sorted(prec, key=lambda x: x.get("priority", 99))


# ------------------------------------------------------------ frontmatter & headings
def frontmatter(text):
    """Supported: `key: value`, quoted values, block scalars (> >- | |-), indented continuation lines, CRLF."""
    text = text.replace("\r\n", "\n")
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.S)
    if not m:
        return {}, ["no frontmatter"]
    out, issues, key = {}, [], None
    for line in m.group(1).split("\n"):
        if "\t" in line[:len(line) - len(line.lstrip())]:
            issues.append("tab indentation")
        km = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if km and not line.startswith((" ", "\t")):
            key = km.group(1)
            if key in out:
                issues.append(f"duplicate key {key}")
            v = km.group(2).strip()
            if v in (">-", ">", "|", "|-", ">+", "|+"):
                v = ""
            elif len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            elif key in ("name", "description") and v[:1] in "[{":
                issues.append(f"flow collection in {key}")
            out[key] = v
        elif key and line.strip():
            out[key] = (out[key] + " " + line.strip()).strip()
    return out, issues


def extract_headings(text):
    """Extract H2/H3 markdown headings only (skipping frontmatter and fenced code blocks)."""
    text = text.replace("\r\n", "\n")
    m = re.match(r"---[ \t]*\n.*?\n---[ \t]*(?:\n|$)", text, re.S)
    body = text[m.end():] if m else text
    headings, seen, in_fence = [], set(), False
    for line in body.split("\n"):
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        hm = re.match(r"^#{2,3}\s+(.+?)\s*#*$", stripped)
        if hm:
            h = hm.group(1).strip()[:120]
            hl = h.lower()
            if h and hl not in seen:
                seen.add(hl)
                headings.append(h)
                if len(headings) >= 40:
                    break
    return headings


# ------------------------------------------------------------ discovery / scan / fingerprint
def _active_host_roots():
    if HOST_ROOTS is not None:
        return [(label, Path(p)) for label, p in HOST_ROOTS]
    env_roots = os.environ.get("AI_PLATFORM_HOST_ROOTS")
    if env_roots:
        return [(f"host{i}", Path(p)) for i, p in enumerate(env_roots.split(os.pathsep)) if p.strip()]
    try:
        is_real = ROOT.resolve() == REAL_ROOT.resolve()
    except OSError:
        is_real = False
    if not is_real:
        return []
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    return [("claude", home / ".claude" / "skills"), ("antigravity", home / ".gemini" / "config" / "skills")]


def discover():
    """Core platform items only (relative to ROOT)."""
    files = []
    for kind, pat in SPOTS:
        for p in sorted(ROOT.glob(pat)):
            files.append((kind, p))
    return files


def discover_host():
    """Read-only discovery of host-installed SKILL.md files (skips dot-dirs)."""
    found = []
    for label, hroot in _active_host_roots():
        if not hroot.exists() or not hroot.is_dir():
            continue
        try:
            children = sorted(hroot.iterdir())
        except OSError:
            continue
        for d in children:
            if not d.is_dir() or d.name.startswith("."):
                continue
            sk = d / "SKILL.md"
            if sk.exists() and sk.is_file():
                found.append((label, sk))
    return found


def file_hash(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def scan(include_host=True):
    items = []
    core_names = set()
    for kind, p in discover():
        raw = p.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        fm, issues = frontmatter(text)
        folder = p.parent.name if p.name == "SKILL.md" else p.stem
        name = fm.get("name", "")
        if name:
            core_names.add(name.lower())
        items.append({
            "kind": kind,
            "name": name,
            "folder": folder,
            "path": p.relative_to(ROOT).as_posix(),
            "description": fm.get("description", ""),
            "headings": extract_headings(text),
            "desc_tokens_est": tok(fm.get("description", "")),
            "body_tokens_est": tok(text),
            "lines": text.count("\n") + 1,
            "issues": issues,
            "provenance": "core",
            "untrusted": False,
            "sha256": hashlib.sha256(raw).hexdigest(),
        })

    if include_host:
        seen_host = set()
        for label, sk in discover_host():
            try:
                raw = sk.read_bytes()
            except OSError:
                continue
            text = raw.decode("utf-8", errors="replace")
            fm, issues = frontmatter(text)
            folder = sk.parent.name
            name = fm.get("name", "") or folder
            nl = name.lower()
            # Core always wins; dedupe across multiple host roots
            if nl in core_names or nl in seen_host:
                continue
            seen_host.add(nl)
            items.append({
                "kind": "skill",
                "name": name,
                "folder": folder,
                "path": f"host:{label}/{folder}/SKILL.md",
                "description": fm.get("description", ""),
                "headings": extract_headings(text),
                "desc_tokens_est": tok(fm.get("description", "")),
                "body_tokens_est": tok(text),
                "lines": text.count("\n") + 1,
                "issues": issues,
                "provenance": "host-installed",
                "untrusted": True,
                "sha256": hashlib.sha256(raw).hexdigest(),
            })
    return items


def fingerprint(items):
    h = hashlib.sha256()
    for i in sorted(items, key=lambda x: x["path"]):
        h.update(f"{i['path']}\0{i['sha256']}\n".encode())
    return h.hexdigest()


def _current_map():
    cur = {p.relative_to(ROOT).as_posix(): file_hash(p) for _, p in discover()}
    core_names = set()
    for _, p in discover():
        try:
            fm, _ = frontmatter(p.read_text(encoding="utf-8", errors="replace"))
            if fm.get("name"):
                core_names.add(fm["name"].lower())
        except OSError:
            pass
    seen_host = set()
    for label, sk in discover_host():
        try:
            raw = sk.read_bytes()
            text = raw.decode("utf-8", errors="replace")
            fm, _ = frontmatter(text)
            name = (fm.get("name", "") or sk.parent.name).lower()
            if name in core_names or name in seen_host:
                continue
            seen_host.add(name)
            cur[f"host:{label}/{sk.parent.name}/SKILL.md"] = hashlib.sha256(raw).hexdigest()
        except OSError:
            continue
    return cur


def stale_report(idx):
    """None if fresh, else (added, removed, modified) path lists."""
    cur = _current_map()
    items = idx.get("items", [])
    if "fingerprint" not in idx or any("sha256" not in i or "headings" not in i or "provenance" not in i for i in items):
        return sorted(cur), [], []
    old = {i["path"]: i["sha256"] for i in items}
    added, removed = sorted(set(cur) - set(old)), sorted(set(old) - set(cur))
    modified = sorted(p for p in set(cur) & set(old) if cur[p] != old[p])
    return None if not (added or removed or modified) else (added, removed, modified)


def cmd_build(quiet=False):
    items = scan(include_host=True)
    INDEX.parent.mkdir(exist_ok=True)
    payload = {
        "generated_by": "tools/mak-registry.py v2",
        "schema": 2,
        "count": len(items),
        "core_count": sum(1 for i in items if i.get("provenance") == "core"),
        "host_installed_count": sum(1 for i in items if i.get("provenance") == "host-installed"),
        "fingerprint": fingerprint(items),
        "items": items,
    }
    tmp = INDEX.with_name(f"{INDEX.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    for attempt in range(20):  # Windows refuses to replace a file while another session reads it
        try:
            os.replace(tmp, INDEX)
            break
        except PermissionError:
            if attempt == 19:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05)
    if not quiet:
        core_desc = sum(i["desc_tokens_est"] for i in items if i["kind"] == "skill" and i.get("provenance") == "core")
        print(
            f"indexed {len(items)} items ({payload['core_count']} core, {payload['host_installed_count']} host-installed/untrusted) "
            f"-> {INDEX.relative_to(ROOT)}; core description cost ~{core_desc} tokens (estimate, chars/4)"
        )
    return 0


def load_index(refresh=True, notes=None):
    notes = notes if notes is not None else []
    if not INDEX.exists():
        cmd_build(quiet=True)
        notes.append("index was missing: built")
    idx = json.loads(INDEX.read_text(encoding="utf-8"))
    st = stale_report(idx)
    if st:
        a, r, m = st
        if refresh:
            cmd_build(quiet=True)
            idx = json.loads(INDEX.read_text(encoding="utf-8"))
            notes.append(f"index was STALE (+{len(a)} added, -{len(r)} removed, ~{len(m)} modified): refreshed")
        else:
            notes.append(f"WARNING index is STALE (+{len(a)} -{len(r)} ~{len(m)}); run: python tools/mak-registry.py build")
    return idx["items"]


# ------------------------------------------------------------ tokenization & intent
def _stem(w, alias_keys):
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss") and w not in alias_keys:
        return w[:-1]
    return w


def terms(s):
    """-> list of (term, weight). Original word always kept; alias adds extra terms at ALIAS_WEIGHT."""
    ts_map, _ = load_aliases()
    out, seen = [], set()
    for w in re.findall(r"[a-z0-9#+.]+", (s or "").lower()):
        w = w.strip(".")
        if len(w) < 2 or w in STOP:
            continue
        w = _stem(w, ts_map)
        expansions = ts_map.get(w, [])
        for t, wt in [(w, 1.0)] + [(a, ALIAS_WEIGHT) for a in expansions]:
            if t not in seen and t not in STOP:
                seen.add(t)
                out.append((t, wt))
    return out


def _tokens_list(s, alias_keys):
    out = []
    for w in re.findall(r"[a-z0-9#+.]+", (s or "").lower()):
        w = w.strip(".")
        if len(w) < 2 or w in STOP:
            continue
        out.append(_stem(w, alias_keys))
    return out


def query_groups(text, ts_map):
    """One set per content word of the task: the word plus its synonyms, so a word with many synonyms still counts once."""
    groups, seen = [], set()
    for w in re.findall(r"[a-z0-9#+.]+", text):
        w = w.strip(".")
        if len(w) < 2 or w in STOP:
            continue
        w = _stem(w, ts_map)
        if w not in seen:
            seen.add(w)
            groups.append({w} | {a for a in ts_map.get(w, []) if a not in STOP})
    return groups


def _phrase_words(phrase):
    return [w for w in re.split(r"[\s_-]+", (phrase or "").strip().lower()) if w]


@functools.lru_cache(maxsize=8192)
def _phrase_re(phrase, plural=False):
    """Regex for a phrase; space, hyphen and underscore are equal ("react native" == "react-native"). None if empty."""
    words = _phrase_words(phrase)
    if not words:
        return None
    return re.compile(r"(?<![a-z0-9])" + r"[\s_-]+".join(re.escape(w) for w in words) + (r"(?:e?s)?" if plural else "") + r"(?![a-z0-9])")


def _phrase_in_text(phrase, low_text, plural=False):
    words = _phrase_words(phrase)
    if not words or any(w not in low_text for w in words):  # cheap test first: compiling thousands of patterns is slow
        return False
    return _phrase_re(phrase, plural).search(low_text) is not None


def _strip_urls(task):
    return re.sub(r"(https?://|www\.)\S+", " ", task or "")


def script_note(task):
    """'' when the task is in Latin script; otherwise what to do (dictated Urdu/Hindi usually arrives in another script)."""
    letters = [c for c in _strip_urls(task) if c.isalpha()]
    other = sum(1 for c in letters if ord(c) > 0x24F)
    if not other:
        return ""
    part = "the task" if other > 0.5 * len(letters) else "part of the task"
    return (f"{part} is in a script this router cannot read (for example Hindi or Urdu letters from voice typing). Do not guess and do not ask the owner: "
            "restate it in English as a numbered list, one ask per line, then run: route --file <list.txt>")


def detect_known_gaps(task):
    """Platforms named in the task that have no skill or module. Returns [{id, label, hits}]."""
    low = _strip_urls(task).lower()
    out = []
    for g in load_known_gaps():
        text = low
        for ph in g.get("not_phrases") or []:
            rx = _phrase_re(ph, plural=True)
            text = rx.sub(" ", text) if rx else text
        hits = [ph for ph in g["phrases"] if _phrase_in_text(ph, text, plural=True)]
        if hits:
            out.append({"id": g.get("id") or g["label"], "label": g["label"], "note": g.get("note", ""), "hits": hits})
    return out


def _without_gap_phrases(text, gaps):
    """Remove named gap platforms so that 'react' inside 'React Native' cannot pull in the React web skill."""
    for g in gaps:
        for ph in g["hits"]:
            text = _phrase_re(ph, plural=True).sub(" ", text)
    return text


def detect_intent(raw_task, intents):
    """Deterministic precedence check against raw lowercased task text."""
    low = (raw_task or "").lower()
    for entry in intents:
        for trig in entry.get("triggers", []):
            if _phrase_in_text(trig, low):
                return entry
    return None


# ------------------------------------------------------------ two-stage hybrid router
def _build_corpus_stats(items, skill_aliases, alias_keys):
    docs = []
    df = Counter()
    for i in items:
        sa = skill_aliases.get(i["name"], {})
        name_toks = _tokens_list(i["name"].replace("-", " "), alias_keys)
        desc_toks = _tokens_list(i.get("description", ""), alias_keys)
        head_toks = _tokens_list(" ".join(i.get("headings", [])), alias_keys)
        syn_toks = _tokens_list(" ".join(sa.get("synonyms", [])) + " " + " ".join(sa.get("intent_tags", [])), alias_keys)
        # Weighted virtual document for Stage (a) BM25
        filtered_name = [t for t in name_toks if t not in GENERIC_NAME_TERMS]
        doc_toks = (filtered_name * 3) + (desc_toks * 2) + head_toks + (syn_toks * 2)
        docs.append((i, set(name_toks), set(desc_toks), set(head_toks), set(syn_toks), Counter(doc_toks), len(doc_toks)))
        for t in set(doc_toks):
            df[t] += 1
    n_docs = max(len(docs), 1)
    avgdl = sum(d[6] for d in docs) / n_docs or 1.0
    return docs, df, n_docs, avgdl


def rank_task(task, items, n=5):
    """Run two-stage BM25 + deterministic rerank. Returns structured routing result dict."""
    cleaned = _strip_urls(task)
    ts_map, skill_aliases = load_aliases()
    intents = load_intents()
    gaps = detect_known_gaps(cleaned)
    low_full = cleaned.lower()  # negative terms and intent see the whole task
    low_task = _without_gap_phrases(low_full, gaps)
    tt = terms(low_task)
    direct_qterms = [t for t, wt in tt if wt >= 1.0]
    groups = query_groups(low_task, ts_map)
    script = script_note(cleaned)
    if not tt and not gaps:
        return {"status": "ERROR", "error": script or "empty or too generic task (only filler words). Describe the technology or goal, e.g. 'fix Umbraco 13 composer'."}

    intent = detect_intent(cleaned, intents)
    intent_id = intent["id"] if intent else None
    preferred = set(intent.get("preferred_skills", [])) if intent else set()

    routable = [i for i in items if i.get("name") not in SELF]
    docs, df, n_docs, avgdl = _build_corpus_stats(routable, skill_aliases, ts_map)

    scored = []
    full_view = (tt, groups, low_task)
    for item, name_set, desc_set, head_set, syn_set, tf_counter, dl in docs:
        sa = skill_aliases.get(item["name"], {})
        negs = [ng for ng in sa.get("negative_terms", []) if _phrase_in_text(ng, low_full)]
        neg_hits = len(negs)
        tt, groups, low_task = full_view
        masked = [ng for ng in negs if len(_phrase_words(ng)) > 1]
        if masked:  # "security guard" must not count as the word "security"
            for ng in masked:
                low_task = _phrase_re(ng).sub(" ", low_task)
            tt, groups = terms(low_task), query_groups(low_task, ts_map)
        # Stage (a): BM25 over name + description + H2/H3 headings + aliases
        bm25 = 0.0
        for q, wt in tt:
            f = tf_counter.get(q, 0)
            if f <= 0:
                continue
            idf = math.log(1.0 + (n_docs - df[q] + 0.5) / (df[q] + 0.5))
            if n_docs < 10:
                idf = max(idf, 1.1)  # avoid BM25 IDF collapse on tiny unit-test corpora
            denom = f + BM25_K1 * (1.0 - BM25_B + BM25_B * (dl / avgdl))
            bm25 += wt * idf * (f * (BM25_K1 + 1.0)) / denom

        # Stage (b): deterministic rerank signals
        name_hits = sum(1 for q, wt in tt if q in name_set and q not in GENERIC_NAME_TERMS and q not in ORDINARY_NAME_WORDS and wt >= 0.5)
        generic_name_hits = sum(1 for q, _ in tt if q in name_set and q in GENERIC_NAME_TERMS)
        desc_hits = sum(1 for q, _ in tt if q in desc_set)
        head_hits = sum(1 for q, _ in tt if q in head_set)
        alias_phrase_hits = sum(1 for ph in sa.get("synonyms", []) if _phrase_in_text(ph, low_task))

        has_signal = (name_hits > 0 or alias_phrase_hits > 0 or desc_hits > 0 or head_hits > 0 or bm25 > 0)
        raw = bm25 + (2.2 * name_hits) + (3.2 * alias_phrase_hits) + (0.9 * head_hits)
        if has_signal and intent_id and (intent_id in sa.get("intent_tags", []) or item["name"] in preferred):
            raw += 0.6
        if neg_hits > 0:
            raw *= (0.55 ** neg_hits) if name_hits >= 1 else (0.20 ** neg_hits)
        if item.get("provenance", "core") == "core":
            raw *= 1.12

        # Normalize raw score deterministically into [0.0, 1.0]
        norm = 1.0 - math.exp(-max(raw, 0.0) / SATURATION_SCALE) if raw > 0 else 0.0

        # Evidence for CONFIDENT: a curated phrase, a distinctive name word, the whole skill name, or most of the task's words.
        matched = sum(1 for g in groups if not g & GENERIC_NAME_TERMS and (g & name_set or g & desc_set))
        coverage = matched / max(len(groups), 1)
        has_evidence = (
            alias_phrase_hits >= 1
            or name_hits >= 1
            or ("-" in item["name"] and _phrase_in_text(item["name"], low_task))
            or (matched >= 2 and coverage >= 0.5)
            or (matched >= 3 and coverage >= 0.34)
        )
        if neg_hits > 0 and alias_phrase_hits == 0 and name_hits == 0:
            conf = "NONE"
        elif norm >= CONF_THRESHOLD and has_evidence:
            conf = "CONFIDENT"
        elif norm >= WEAK_THRESHOLD and has_signal:
            conf = "WEAK"
        else:
            conf = "NONE"
        if conf == "CONFIDENT" and item.get("untrusted"):
            conf = "WEAK"  # unreviewed host-installed skills are never recommended by the router

        if conf != "NONE":
            scored.append({
                "score": round(norm, 4),
                "raw_score": round(raw, 4),
                "bm25": round(bm25, 4),
                "confidence": conf,
                "kind": item["kind"],
                "name": item["name"] or item["folder"],
                "provenance": item.get("provenance", "core"),
                "untrusted": bool(item.get("untrusted", False)),
                "body_tokens_est": item.get("body_tokens_est", 0),
                "path": item["path"],
                "signals": {
                    "name_hits": name_hits,
                    "alias_phrase_hits": alias_phrase_hits,
                    "heading_hits": head_hits,
                    "desc_hits": desc_hits,
                    "negative_hits": neg_hits,
                },
            })

    scored.sort(key=lambda x: (-x["score"], -x["raw_score"], 0 if x["provenance"] == "core" else 1, x["name"]))
    confident = [m for m in scored if m["confidence"] == "CONFIDENT"][:n]
    top3 = scored[:3]
    extra = {
        "known_gaps": gaps,
        "script_note": script,
        "untrusted_named": sorted(i["name"] for i in routable if i.get("untrusted") and _phrase_in_text(i["name"], low_full)),
    }
    if confident:
        return {
            **extra,
            "query": task,
            "intent": intent_id,
            "intent_priority": intent.get("priority") if intent else None,
            "tier": intent.get("tier") if intent else None,
            "status": "CONFIDENT",
            "consult_model_for_judgment": False,
            "question": None,
            "direct_term_count": len(direct_qterms),
            "matches": confident,
            "top3": top3,
        }

    q_text = intent["question"] if intent and intent.get("question") else "Which technology stack, domain, or desired deliverable did you mean?"
    status = "AMBIGUOUS" if (top3 and top3[0]["score"] >= 0.22 and len(direct_qterms) >= 2) else "NO_MATCH"
    return {
        **extra,
        "query": task,
        "intent": intent_id,
        "intent_priority": intent.get("priority") if intent else None,
        "tier": intent.get("tier") if intent else None,
        "status": status,
        "consult_model_for_judgment": True,
        "question": q_text,
        "direct_term_count": len(direct_qterms),
        "matches": [],
        "top3": top3,
    }


def _mstem(w):
    """Light suffix stripping for module vocabulary only (cropped/cropping/crops -> crop). Skill ranking keeps _stem."""
    if len(w) > 3 and w.isalpha():
        if not w.endswith("ss"):
            for suf, tail, keep in (("ies", "y", 2), ("ing", "", 3), ("ed", "", 3), ("es", "", 3), ("s", "", 3)):
                base = w[:-len(suf)]
                if w.endswith(suf) and len(base) >= keep and re.search("[aeiouy]", base) and not (suf == "ed" and base[-1] == "e"):
                    w = base + tail
                    break
        if len(w) > 3 and w[-1] == w[-2]:
            w = w[:-1]
        if len(w) > 3 and w.endswith("e"):
            w = w[:-1]
    return w


def _module_words(low_task, ts_map):
    """One set per query word: the word and its synonyms, stemmed. A keyword can use each query word only once."""
    groups = []
    for w in re.findall(r"[a-z0-9#+.]+", low_task):
        w = w.strip(".")
        if len(w) < 2 or w in MODULE_STOP:
            continue
        syn = ts_map.get(w) or ts_map.get(_stem(w, ts_map)) or []
        groups.append({_mstem(w)} | {_mstem(x) for x in syn})
    return groups


def _keyword_hits(words, low_task, groups, used):
    """Count distinct keywords present; single words match by stem, multi-word keywords as phrases."""
    hits, seen = 0, set()
    for kw in words:
        k = str(kw).lower().strip()
        if re.search(r"[\s-]", k):
            hits += _phrase_in_text(k, low_task, plural=True)
            continue
        st = _mstem(k)
        if not st or st in seen:
            continue
        g = next((i for i, grp in enumerate(groups) if i not in used and st in grp), None)
        if g is not None:
            seen.add(st)
            used.add(g)
            hits += 1
    return hits


def recommend_modules(task, route_res, limit=3):
    """Additive lookup against router/aliases.json mak_modules. Never alters skill ranking scores.

    A module loads on one trigger phrase, one strong keyword, two keywords, or one keyword plus a matched
    delegated skill. Negative terms cancel everything except a trigger phrase.
    """
    if not route_res or route_res.get("status") == "ERROR":
        return []
    mods = load_mak_modules()
    if not mods:
        return []
    low_task = _strip_urls(task).lower()
    ts_map, _ = load_aliases()
    groups = _module_words(low_task, ts_map)
    matched_skills = {
        m["name"].lower()
        for m in (route_res.get("matches") or [])
        if m.get("name")
    }
    intent_id = route_res.get("intent")
    root_resolved = ROOT.resolve()
    scored = []
    for mod_name, cfg in mods.items():
        if not isinstance(cfg, dict):
            continue
        neg = cfg.get("negative_terms") or []
        deleg = {str(s).lower() for s in (cfg.get("delegated_skills") or [])}
        itags = set(cfg.get("intent_tags") or [])

        neg_found = [ng for ng in neg if _phrase_in_text(ng, low_task, plural=True)]
        text, words = low_task, groups
        if neg_found:  # "content type header" must not fire the trigger "content type"
            for ng in neg_found:
                text = _phrase_re(ng, plural=True).sub(" ", text)
            words = _module_words(text, ts_map)
        trig_hits = sum(1 for ph in (cfg.get("trigger_phrases") or []) if _phrase_in_text(ph, text, plural=True))
        used = set()
        strong_hits = _keyword_hits(cfg.get("strong_keywords") or [], text, words, used)
        kw_hits = _keyword_hits(cfg.get("keywords") or [], text, words, used)
        neg_hits = len(neg_found)
        skill_overlap = len(matched_skills & deleg)
        raw = (3.0 * trig_hits) + (2.4 * strong_hits) + (1.5 * kw_hits) + (1.2 * skill_overlap)
        if raw > 0 and intent_id and intent_id in itags:
            raw += 0.6
        if neg_hits > 0 and trig_hits == 0:
            raw *= (0.25 ** neg_hits)
        if (trig_hits >= 1 or strong_hits >= 1 or kw_hits >= 2 or (kw_hits >= 1 and skill_overlap >= 1)) and raw >= 2.0:
            rel_path = str(cfg.get("path") or f"skills/mak/references/{mod_name}.md")
            exists = False
            rp = Path(rel_path)
            if not rp.is_absolute() and ".." not in rp.parts:
                try:
                    cand = (root_resolved / rp).resolve()
                    cand.relative_to(root_resolved)
                    exists = cand.is_file() and not cand.is_symlink()
                except (OSError, ValueError):
                    exists = False
            cfg_status = str(cfg.get("status") or "planned")
            status = "active" if exists else ("missing" if cfg_status == "active" else "planned")
            scored.append({
                "name": mod_name,
                "path": rel_path,
                "score": round(raw, 2),
                "status": status,
                "delegated_skills": list(cfg.get("delegated_skills") or []),
            })
    scored.sort(key=lambda x: (-x["score"], x["name"]))
    return scored[:limit]


def module_menu():
    """One line per module so that the model can choose by meaning when no keyword matches."""
    return [(name, cfg.get("menu") or "") for name, cfg in load_mak_modules().items() if isinstance(cfg, dict) and cfg.get("menu")]


def _action(res, rec_mods):
    if res["status"] == "ERROR":
        return "restate"
    if res["status"] == "CONFIDENT":
        return "proceed"
    if rec_mods:
        return "proceed_with_module"
    return "gap" if res.get("known_gaps") else "choose_from_menu"


def _print_menu():
    menu = module_menu()
    if menu:
        print("module menu (choose 1-2 by MEANING; the task may be in other words or another language):")
        for name, line in menu:
            print(f"  {name}: {line}")


def _print_other_modules(rec_mods):
    """One short line: keywords miss about 4 in 10 everyday requests, so the reader must always see what else exists."""
    shown = {rm["name"] for rm in rec_mods}
    rest = [name for name, _ in module_menu() if name not in shown]
    if rest:
        print(f"other modules, if the MEANING fits one better: {', '.join(rest)}")


def _print_modules(rec_mods):
    print("modules (load on demand; skip one that does not fit the meaning):")
    for rm in rec_mods:
        print(f"  {rm['score']:5.2f}  module   {rm['name']:32} [{rm['status']}]  {rm['path']}")
        if rm["delegated_skills"]:
            print(f"         works with: {', '.join(rm['delegated_skills'])}")


def _print_gaps(res):
    for g in res.get("known_gaps") or []:
        note = f" {g['note']}" if g.get("note") else ""
        print(f"GAP: {g['label']}: NO MATCH, no installed skill covers this part.{note} Tell the owner, use the official docs, mark what you could not test UNVERIFIED.")


def cmd_route(task, n, refresh=True, as_json=False):
    if n < 1 or n > MAX_N:
        msg = f"ERROR: -n must be between 1 and {MAX_N}"
        print(json.dumps({"status": "ERROR", "error": msg}) if as_json else msg)
        return 2
    notes = []
    idx = load_index(refresh, notes)
    res = rank_task(task, idx, n=n)
    if res["status"] == "ERROR":
        msg = f"ERROR: {res['error']}"
        print(json.dumps({**res, "action": "restate"}) if as_json else msg)
        return 2
    rec_mods = recommend_modules(task, res, limit=3)
    res["modules"] = rec_mods
    res["notes"] = notes
    res["action"] = _action(res, rec_mods)
    if as_json:
        if res["action"] == "choose_from_menu":
            res["module_menu"] = dict(module_menu())
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["status"] == "CONFIDENT" else 3

    for nt in notes:
        print(nt)
    if res["script_note"]:
        print(f"note: {res['script_note']}")
    if res["intent"]:
        print(f"intent: {res['intent']} (priority {res['intent_priority']}, tier {res['tier']})")
    for name in res["untrusted_named"]:
        print(f"note: '{name}' is host-installed and UNTRUSTED, so it is not routed; use it only if the owner asks for it by name in this task.")
    if res["status"] != "CONFIDENT":
        if rec_mods:
            mod_names = ", ".join(rm["name"] for rm in rec_mods)
            print(f"proceed with module: {mod_names} (no core skill is needed; load the module(s) below)")
        elif res["known_gaps"]:
            print("NO MATCH / GAP: the task is about a platform that /mak does not cover.")
        else:
            print("NO MATCH / GAP: nothing matched by keyword. Choose by meaning from the menu; only if nothing there fits is it a capability gap "
                  "(see docs/CAPABILITY-MAP.md): say so, use general knowledge marked UNVERIFIED, and log a proposal in registry/mak-proposals.jsonl.")
            if res["status"] == "AMBIGUOUS":
                print(f"  question: {res['question']}")
        _print_gaps(res)
        if res["direct_term_count"] < 2 and not rec_mods and not res["known_gaps"]:
            print("  the task is very short: add technology/goal detail before concluding it is a gap.")
        for m in res["top3"]:
            prov = "host-installed:UNTRUSTED" if m["untrusted"] else "core"
            print(f"  weak, NOT recommended: {m['score']:5.2f} {m['kind']:8} {m['name']} [{prov}]")
        if rec_mods:
            _print_modules(rec_mods)
            _print_other_modules(rec_mods)
        elif not res["known_gaps"]:
            _print_menu()
        else:
            _print_other_modules(rec_mods)
        return 3

    confident = res["matches"]
    for m in confident:
        print(f"{m['score']:5.2f}  {m['confidence']:9} {m['kind']:8} {m['name']:40} [core] body~{m['body_tokens_est']} tok(est)  {m['path']}")
    if len(confident) > 1 and confident[1]["score"] >= 0.9 * confident[0]["score"]:
        print("note: top scores are close: pick by task intent (see overlap hints from `check`).")
    if rec_mods:
        _print_modules(rec_mods)
    _print_other_modules(rec_mods)
    _print_gaps(res)
    print(f"load at most 3; full-body cost of top 3 ~{sum(m['body_tokens_est'] for m in confident[:3])} tokens (estimate, chars/4)")
    return 0


def cmd_route_file(path, n, refresh=True, as_json=False):
    """Route a numbered list, one ask per line. Exit 0 when every line has a skill or module, else 3 (2 = bad input)."""
    try:
        lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        msg = f"ERROR: cannot read {path} as UTF-8 text ({type(exc).__name__})"
        print(json.dumps({"status": "ERROR", "error": msg}) if as_json else msg)
        return 2
    asks = [re.sub(r"^\s*(?:[-*]|\d{1,3}[.)])\s+", "", ln).strip() for ln in lines]
    asks = [x for x in asks if x]
    if not asks:
        msg = "ERROR: the list is empty (one ask per line)"
        print(json.dumps({"status": "ERROR", "error": msg}) if as_json else msg)
        return 2
    notes = []
    idx = load_index(refresh, notes)
    out = []
    for k, ask in enumerate(asks, 1):
        res = rank_task(ask, idx, n=min(max(n, 1), 3))
        mods = recommend_modules(ask, res, limit=3)
        out.append({"n": k, "ask": ask, "action": _action(res, mods), "skills": [m["name"] for m in res.get("matches") or []],
                    "modules": [m["name"] for m in mods],
                    "works_with": sorted({s for m in mods for s in m.get("delegated_skills") or []}), "gaps": [g["label"] for g in res.get("known_gaps") or []],
                    "note": res.get("error") or res.get("script_note") or ""})
    if as_json:
        print(json.dumps({"notes": notes, "asks": out, "module_menu": dict(module_menu())}, indent=2, ensure_ascii=False))
    else:
        for nt in notes:
            print(nt)
        for r in out:
            print(f"{r['n']}. {r['ask'][:110]}")
            print(f"   {r['action']} | skills: {', '.join(r['skills']) or '-'} | modules: {', '.join(r['modules']) or '-'}"
                  + (f" | module works with: {', '.join(r['works_with'][:6])}" if r["works_with"] and not r["skills"] else "")
                  + (f" | GAP: {', '.join(r['gaps'])}" if r["gaps"] else ""))
            if r["note"]:
                print(f"   note: {r['note']}")
        if any(r["action"] == "choose_from_menu" for r in out):
            _print_menu()
        print(f"{len(out)} asks. Handle every line; report each one by its number.")
    return 0 if all(r["skills"] or r["modules"] for r in out) else 3


# ------------------------------------------------------------ check
def cmd_check():
    items = scan(include_host=False)
    host_items = [i for i in scan(include_host=True) if i.get("provenance") == "host-installed"]
    bad, seen = 0, {}
    if INDEX.exists():
        st = stale_report(json.loads(INDEX.read_text(encoding="utf-8")))
        print("INDEX      fresh" if not st else f"INDEX      STALE (+{len(st[0])} -{len(st[1])} ~{len(st[2])}): run build")
    else:
        print("INDEX      missing: run build")
    for i in items:
        if not i["name"]:
            print(f"NO-NAME    {i['path']}"); bad += 1
        elif i["kind"] != "agent" and i["name"] != i["folder"]:
            print(f"NAME!=DIR  {i['path']} (name={i['name']})"); bad += 1
        if len(i["description"]) > 1024:
            print(f"DESC>1024  {i['path']}"); bad += 1
        for iss in i["issues"]:
            if iss != "no frontmatter":
                print(f"FRONTMATTER {i['path']}: {iss}"); bad += 1
        if i["kind"] != "agent" and i["lines"] > 500:
            print(f"LONG>500   {i['path']} ({i['lines']} lines)")
        seen.setdefault((i["kind"], i["name"]), []).append(i["path"])
    for (k, n), paths in seen.items():
        if n and len(paths) > 1:
            print(f"DUPLICATE  {k} {n}: {paths}"); bad += 1
    names = {i["name"] for i in items}
    for cl, members, hint in OVERLAP:
        present = [m for m in members if m in names]
        if len(present) > 1:
            print(f"OVERLAP    {cl}: {present} -> {hint}")
    indexed = {i["path"] for i in items}
    skip = ("_clone", "_candidates", "node_modules", ".git", ".backups", "local")
    unindexed = sorted(
        p.relative_to(ROOT).as_posix()
        for p in ROOT.rglob("SKILL.md")
        if not any(s in p.relative_to(ROOT).parts for s in skip) and p.relative_to(ROOT).as_posix() not in indexed
    )
    for u in unindexed:
        print(f"UNINDEXED  {u} (outside the known discovery locations)")
    print(f"checked {len(items)} core items (+{len(host_items)} host-installed/untrusted); hard problems: {bad}; unindexed SKILL.md: {len(unindexed)}")
    return 1 if bad else 0


def _glob_shallow(p, pattern, max_depth=2):
    """Safe bounded glob up to max_depth skipping heavy/irrelevant dirs."""
    skip = {".git", "node_modules", "bin", "obj", ".next", ".work", "dist", "build", "__pycache__"}
    hits = []
    for depth in range(max_depth + 1):
        pat = ("*/" * depth) + pattern
        for cand in p.glob(pat):
            try:
                rel_parts = cand.relative_to(p).parts
            except ValueError:
                continue
            if any(part in skip for part in rel_parts):
                continue
            hits.append(cand)
    return hits


def _read_text_capped(fp, max_bytes=131072):
    try:
        if fp.is_symlink() or not fp.is_file():
            return ""
        with open(fp, "rb") as fh:
            return fh.read(max_bytes).decode("utf-8", errors="ignore")
    except OSError:
        return ""


def detect_cms_fingerprints(path):
    """Detect the 8 deterministic CMS/framework fingerprints without modifying files."""
    p = Path(path).resolve()
    fps = []

    def add(name, evidence):
        fps.append({"stack": name, "evidence": evidence})

    csprojs = _glob_shallow(p, "*.csproj", max_depth=3)
    pkg_jsons = _glob_shallow(p, "package.json", max_depth=2)

    # 1. Umbraco.Cms inside *.csproj
    for cs in csprojs:
        txt = _read_text_capped(cs)
        if re.search(r"Umbraco\.Cms", txt, re.I):
            ver = re.search(r'Include="Umbraco\.Cms"[^>]*Version="([^"]+)"', txt, re.I)
            ev = cs.relative_to(p).as_posix() + (f" (v{ver.group(1)})" if ver else "")
            add("Umbraco", ev)
            break

    # 2. Sitecore.* / Unicorn / Helix
    sc_ev = None
    for cs in csprojs:
        if re.search(r"\bSitecore\.", _read_text_capped(cs), re.I):
            sc_ev = cs.relative_to(p).as_posix()
            break
    if not sc_ev:
        if (p / "App_Config").is_dir() or any(_glob_shallow(p, "Unicorn*.config", max_depth=3)):
            sc_ev = "App_Config / Unicorn config"
        elif any(_glob_shallow(p, "Sitecore.*.config", max_depth=3)):
            sc_ev = "Sitecore.*.config"
        elif (p / "src" / "Foundation").is_dir() and ((p / "src" / "Feature").is_dir() or (p / "src" / "Project").is_dir()):
            sc_ev = "Helix src/{Foundation,Feature|Project}"
    if sc_ev:
        add("Sitecore", sc_ev)

    # 3. Sanity
    scfg = _glob_shallow(p, "sanity.config.*", max_depth=2)
    if scfg:
        add("Sanity", scfg[0].relative_to(p).as_posix())

    # 4. WordPress
    wpc = _glob_shallow(p, "wp-config.php", max_depth=2)
    if wpc:
        add("WordPress", wpc[0].relative_to(p).as_posix())

    # 5. Contentful SDK
    cf_ev = None
    for pj in pkg_jsons:
        txt = _read_text_capped(pj)
        if re.search(r'"(?:@contentful/|contentful(?:-[a-z0-9-]+)?)"\s*:', txt):
            cf_ev = pj.relative_to(p).as_posix()
            break
    if not cf_ev:
        for cs in csprojs:
            if re.search(r"\bContentful\.", _read_text_capped(cs), re.I):
                cf_ev = cs.relative_to(p).as_posix()
                break
    if cf_ev:
        add("Contentful", cf_ev)

    # 6. Strapi (src/api + @strapi/* or config/plugins.*)
    strapi_api = [d for d in _glob_shallow(p, "src/api", max_depth=1) if d.is_dir()]
    if strapi_api:
        has_strapi_pkg = any('"@strapi/' in _read_text_capped(pj) for pj in pkg_jsons)
        has_plugins = bool(_glob_shallow(p, "config/plugins.*", max_depth=1))
        if has_strapi_pkg or has_plugins:
            add("Strapi", strapi_api[0].relative_to(p).as_posix())

    # 7. AEM (ui.apps / ui.content directories only, skipping node_modules/build/etc.)
    aem_dirs = []
    for n in ("ui.apps", "ui.content"):
        if any(d.is_dir() for d in _glob_shallow(p, n, max_depth=1)):
            aem_dirs.append(n)
    if aem_dirs:
        add("AEM", ", ".join(aem_dirs))

    # 8. Next.js (next.config.*)
    nxc = _glob_shallow(p, "next.config.*", max_depth=2)
    if nxc:
        add("Next.js", nxc[0].relative_to(p).as_posix())

    return fps


PKG_STACK = {
    "next": "Next.js", "react": "React", "vite": "Vite", "vue": "Vue", "@angular/core": "Angular", "svelte": "Svelte", "astro": "Astro",
    "express": "Express", "@nestjs/core": "NestJS", "three": "Three.js", "@supabase/supabase-js": "Supabase", "firebase": "Firebase",
    "mongoose": "MongoDB", "mongodb": "MongoDB", "stripe": "Stripe", "react-native": "React Native", "expo": "Expo",
}


def detect_code_stack(p):
    """Frameworks from package.json dependencies and .NET target frameworks (read-only, best effort)."""
    out = set()
    for pj in _glob_shallow(p, "package.json", max_depth=2):
        try:
            data = json.loads(_read_text_capped(pj, 1_048_576) or "{}")
        except ValueError:
            continue
        deps = {}
        for key in ("dependencies", "devDependencies"):
            if isinstance(data, dict) and isinstance(data.get(key), dict):
                deps.update(data[key])
        out |= {label for dep, label in PKG_STACK.items() if dep in deps}
    for cs in _glob_shallow(p, "*.csproj", max_depth=3):
        for m in re.finditer(r"<TargetFramework(?:s|Version)?>([^<]+)<", _read_text_capped(cs)):
            out |= {(".NET Framework " if t.startswith("v") else ".NET ") + t for t in re.split(r"[;\s]+", m.group(1)) if t and "$" not in t}
    return out


def cmd_project(path):
    p = Path(path).resolve()
    if not p.exists():
        print("no such path"); return 2
    found = [f.relative_to(p).as_posix() for f in [p / n for n in ("CLAUDE.md", "AGENTS.md", "GEMINI.md", ".claude/CLAUDE.md", ".agents/AGENTS.md")] if f.exists()]
    markers = {"*.csproj": ".NET", "*.sln": ".NET", "package.json": "node", "next.config.*": "Next.js", "composer.json": "PHP/WordPress?",
               "umbraco": "Umbraco?", "App_Config": "Sitecore/.NET Framework?", "*.py": "python", "Dockerfile": "docker",
               "layout/theme.liquid": "Shopify", "shopify.app.toml": "Shopify", "pubspec.yaml": "Flutter"}
    stack = sorted({v for k, v in markers.items() if next(p.glob(k), None) or next(p.glob("*/" + k), None)})
    fps = detect_cms_fingerprints(p)
    for fp in fps:
        if fp["stack"] not in stack:
            stack.append(fp["stack"])
    stack = sorted(set(stack) | detect_code_stack(p))
    gaps = [g["label"] for g in detect_known_gaps(" , ".join(stack))]
    print(json.dumps({"path": str(p), "instruction_files": found, "stack_hints": stack, "cms_fingerprints": fps, "known_gaps": gaps,
                      "git": (p / ".git").exists()}, indent=1))
    print("read the listed instruction files first; stack hints are guesses, verify in project files.")
    try:
        if not mak_local.configured():
            print(mak_local.setup_hint())
        print("values for names in double braces: " + json.dumps(mak_local.placeholders(), ensure_ascii=False))
    except ValueError as e:
        print(f"error: {e}")
        return 2
    return 0


def main(argv=None):
    for st in (sys.stdout, sys.stderr):
        if hasattr(st, "reconfigure"):
            st.reconfigure(encoding="utf-8", errors="replace")  # the default Windows code page cannot print Urdu
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    sub.add_parser("check")
    r = sub.add_parser("route")
    r.add_argument("task", nargs="?", default="")
    r.add_argument("--file", default="", help="text file with one ask per line")
    r.add_argument("-n", type=int, default=5)
    r.add_argument("--no-refresh", action="store_true")
    r.add_argument("--json", action="store_true")
    pj = sub.add_parser("project")
    pj.add_argument("path")
    a = ap.parse_args(argv)
    if a.cmd == "build": return cmd_build()
    if a.cmd == "route" and a.file: return cmd_route_file(a.file, a.n, refresh=not a.no_refresh, as_json=a.json)
    if a.cmd == "route": return cmd_route(a.task, a.n, refresh=not a.no_refresh, as_json=a.json)
    if a.cmd == "check": return cmd_check()
    return cmd_project(a.path)


if __name__ == "__main__":
    sys.exit(main())
