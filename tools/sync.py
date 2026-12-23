#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sync.py: publish the central platform into Claude Code and Antigravity.

  python tools/sync.py --dry-run [--host all|claude|antigravity] [--only rules,instructions,safety,skills,agents]
  python tools/sync.py --apply
  python tools/sync.py --verify        (hash check of everything this tool installed; exit 1 on drift)
  python tools/sync.py --status
  python tools/sync.py --remove [--host all|claude|antigravity] [--only safety] [--from-backup <dir>]

Rules: only files recorded in registry/installed-components.json are ever updated; unmanaged or
user-modified destinations are reported as CONFLICT and skipped; nothing is ever deleted; every
replacement is preceded by a timestamped backup in .backups (ignored by git); writes are atomic and idempotent.
It never touches project source code and never runs git.
Placeholders such as {{MAK_ROOT}} are filled from local/profile.json (tools/mak-setup.py); files under local/overlay/skills/<skill>/
are installed together with that skill and never leave this machine.
"""
import argparse, difflib, hashlib, json, os, re, shutil, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mak_local  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("USERPROFILE") or Path.home())
BACKUP_ROOT = Path(os.environ.get("AI_PLATFORM_BACKUPS") or ROOT / ".backups")
MANIFEST = Path(os.environ.get("AI_PLATFORM_MANIFEST") or (ROOT / "registry" / "installed-components.json"))
VERSION = json.loads((ROOT / "platform-manifest.json").read_text(encoding="utf-8"))["version"] if (ROOT / "platform-manifest.json").exists() else "0.0.0"
GATE_MARK = "git-safety-gate.py"
PROMPT_MARK = "mak-prompt-hook.py"
HOOK_NAME = "ai-platform-git-safety"

CLAUDE = {"home": HOME / ".claude", "skills": HOME / ".claude" / "skills", "agents": HOME / ".claude" / "agents",
          "rules": HOME / ".claude" / "rules", "instr": HOME / ".claude" / "CLAUDE.md", "settings": HOME / ".claude" / "settings.json"}
AGY = {"home": HOME / ".gemini", "skills": HOME / ".gemini" / "config" / "skills",
       "plugin": HOME / ".gemini" / "config" / "plugins" / "ai-engineering-platform",
       "instr": HOME / ".gemini" / "GEMINI.md", "hooks": HOME / ".gemini" / "config" / "hooks.json"}
BLOCK_BEGIN = "<!-- BEGIN AI-ENGINEERING-PLATFORM (managed by tools/sync.py) -->"
BLOCK_BEGIN_RE = r"<!-- BEGIN AI-ENGINEERING-PLATFORM[^\n]*-->"  # also finds the marker of older versions
BLOCK_END = "<!-- END AI-ENGINEERING-PLATFORM -->"

TOOLMAP_CLAUDE = {"read": ["Read"], "search": ["Grep", "Glob"], "edit": ["Edit"], "write": ["Write"], "bash": ["Bash", "PowerShell"], "web": ["WebFetch", "WebSearch"]}
TOOLMAP_AGY = {"read": ["read_file"], "search": ["read_file"], "edit": ["edit_file"], "write": ["write_file"], "bash": ["run_command", "manage_task"], "web": ["search_web"]}
MODEL_CLAUDE = {"strong": "inherit", "mid": "sonnet", "light": "haiku"}


# ------------------------------------------------------------------ helpers
def sha(b):
    return hashlib.sha256(b).hexdigest()


def fsha(p):
    return sha(Path(p).read_bytes())


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def load_manifest():
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {"schema": 1, "files": {}, "blocks": {}, "merges": {}}


def save_manifest(m):
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(MANIFEST, json.dumps(m, indent=2, ensure_ascii=False).encode("utf-8"))


def atomic_write(dest, data):
    dest = Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp-sync")
    tmp.write_bytes(data); os.replace(tmp, dest)


def backup(path, stamp):
    path = Path(path)
    if not path.exists(): return None
    try: rel = path.relative_to(HOME)
    except ValueError: rel = Path(path.drive.replace(":", "")) / Path(*path.parts[1:])
    dst = BACKUP_ROOT / f"sync-{stamp}" / rel
    dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(path, dst)
    return str(dst)


def frontmatter(text):
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", text, re.S)
    if not m: return None, text
    fm, body = {}, m.group(2)
    cur = None
    for line in m.group(1).splitlines():
        mm = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if mm:
            cur = mm.group(1); v = mm.group(2).strip()
            fm[cur] = "" if v in (">", ">-", "|", "|-") else v
        elif cur and line.startswith((" ", "\t")):
            fm[cur] = (fm[cur] + " " + line.strip()).strip()
    return fm, body


def validate_skill(dirp):
    p = dirp / "SKILL.md"
    if not p.exists(): return ["SKILL.md missing"]
    fm, _ = frontmatter(p.read_text(encoding="utf-8"))
    errs = []
    if not fm: return ["no frontmatter"]
    name, desc = fm.get("name", ""), fm.get("description", "")
    if name != dirp.name: errs.append(f"name '{name}' != folder '{dirp.name}'")
    if not re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", name or "x_"): errs.append("name must be lowercase-hyphen")
    if not desc: errs.append("description empty")
    if len(desc) > 1024: errs.append("description > 1024 chars")
    lines = len(p.read_text(encoding="utf-8").splitlines())
    if lines > 500: errs.append(f"WARN: SKILL.md {lines} lines (spec recommends <=500)")
    return errs


WARNINGS = []


# ------------------------------------------------------------------ plan model
class Item:
    def __init__(self, host, kind, component, dest, content=None, src=None):
        self.host, self.kind, self.component, self.dest = host, kind, component, Path(dest)
        self.content, self.src = content, src          # bytes (generated) or source path
        self.state, self.note = "?", ""

    def data(self):
        return self.content if self.content is not None else mak_local.render_bytes(Path(self.src).read_bytes())


def classify(item, m):
    d = str(item.dest); new = sha(item.data()); rec = m["files"].get(d)
    if not item.dest.exists():
        item.state = "CREATE"; return
    cur = fsha(item.dest)
    if rec:
        if cur == new: item.state = "IN_SYNC"
        elif cur == rec["dest_sha256"]: item.state = "UPDATE"
        else: item.state, item.note = "CONFLICT", "modified since install (drift)"
    else:
        if cur == new: item.state, item.note = "ADOPT", "identical, not yet tracked"
        else: item.state, item.note = "CONFLICT", "exists and is not managed by this platform"


# ------------------------------------------------------------------ builders
def neutral_agents():
    out, seen = [], {}
    for p in sorted(list((ROOT / "agents").glob("*.md")) + list((ROOT / "references").glob("*/agents/*.md"))):
        fm, body = frontmatter(mak_local.render(p.read_text(encoding="utf-8")))
        if not fm or not fm.get("name") or not fm.get("description"):
            out.append((p, None, None, "invalid agent frontmatter")); continue
        if fm["name"] in seen:
            out.append((p, None, None, f"duplicate agent name (also {seen[fm['name']]})")); continue
        seen[fm["name"]] = str(p)
        out.append((p, fm, body, None))
    return out


def agent_claude(fm, body):
    tools = []
    for t in re.findall(r"[a-z]+", fm.get("tools", "")):
        tools += TOOLMAP_CLAUDE.get(t, [])
    head = ["---", f"name: {fm['name']}", f"description: {fm['description']}"]
    if tools: head.append("tools: " + ", ".join(dict.fromkeys(tools)))
    head.append(f"model: {MODEL_CLAUDE.get(fm.get('model_tier', 'mid'), 'sonnet')}")
    head.append("---")
    return ("\n".join(head) + "\n" + body.lstrip("\n")).encode("utf-8")


def agent_agy(fm, body):
    tools = []
    for t in re.findall(r"[a-z]+", fm.get("tools", "")):
        tools += TOOLMAP_AGY.get(t, [])
    tools = list(dict.fromkeys(tools)) or ["read_file"]
    head = ["---", f"name: {fm['name']}", f"description: {fm['description']}", "subagent: true", "mainAgent: false",
            "tools: [" + ", ".join(tools) + "]", "---"]
    return ("\n".join(head) + "\n" + body.lstrip("\n")).encode("utf-8")


def gemini_block():
    intro = (ROOT / "hosts" / "antigravity" / "GEMINI.md.block").read_text(encoding="utf-8").strip()
    parts = [intro]
    for r in sorted((ROOT / "rules").glob("*.md")):
        t = r.read_text(encoding="utf-8").strip().splitlines()
        parts.append("\n".join(["### " + t[0].lstrip("# ").strip()] + t[1:]))
    return "\n\n".join(parts) + "\n"


def skill_dirs():
    errs, dirs = [], []
    roots = [ROOT / "skills", ROOT / "workflows"] + sorted(ROOT.glob("references/*/skills"))
    for rootdir in roots:
        for d in sorted(rootdir.glob("*")):
            if d.is_dir() and (d / "SKILL.md").exists():
                e = validate_skill(d)
                hard = [x for x in e if not x.startswith("WARN:")]
                if hard: errs.append((str(d), hard))
                for w in e:
                    if w.startswith("WARN:"): WARNINGS.append((d.name, w))
                dirs.append(d)
    names = [d.name for d in dirs]
    dup = {n for n in names if names.count(n) > 1}
    for n in dup: errs.append((n, ["duplicate skill name across skills/ and workflows/"]))
    return dirs, errs


def build_items(hosts, only):
    items, problems = [], []
    want = lambda k: (not only) or (k in only)
    if want("rules") and "claude" in hosts:
        for r in sorted((ROOT / "rules").glob("*.md")):
            items.append(Item("claude", "rule", r.stem, CLAUDE["rules"] / r.name, src=r))
    if want("skills") or want("workflows"):
        dirs, errs = skill_dirs(); problems += errs
        bad = {e[0] for e in errs}
        for d in dirs:
            if str(d) in bad: continue
            files = {}
            for base in (d, mak_local.OVERLAY / "skills" / d.name):
                files.update({p.relative_to(base): p for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts})
            for rel, f in sorted(files.items()):
                if "claude" in hosts: items.append(Item("claude", "skill", d.name, CLAUDE["skills"] / d.name / rel, src=f))
                if "antigravity" in hosts: items.append(Item("antigravity", "skill", d.name, AGY["skills"] / d.name / rel, src=f))
    if want("agents"):
        for p, fm, body, err in neutral_agents():
            if err: problems.append((str(p), [err])); continue
            if "claude" in hosts: items.append(Item("claude", "agent", fm["name"], CLAUDE["agents"] / f"{fm['name']}.md", content=agent_claude(fm, body)))
            if "antigravity" in hosts: items.append(Item("antigravity", "agent", fm["name"], AGY["plugin"] / "agents" / f"{fm['name']}.md", content=agent_agy(fm, body)))
        if "antigravity" in hosts and any(i.kind == "agent" for i in items):
            pj = json.dumps({"name": "ai-engineering-platform", "displayName": "AI Engineering Platform", "version": VERSION,
                             "description": "Custom engineering subagents synchronized by tools/sync.py."}, indent=2).encode()
            items.append(Item("antigravity", "plugin", "ai-engineering-platform", AGY["plugin"] / "plugin.json", content=pj))
    return items, problems


def block_target(host):
    path, text = _block_source(host)
    return path, mak_local.render(text)


def _block_source(host):
    if host == "claude":
        return CLAUDE["instr"], (ROOT / "hosts" / "claude" / "CLAUDE.md.block").read_text(encoding="utf-8").strip() + "\n"
    return AGY["instr"], gemini_block()


_SAFE_PY_BASENAME_RE = re.compile(r"^(?:python[\d.]*|py)(?:\.exe)?$", re.I)
_SHELL_META_RE = re.compile(r"[;|&$`<>\r\n()\"'%]")
_DIFF_SECRET_KEYS = {"env", "apikey", "api_key", "token", "secret", "password", "authorization", "headers", "credentials"}


def _extract_python_exe(cmd):
    """Extract a validated local Python executable token from an existing hook command, if any."""
    if not isinstance(cmd, str):
        return None
    m = re.match(r'^\s*("([^"]+)"|\'([^\']+)\'|(\S+))\s+', cmd)
    if not m:
        return None
    exe = m.group(2) or m.group(3) or m.group(4) or ""
    if not exe or _SHELL_META_RE.search(exe):
        return None
    low = exe.replace("\\", "/").lower()
    if low == "python" or low == "python3":
        return None
    if _SAFE_PY_BASENAME_RE.match(low.split("/")[-1]) and _exe_exists(exe):
        return exe
    return None


def _exe_exists(exe):
    """A Python that was removed or upgraded away must not stay in a hook: the host would go on without the gate."""
    return "/" not in exe.replace("\\", "/") or Path(exe).is_file()


def missing_hook_python(obj):
    """Interpreters of our hooks that no longer exist."""
    if isinstance(obj, dict):
        cmd = obj.get("command")
        if isinstance(cmd, str) and (GATE_MARK in cmd or PROMPT_MARK in cmd):
            m = re.match(r'^\s*(?:"([^"]+)"|(\S+))', cmd)
            exe = (m.group(1) or m.group(2)) if m else ""
            return [] if _exe_exists(exe) else [exe]
        return [x for v in obj.values() for x in missing_hook_python(v)]
    return [x for v in obj for x in missing_hook_python(v)] if isinstance(obj, list) else []


def _replace_python_exe(template_cmd, py_exe):
    """Preserve an existing validated local Python path without injecting extra args or secrets."""
    if not py_exe or _SHELL_META_RE.search(py_exe) or not isinstance(template_cmd, str):
        return template_cmd
    m = re.match(r'^\s*(?:"[^"]+"|\'[^\']+\'|\S+)(\s+.*)$', template_cmd)
    if not m:
        return template_cmd
    quoted = f'"{py_exe}"' if (" " in py_exe or "\\" in py_exe) else py_exe
    return quoted + m.group(1)


def _redact_for_diff(obj):
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if str(k).lower() in _DIFF_SECRET_KEYS:
                out[k] = "<REDACTED>"
            else:
                out[k] = _redact_for_diff(v)
        return out
    if isinstance(obj, list):
        return [_redact_for_diff(x) for x in obj]
    return obj


def _entry_has_gate(obj):
    return GATE_MARK in json.dumps(obj, ensure_ascii=False)


def _find_existing_gate_python_agy(hook_entry):
    if not isinstance(hook_entry, dict):
        return None
    for grp in hook_entry.get("PreToolUse", []) or []:
        if not isinstance(grp, dict):
            continue
        for h in grp.get("hooks", []) or []:
            if isinstance(h, dict) and GATE_MARK in (h.get("command", "") or ""):
                exe = _extract_python_exe(h.get("command", ""))
                if exe:
                    return exe
    return None


def _find_existing_gate_python_claude(pre_entry):
    if not isinstance(pre_entry, dict):
        return None
    for h in pre_entry.get("hooks", []) or []:
        if isinstance(h, dict) and GATE_MARK in (h.get("command", "") or ""):
            exe = _extract_python_exe(h.get("command", ""))
            if exe:
                return exe
    return None


def json_diff(old_obj, new_obj, label):
    old_txt = (json.dumps(_redact_for_diff(old_obj), indent=2, ensure_ascii=False) + "\n").splitlines(keepends=True)
    new_txt = (json.dumps(_redact_for_diff(new_obj), indent=2, ensure_ascii=False) + "\n").splitlines(keepends=True)
    return "".join(difflib.unified_diff(old_txt, new_txt, fromfile=f"a/{label}", tofile=f"b/{label}"))


def _has_protected_flag(obj):
    if not isinstance(obj, dict):
        return False
    if obj.get("protected") is True:
        return True
    for grp in obj.get("PreToolUse", []) or []:
        if isinstance(grp, dict) and grp.get("protected") is True:
            return True
        if isinstance(grp, dict):
            for h in grp.get("hooks", []) or []:
                if isinstance(h, dict) and h.get("protected") is True:
                    return True
    for h in obj.get("hooks", []) or []:
        if isinstance(h, dict) and h.get("protected") is True:
            return True
    return False


def merge_claude_settings(existing):
    frag = mak_local.render_json(json.loads((ROOT / "hosts" / "claude" / "settings.fragment.json").read_text(encoding="utf-8")))
    out = json.loads(json.dumps(existing)) if isinstance(existing, dict) else {}
    perms = out.get("permissions")
    if not isinstance(perms, dict):
        perms = {}; out["permissions"] = perms
    ask = perms.get("ask")
    if not isinstance(ask, list):
        ask = []; perms["ask"] = ask
    retired = set(frag["permissions"].get("retired_ask", []))
    ask[:] = [r for r in ask if r not in retired]  # rules the owner added stay
    for r in frag["permissions"]["ask"]:
        if r not in ask: ask.append(r)
    if "attribution" in frag:
        cur = out.get("attribution") if isinstance(out.get("attribution"), dict) else {}
        out["attribution"] = {**cur, **frag["attribution"]}
    hooks = out.get("hooks")
    if not isinstance(hooks, dict):
        hooks = {}; out["hooks"] = hooks
    ups = hooks.get("UserPromptSubmit")
    if not isinstance(ups, list):
        ups = []; hooks["UserPromptSubmit"] = ups
    new_ups = json.loads(json.dumps(frag["hooks"].get("UserPromptSubmit", [])))
    mine = [h for e in ups if isinstance(e, dict) for h in e.get("hooks") or [] if isinstance(h, dict) and PROMPT_MARK in str(h.get("command", ""))]
    if not mine:
        ups.extend(new_ups)
    elif new_ups:
        for h in mine:
            h["command"] = _replace_python_exe(new_ups[0]["hooks"][0]["command"], _extract_python_exe(h["command"]))
    if not ups:
        del hooks["UserPromptSubmit"]
    pre = hooks.get("PreToolUse")
    if not isinstance(pre, list):
        pre = []; hooks["PreToolUse"] = pre
    want = json.loads(json.dumps(frag["hooks"]["PreToolUse"][0]))
    for i, e in enumerate(pre):
        if not isinstance(e, dict):
            continue
        ehooks = e.get("hooks")
        if not isinstance(ehooks, list):
            continue
        gate_idxs = [j for j, h in enumerate(ehooks) if isinstance(h, dict) and GATE_MARK in (str(h.get("command", "")) + " " + " ".join(str(x) for x in (h.get("args", []) or [])))]
        if not gate_idxs:
            continue
        if e.get("protected") is True or any(ehooks[j].get("protected") is True for j in gate_idxs):
            return out
        py_exe = _find_existing_gate_python_claude(e)
        if py_exe:
            for h in want.get("hooks", []):
                if GATE_MARK in (h.get("command", "") or ""):
                    h["command"] = _replace_python_exe(h["command"], py_exe)
        # Preserve any co-located sibling user hooks under their original matcher; append gate with its full matcher
        siblings = [h for j, h in enumerate(ehooks) if j not in gate_idxs]
        if siblings:
            e["hooks"] = siblings
            pre.append(want)
        else:
            pre[i] = want
        break
    else:
        pre.append(want)
    return out


def merge_agy_hooks(existing):
    frag = mak_local.render_json(json.loads((ROOT / "hosts" / "antigravity" / "hooks.fragment.json").read_text(encoding="utf-8")))
    out = json.loads(json.dumps(existing)) if isinstance(existing, dict) else {}
    cur = out.get(HOOK_NAME)
    if _has_protected_flag(cur):
        return out
    want = json.loads(json.dumps(frag[HOOK_NAME]))
    py_exe = _find_existing_gate_python_agy(cur)
    if py_exe:
        for grp in want.get("PreToolUse", []) or []:
            for h in grp.get("hooks", []) or []:
                if GATE_MARK in (h.get("command", "") or ""):
                    h["command"] = _replace_python_exe(h["command"], py_exe)
    if isinstance(cur, dict) and isinstance(cur.get("PreToolUse"), list):
        user_groups = [g for g in cur["PreToolUse"] if not _entry_has_gate(g)]
        if user_groups:
            want["PreToolUse"] = user_groups + want.get("PreToolUse", [])
    out[HOOK_NAME] = want
    return out


def remove_claude_hook(existing):
    out = json.loads(json.dumps(existing)) if isinstance(existing, dict) else {}
    hooks = out.get("hooks")
    if not isinstance(hooks, dict):
        return out
    pre = hooks.get("PreToolUse")
    if not isinstance(pre, list):
        return out
    kept = []
    for e in pre:
        if not isinstance(e, dict) or e.get("protected") is True:
            kept.append(e); continue
        ehooks = e.get("hooks")
        if not isinstance(ehooks, list):
            kept.append(e); continue
        new_hooks = [
            h for h in ehooks
            if not (isinstance(h, dict) and h.get("protected") is not True and GATE_MARK in (str(h.get("command", "")) + " " + " ".join(str(x) for x in (h.get("args", []) or []))))
        ]
        if new_hooks:
            e2 = dict(e); e2["hooks"] = new_hooks; kept.append(e2)
    hooks["PreToolUse"] = kept
    return out


def remove_agy_hook(existing):
    out = json.loads(json.dumps(existing)) if isinstance(existing, dict) else {}
    cur = out.get(HOOK_NAME)
    if not isinstance(cur, dict) or _has_protected_flag(cur) or not _entry_has_gate(cur):
        return out
    user_groups = [g for g in (cur.get("PreToolUse") or []) if not _entry_has_gate(g)]
    if user_groups:
        cur2 = dict(cur); cur2["PreToolUse"] = user_groups; out[HOOK_NAME] = cur2
    else:
        out.pop(HOOK_NAME, None)
    return out


def json_targets(hosts, only):
    t = []
    if (not only or "safety" in only):
        if "claude" in hosts: t.append(("claude", CLAUDE["settings"], merge_claude_settings))
        if "antigravity" in hosts: t.append(("antigravity", AGY["hooks"], merge_agy_hooks))
    return t


# ------------------------------------------------------------------ run
def plan(hosts, only, m):
    items, problems = build_items(hosts, only)
    for it in items: classify(it, m)
    blocks = []
    if (not only) or "instructions" in only:
        for h in hosts:
            dest, text = block_target(h); full = f"{BLOCK_BEGIN}\n{text}{BLOCK_END}\n"
            if not dest.exists(): st, note = "CREATE", ""
            else:
                cur = dest.read_text(encoding="utf-8")
                mm = re.search(BLOCK_BEGIN_RE + r"\n(.*?)" + re.escape(BLOCK_END), cur, re.S)
                if not mm: st, note = "APPEND", "file exists without managed block (user content preserved)"
                else:
                    recorded = m["blocks"].get(str(dest))
                    inner = mm.group(1)
                    if inner == text and BLOCK_BEGIN in cur: st, note = "IN_SYNC", ""
                    elif inner == text or recorded and sha(inner.encode()) == recorded["block_sha256"]: st, note = "UPDATE", ""
                    else: st, note = "CONFLICT", "managed block was edited by hand"
            blocks.append((h, dest, text, full, st, note))
    merges = []
    for h, dest, fn in json_targets(hosts, only):
        existing = json.loads(dest.read_text(encoding="utf-8")) if dest.exists() else {}
        merged = fn(existing)
        st = "IN_SYNC" if merged == existing else ("CREATE" if not dest.exists() else "MERGE")
        diff = json_diff(existing, merged, dest.name) if st != "IN_SYNC" else ""
        merges.append((h, dest, merged, st, diff))
    return items, blocks, merges, problems


def report(items, blocks, merges, problems):
    from collections import Counter
    c = Counter((i.host, i.kind, i.state) for i in items)
    print("== files =="); [print(f"  {h:12} {k:7} {s:9} x{n}") for (h, k, s), n in sorted(c.items())]
    print("== instruction blocks =="); [print(f"  {h:12} {d}  {st} {n}") for h, d, _, _, st, n in blocks]
    print("== settings/hook merges ==")
    for h, d, _, st, diff in merges:
        print(f"  {h:12} {d}  {st}")
        if diff:
            print(diff.rstrip("\n"))
    for i in items:
        if i.state == "CONFLICT": print(f"  CONFLICT {i.dest}: {i.note}")
    for n, e in problems: print(f"  INVALID  {n}: {'; '.join(e)}")
    for n, w in dict.fromkeys(WARNINGS): print(f"  warning  {n}: {w}")


def apply(items, blocks, merges, m):
    stamp = time.strftime("%Y%m%d-%H%M%S"); done = {"written": 0, "backed_up": 0, "skipped": 0}
    for it in items:
        if it.state in ("CONFLICT", "IN_SYNC"):
            done["skipped"] += it.state == "CONFLICT"; continue
        data = it.data()
        if it.state == "UPDATE":
            if backup(it.dest, stamp): done["backed_up"] += 1
        if it.state in ("CREATE", "UPDATE"):
            atomic_write(it.dest, data); done["written"] += 1
        m["files"][str(it.dest)] = {"host": it.host, "kind": it.kind, "component": it.component, "src": str(it.src or "generated"),
                                    "src_sha256": sha(data), "dest_sha256": sha(data), "installed_at": now(), "platform_version": VERSION}
    for h, dest, text, full, st, note in blocks:
        if st in ("CONFLICT", "IN_SYNC"): continue
        if st == "CREATE": newtxt = full
        elif st == "APPEND":
            backup(dest, stamp); cur = dest.read_text(encoding="utf-8"); newtxt = cur.rstrip("\n") + "\n\n" + full
        else:
            backup(dest, stamp); cur = dest.read_text(encoding="utf-8")
            newtxt = re.sub(BLOCK_BEGIN_RE + r".*?" + re.escape(BLOCK_END) + r"\n?", lambda _: full, cur, flags=re.S)
        atomic_write(dest, newtxt.encode("utf-8")); done["written"] += 1
        m["blocks"][str(dest)] = {"host": h, "block_sha256": sha(text.encode()), "installed_at": now(), "platform_version": VERSION}
    for h, dest, merged, st, _diff in merges:
        if st == "IN_SYNC": continue
        if st == "MERGE":
            if backup(dest, stamp): done["backed_up"] += 1
        atomic_write(dest, (json.dumps(merged, indent=2, ensure_ascii=False) + "\n").encode("utf-8")); done["written"] += 1
        m["merges"][str(dest)] = {"host": h, "merged_sha256": sha(json.dumps(merged, sort_keys=True).encode()), "installed_at": now(), "platform_version": VERSION}
    save_manifest(m)
    print(f"applied: {done}  backups under {BACKUP_ROOT / ('sync-' + stamp)}")


def remove_hooks(hosts, from_backup, m):
    stamp = time.strftime("%Y%m%d-%H%M%S")
    targets = []
    if "claude" in hosts: targets.append(("claude", CLAUDE["settings"], remove_claude_hook))
    if "antigravity" in hosts: targets.append(("antigravity", AGY["hooks"], remove_agy_hook))
    bdir = None
    if from_backup:
        broot = BACKUP_ROOT.resolve()
        cand = Path(from_backup).resolve()
        try:
            cand.relative_to(broot)
        except ValueError:
            print(f"ERROR: --from-backup path must be inside backup root {broot}")
            return 2
        if not cand.exists() or not cand.is_dir():
            print(f"ERROR: backup directory not found: {cand}")
            return 2
        bdir = cand
    changed = 0
    for h, dest, fn in targets:
        if not dest.exists():
            continue
        existing = json.loads(dest.read_text(encoding="utf-8"))
        if bdir is not None:
            try: rel = dest.relative_to(HOME)
            except ValueError: rel = Path(dest.drive.replace(":", "")) / Path(*dest.parts[1:])
            bfile = (bdir / rel).resolve()
            try:
                bfile.relative_to(broot)
            except ValueError:
                print(f"ERROR: backup file resolves outside backup root: {bfile}")
                return 2
            if not bfile.exists():
                continue
            if h == "antigravity" and _has_protected_flag(existing.get(HOOK_NAME)):
                continue
            c_hooks = existing.get("hooks") if isinstance(existing, dict) else None
            c_pre = c_hooks.get("PreToolUse") if isinstance(c_hooks, dict) else None
            if h == "claude" and isinstance(c_pre, list) and any(_has_protected_flag(e) for e in c_pre):
                continue
            new_obj = json.loads(bfile.read_text(encoding="utf-8"))
            if not isinstance(new_obj, dict):
                print(f"ERROR: backup JSON must be an object: {bfile}")
                return 2
        else:
            new_obj = fn(existing)
        if new_obj == existing:
            continue
        diff = json_diff(existing, new_obj, dest.name)
        print(f"== remove/restore {h}: {dest} ==")
        if diff:
            print(diff.rstrip("\n"))
        backup(dest, stamp)
        atomic_write(dest, (json.dumps(new_obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        if not _entry_has_gate(new_obj):
            m["merges"].pop(str(dest), None)
        changed += 1
    if changed == 0:
        print("nothing to remove")
        return 0
    save_manifest(m)
    print(f"removed/restored {changed} file(s); backups under {BACKUP_ROOT / ('sync-' + stamp)}")
    return 0


def verify(m):
    bad = []
    for d, rec in m["files"].items():
        if not Path(d).exists(): bad.append((d, "missing")); continue
        if fsha(d) != rec["dest_sha256"]: bad.append((d, "hash differs from install record"))
    for d, rec in m["blocks"].items():
        p = Path(d)
        mm = re.search(BLOCK_BEGIN_RE + r"\n(.*?)" + re.escape(BLOCK_END), p.read_text(encoding="utf-8"), re.S) if p.exists() else None
        if not mm or sha(mm.group(1).encode()) != rec["block_sha256"]: bad.append((d, "managed block missing or altered"))
    for d, rec in m["merges"].items():
        p = Path(d)
        if not p.exists(): bad.append((d, "missing")); continue
        txt = p.read_text(encoding="utf-8")
        if GATE_MARK not in txt: bad.append((d, "safety hook entry not found"))
        else: bad += [(d, f"hook uses a Python that does not exist: {x}; run --apply") for x in missing_hook_python(json.loads(txt))]
    print(f"verified {len(m['files'])} files, {len(m['blocks'])} blocks, {len(m['merges'])} merges: {'OK' if not bad else str(len(bad)) + ' problem(s)'}")
    for d, why in bad: print("  PROBLEM:", d, "-", why)
    return 1 if bad else 0


def status(m):
    by = {}
    for d, rec in m["files"].items(): by.setdefault((rec["host"], rec["kind"]), []).append(rec["component"])
    print(f"platform version {VERSION}; manifest {MANIFEST}")
    for (h, k), comps in sorted(by.items()): print(f"  {h:12} {k:7} {len(set(comps))} components, {len(comps)} files")
    print(f"  instruction blocks: {len(m['blocks'])}   settings/hook merges: {len(m['merges'])}")
    items, blocks, merges, problems = plan(["claude", "antigravity"], set(), m)
    stale = [i for i in items if i.state in ("UPDATE", "CREATE")]
    print(f"  outdated or not yet installed files: {len(stale)}   conflicts: {sum(i.state == 'CONFLICT' for i in items)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    for f in ("--dry-run", "--apply", "--verify", "--status", "--remove"): g.add_argument(f, action="store_true")
    ap.add_argument("--host", default="all", choices=["all", "claude", "antigravity"])
    ap.add_argument("--only", default="", help="comma list: rules,instructions,safety,skills,agents")
    ap.add_argument("--from-backup", default="", help="restore host JSON files from a backup dir inside BACKUP_ROOT (with --remove)")
    a = ap.parse_args()
    hosts = ["claude", "antigravity"] if a.host == "all" else [a.host]
    only = {x for x in a.only.split(",") if x}
    m = load_manifest()
    if a.verify: return verify(m)
    if a.status: status(m); return 0
    if a.remove: return remove_hooks(hosts, a.from_backup or None, m)
    mak_local.load_or_exit()
    if not mak_local.configured():
        print(mak_local.setup_hint())
        if a.apply: return 2
    items, blocks, merges, problems = plan(hosts, only, m)
    report(items, blocks, merges, problems)
    if a.dry_run: print("dry run: nothing written"); return 0
    if problems: print("refusing to apply invalid components (they are skipped); fix and rerun")
    apply(items, blocks, merges, m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
