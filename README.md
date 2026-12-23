# mak — AI Engineering Platform

[![CI](https://github.com/Muhammad-Abrar-Khan/mak-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Muhammad-Abrar-Khan/mak-platform/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Hosts](https://img.shields.io/badge/Hosts-Claude%20Code%20%7C%20Google%20Antigravity-111827)
![Dependencies](https://img.shields.io/badge/Core%20Dependencies-stdlib%20only-2ea44f)

**`mak` gives your AI coding tool a fixed way of working.** You write a task in your own words. The AI picks the right skills, does the work, proves it, lets a second agent review it and tells you what is left. The same rules then apply in every project and every AI tool you use.

Works with **Claude Code** and **Google Antigravity** (skills, agents, rules and a safety gate) and, as instructions only, with **Codex, Copilot, Cline, Continue, OpenCode and Rovo Dev**.

**Contents:** [Start in 5 minutes](#start-in-5-minutes) · [What do I write?](#what-do-i-write) · [Daily use](#daily-use) · [Change or add things](#change-or-add-things) · [Update](#update) · [Remove](#remove) · [Problems](#problems) · [Reference](#why-use-this)

> **Roman Urdu:** mukammal guide [`docs/PLAYBOOK.md`](docs/PLAYBOOK.md) mein hai. Mukhtasar: repo clone karein, folder apne AI tool mein kholein, likhein **"set up mak"**, sawalon ke jawab dein, phir kisi bhi project mein apna kaam likhein.

---

## Start in 5 minutes

**You need:** [Git](https://git-scm.com/downloads), [Python 3.12 or newer](https://www.python.org/downloads/) (check with `python --version`) and one of the AI tools above.

**1. Get it.** Put it in a folder where it can stay; your tools will point to it.

```bash
git clone https://github.com/Muhammad-Abrar-Khan/mak-platform.git
cd mak-platform
```

**2. Set it up.** Choose one way:

- **Let the AI do it (easiest):** open this folder in Claude Code or Antigravity and write:

  > set up mak

  It asks you the questions below, shows what will change and installs after your yes.

- **Or do it yourself in the terminal:**

  ```bash
  python tools/mak-setup.py            # asks the questions
  python tools/sync.py --dry-run       # shows what would change, writes nothing
  python tools/sync.py --apply         # installs into Claude Code and Antigravity
  python tools/mak-everywhere.py --apply   # only for Codex, Copilot, Cline, Continue, OpenCode, Rovo Dev
  ```

  On macOS and Linux write `python3` if `python` does not exist.

| It asks for | Example | If you press Enter |
|---|---|---|
| your name | Sara | "the owner" |
| language of the replies | English | the language you write in |
| your technologies | Next.js, SQL | read from each project |
| what you work on | client sites and my shop | "the owner's projects" |
| where to ask before commit and push | `everywhere`, `nowhere` or a folder such as `D:/Work/Clients` | everywhere |
| folder for private notes | `D:/Notes` | `local/notes` in this folder |
| folder for the shared project files | `D:/AI/history` | `.mak/history` in your home folder |
| folder for temporary files | `D:/AI/temp` | `.mak/scratch` in your home folder |
| words that must never be published | client names, employer | none |

Your answers stay in `local/profile.json` on your computer. Git ignores that folder and nothing is sent anywhere.

**3. Check it.**

```bash
python tools/sync.py --verify        # must end with OK
```

**4. Use it.** Open a **new** session in any project and write a task. That is all: `/mak` starts by itself.

Your existing settings are kept: every replaced file is backed up in `.backups/` first, and a file you changed yourself is reported as `CONFLICT` and left alone.

---

## What do I write?

Normal sentences. You do not need to know the names of the skills.

| You want to | Write, for example |
|---|---|
| fix a bug | `the login page shows an error after the second try, find the cause and fix it` |
| build something new | `add a contact form with validation and tests` |
| have code reviewed | `review my changes before I commit` |
| check a website | `smoke test https://uat.example.com and compare it with https://www.example.com` |
| check security | `can someone get into this API? check it and fix what you find` |
| improve speed or SEO | `why is this site slow on phones and not found on Google?` |
| understand a project | `explain this repository: how it is built, started and tested` |
| build from a design | `turn this Figma frame into a component` |
| finish a long list | `do every row of this sheet and show me proof for each one` |
| write a document or post | `write a proposal for this project` |

**Tips**
- Say what the result should be, not how to do it.
- Several wishes in one message are fine. Each one appears in the report as done, not done or blocked.
- Write `no-mak` in a message when you want a plain answer without all this.
- Every bigger answer ends with **Manual Steps Needed From You**: what only you can do.

---

## Daily use

1. Open the project in your AI tool and write the task.
2. The AI reads the project, plans, works, tests and has another agent review it.
3. Read the short report: done, problem and fix, what is left.
4. Where you asked for it in the setup, it stops before commit, push and pull requests. Everywhere it pushes and deploys only when you say so.
5. Next time, in any of your AI tools, it goes on where it stopped: all tools share one file per project.

---

## Change or add things

| I want to | Do this |
|---|---|
| see my answers | `python tools/mak-setup.py --show` |
| change an answer | `python tools/mak-setup.py --set languages=English`, then `python tools/sync.py --apply` |
| teach it facts about my own projects | put a Markdown file in `local/overlay/skills/<skill>/references/`, then `sync.py --apply`. It stays on your computer |
| keep a list of open work | Markdown files in the `tasks` folder inside your notes folder |
| change the rules | edit `rules/`, then `sync.py --apply` |
| add a skill | a new folder with `SKILL.md` in `skills/`, see [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| publish my own version | [Sharing your own version](#sharing-your-own-version) |

## Update

```bash
git pull
python tools/sync.py --dry-run
python tools/sync.py --apply
```

Your answers and private files in `local/` are not touched.

## Remove

```bash
python tools/mak-everywhere.py --remove   # Codex, Copilot, Cline, Continue, OpenCode, Rovo Dev
python tools/sync.py --remove             # takes the safety gate out of Claude Code and Antigravity
```

Then, by hand: in `~/.claude/settings.json` delete the `UserPromptSubmit` entry with `mak-prompt-hook.py`; in `~/.claude/CLAUDE.md` and `~/.gemini/GEMINI.md` delete the block between `BEGIN AI-ENGINEERING-PLATFORM` and `END AI-ENGINEERING-PLATFORM`. The installed files are listed in `registry/installed-components.json`; `sync.py` never deletes them for you. Do this **before** you delete or move this folder.

## Problems

| You see | Do this |
|---|---|
| `SETUP NEEDED` | run `python tools/mak-setup.py` |
| `mak needs Python 3.12 or newer` | install a newer Python, open a new terminal |
| `python` is not found | use `python3`; on Windows reinstall Python with "Add to PATH" |
| `CONFLICT` | you or another tool changed that file. Compare it, then keep yours or delete it and run `--apply` again |
| nothing happens in a session | open a new session; run `python tools/sync.py --verify` |
| hook error after a Python update, or after moving this folder | run `python tools/sync.py --apply` |
| it asks too often or too rarely | `python tools/mak-setup.py --set ask_before_commit=everywhere` (or `nowhere`, or a folder) |

Something else? [Open an issue](https://github.com/Muhammad-Abrar-Khan/mak-platform/issues). Do not paste passwords or client data there.

---

## Why Use This?

Most AI coding setups drift over time: prompts live in random chat histories, rules get copied into every repo, and safety relies purely on asking the model to behave.

**`mak` solves that by giving you:**

- **One canonical repo → multiple hosts:** Maintain skills, workflows, agents, and rules once in neutral Markdown; `tools/sync.py` generates host-specific files for **Claude Code** (`~/.claude/`) and **Google Antigravity** (`~/.gemini/`) with SHA-256 ownership tracking and atomic writes.
- **Deterministic skill routing (`/mak`):** Instead of dumping dozens of instructions into every prompt, `tools/mak-registry.py` runs a local two-stage BM25 + rerank router to shortlist the top matching skills (with confidence thresholds and token estimates).
- **Defense-in-depth safety gates:** Global policy rules and a tokenizer-based `PreToolUse` hook (`tools/git-safety-gate.py`) stop for your yes before commit, push and pull requests where you chose it, and block reading secret files. *(Honest caveat: this is **not** an OS sandbox—see [Security & Honest Limits](#security--honest-limits).)*
- **Zero-dependency core tooling:** All core scripts in `tools/` use the Python standard library only.
- **Safe third-party vendoring:** External skills (ECC, Anthropic Skills, Security-Gate-Skill, etc.) are pinned by commit SHA, audited, and tracked with provenance—never installed via unreviewed remote scripts.
- **Non-destructive sync & rollback:** `sync.py` never deletes files, skips unmanaged/user-modified files as `CONFLICT`, and creates timestamped backups before every replacement.

---

## Architecture

```mermaid
flowchart LR
    Repo["mak Repository<br/>(rules / skills / workflows / agents)"]
    Sync["tools/sync.py<br/>(hash-tracked, atomic, backup-first)"]
    Claude["Claude Code<br/>~/.claude/{rules,skills,agents,CLAUDE.md,settings.json}"]
    Agy["Google Antigravity<br/>~/.gemini/{GEMINI.md,config/skills,plugins,hooks.json}"]
    Router["tools/mak-registry.py<br/>(BM25 + rerank router)"]
    Gates["Safety & Policy Tools<br/>git-safety-gate.py · outbound-gate.py<br/>policy-check.py · mak_secretscan.py"]

    Repo --> Sync
    Sync --> Claude
    Sync --> Agy
    Repo --> Router
    Claude --> Gates
    Agy --> Gates
```

---

## Using `/mak` in a Project

Once synced, open any project folder in Claude Code or Google Antigravity and describe your task normally—or invoke `/mak` directly:

- `"/mak audit this Next.js app for SEO, performance, and security"`
- `"/mak fix the failing tests in this .NET 8 API and get an independent review"`
- `"/mak smoke test https://uat.example.com and compare with https://www.example.com"`

You can also onboard a project with machine-local ignore entries (`.git/info/exclude`) without modifying tracked files:

```bash
# Dry run (default — changes nothing)
python tools/onboard-project.py /path/to/your/project

# Apply .git/info/exclude block only
python tools/onboard-project.py /path/to/your/project --apply

# Optional explicit opt-ins for tracked files
python tools/onboard-project.py /path/to/your/project --apply --repo-map --pre-commit
```

---

## Component Inventory

Verified directly against this repository:

| Category | Count | Location | Highlights |
|---|---:|---|---|
| **Core Skills** | 18 | `skills/` | `mak`, `work-router`, `tdd-workflow`, `independent-code-review`, `debugging-and-root-cause`, `dotnet-enterprise-engineering`, `nextjs-typescript-engineering`, `database-engineering`, `backend-performance`, `api-security-audit`, `devsecops`, `cms-content-modeling`, `umbraco-delivery-conventions`, `sitecore-helix-unicorn`, `deployment-environments-and-edge`, `web-qa`, `engineering-rubrics`, `doc-coauthoring` |
| **Workflow Skills** | 7 | `workflows/` | `feature-delivery`, `bugfix-and-debugging`, `figma-to-component`, `qa-smoke-and-compare`, `release-readiness`, `repository-onboarding`, `security-assessment` |
| **Custom Agents** | 13 | `agents/` | `planner`, `principal-architect`, `code-explorer`, `dotnet-backend-architect`, `csharp-reviewer`, `typescript-reviewer`, `database-reviewer`, `performance-reviewer`, `security-reviewer`, `qa-tdd-engineer`, `umbraco-specialist`, `sitecore-specialist`, `web-qa-tester` |
| **Global Rules** | 7 | `rules/` | `global-git-safety`, `security-first`, `privacy-and-secrets`, `data-governance`, `engineering-standards`, `agent-orchestration`, `external-actions` |
| **Core CLI Tools** | 22+ | `tools/` | `sync.py`, `mak-registry.py`, `mak-ledger.py`, `mak-project-report.py`, `mak-everywhere.py`, `git-safety-gate.py`, `mak_secretscan.py`, `outbound-gate.py`, `policy-check.py`, `mak-approve.py`, `skill-lint.py`, `skill-telemetry.py`, `skill-evolve.py`, `verify-installation.py`, `onboard-project.py`, `build-capability-map.py`, `vendor-external.py`, `storage-audit.py`, `backup-config.py`, `install-security-tools.py`, `audit-repositories.py`, `mak-setup.py`, `mak-share.py` |
| **Capability Coverage** | 164 specializations | `docs/CAPABILITY-MAP.md` | 56 covered, 65 partial, 43 gaps across 15 domains (**54% weighted**) — computed by `tools/build-capability-map.py` |

*(Plus vendored external skills and agents tracked under `references/`—99 core items indexed in total by `tools/mak-registry.py check`.)*

---

## Repository Structure

```text
.
├── agents/                 # Neutral custom subagent definitions (13)
├── config/                 # Owner-editable policies (e.g. outbound-policy.json)
├── docs/                   # Architecture, install, security, sync, ADRs, /mak docs, Playbook
│   ├── adr/                # Architecture Decision Records
│   └── mak/                # /mak status
├── local/                  # Your answers, notes and private skill files (ignored by git)
├── hosts/                  # Host-specific templates (Claude Code & Antigravity)
├── references/             # Pinned, reviewed third-party components (+ SOURCE.json)
├── registry/               # Generated indexes, capability map, approved sources
├── router/                 # Router configuration (aliases, etc.)
├── rules/                  # Short always-on global rules (7)
├── schemas/                # JSON schemas (subagent handoff, progress state, skill patches)
├── skills/                 # Core custom skills & /mak knowledge modules (18)
├── templates/              # Project context, repo map, pre-commit & CI templates
├── tests/                  # Routing evaluation harness
├── tools/                  # Zero-dependency Python CLI tools & automated tests
│   ├── optional/           # Optional helper scripts (image/SEO/secret audits)
│   ├── tests/              # Unit & security regression tests
│   └── webqa/              # Browser smoke-test & visual compare utility (Node.js)
└── workflows/              # Multi-step orchestration skills (7)
```

---

## Everyday Commands

| Task | Command |
|---|---|
| First setup, or change an answer | `python tools/mak-setup.py`, `--show`, `--set key=value` |
| Look for private facts before you share | `python tools/mak-share.py check` |
| Preview sync changes | `python tools/sync.py --dry-run` |
| Apply sync changes | `python tools/sync.py --apply` |
| Verify installed hashes | `python tools/sync.py --verify` |
| Sync status summary | `python tools/sync.py --status` |
| Route a task to skills | `python tools/mak-registry.py route "<task>"` |
| Route a list of asks | `python tools/mak-registry.py route --file asks.txt` |
| Track every row of a sheet | `python tools/mak-ledger.py init <ledger.csv> <sheet.xlsx>`, then `next`, `set`, `status` |
| Report required checks | `python tools/mak-project-report.py --type ecommerce --project <path> --evidence <file.json>` |
| Switch `/mak` on in other AI tools | `python tools/mak-everywhere.py --status`, then `--apply` |
| Check registry & frontmatter | `python tools/mak-registry.py check` |
| Fingerprint a project | `python tools/mak-registry.py project <path>` |
| Lint skills & scan for injection | `python tools/skill-lint.py --summary` |
| Verify capability map | `python tools/build-capability-map.py --check` |
| Verify host installation | `python tools/verify-installation.py` |
| Onboard a repo (dry-run) | `python tools/onboard-project.py <path>` |
| Audit disk usage (read-only) | `python tools/storage-audit.py` |
| Scan a file/dir for secrets | `python tools/mak_secretscan.py <path>` |

---

## Running Tests

Core tests use Python's standard library (`unittest` + standalone routing test runner):

```bash
# 1. Registry & routing tests (51 checks)
python tools/tests/test_mak_registry.py

# 2. Safety gate, sync, secret scan, governance, telemetry & phase B tests
#    (excludes standalone test_mak_registry.py)
python -c "import pathlib, sys, unittest; loader = unittest.TestLoader(); suite = unittest.TestSuite(); [suite.addTests(loader.discover('tools/tests', pattern=p.name)) for p in sorted(pathlib.Path('tools/tests').glob('test_*.py')) if p.name != 'test_mak_registry.py']; res = unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(0 if res.wasSuccessful() else 1)"
```

> **Note:** `tools/tests/test_mak_registry.py` is a standalone script that calls `sys.exit(0)` on completion, so run it directly as shown above.

Run static checks:

```bash
python tools/mak-registry.py check
python tools/build-capability-map.py --check
python tools/skill-lint.py --summary
```

---

## Adapting This Repo for Your Own Use

If you fork or clone `mak` for your own machine/team, run the setup above and then review:

1. **Backup directory:** Set the `AI_PLATFORM_BACKUPS` environment variable if you don't want the default (`.backups`, ignored by git).
2. **Global rules:** Tailor `rules/` and `hosts/` if the setup questions do not cover your workflow.
3. **Outbound communication policy:** Edit `config/outbound-policy.json` to add your allowed domains, phone numbers, and channel word caps.
4. **Private knowledge:** Put notes about your own or your clients' solutions in `local/overlay/skills/<skill>/references/`. They are installed with the skill on this machine and never committed.
5. **Optional skills:** Remove or skip skills you don't use (e.g., CMS-specific skills) to reduce host context overhead.

### Sharing your own version

`python tools/mak-share.py check` compares the files with your private words and folders, and looks for secrets. It finds what it is told to look for, so keep `private_words` complete and read the diff as well.

Deleting a line does not remove it from the git history. If private facts were ever committed, publish a snapshot without that history to a new, empty repository:

```bash
python tools/mak-share.py check --history main    # is the history clean?
python tools/mak-share.py snapshot public --email <your GitHub noreply address>   # HEAD's files as a separate branch
git push <new-remote> public:main
```

---

## Security & Honest Limits

This repository follows a **defense-in-depth** approach for AI coding assistants:

1. **Advisory policy rules** in `CLAUDE.md` / `GEMINI.md` and `rules/global-git-safety.md`
2. **Tokenizer-based `PreToolUse` gate** (`tools/git-safety-gate.py`): asks before commit, push and pull requests where the setup says so, and blocks reading secret files. Deploys and other commands are covered by the rules only

**What it is NOT:**
- **Not an OS sandbox:** If a human approves a prompt, the command executes.
- **Not immune to runtime obfuscation:** Arbitrary scripts or runtime-assembled commands cannot be statically classified with 100% certainty.
- **Host-dependent:** Live runtime hook enforcement differs between Claude Code and Google Antigravity; see [`docs/security-model.md`](docs/security-model.md) for verified vs. unverified behavior.

To report a security issue, see [`SECURITY.md`](SECURITY.md).

---

## Documentation Map

| Document | Purpose |
|---|---|
| [`docs/installation-guide.md`](docs/installation-guide.md) | Step-by-step setup for a fresh machine |
| [`docs/architecture.md`](docs/architecture.md) | Layered architecture and design principles |
| [`docs/synchronization.md`](docs/synchronization.md) | Ownership tracking, conflict handling, backups, and rollback |
| [`docs/security-model.md`](docs/security-model.md) | Defense-in-depth safety model and honest limits |
| [`docs/CAPABILITY-MAP.md`](docs/CAPABILITY-MAP.md) | Computed coverage across 15 domains / 164 specializations |
| [`docs/mak/README.md`](docs/mak/README.md) | `/mak` orchestrator status, scoring details, and caveats |
| [`docs/PLAYBOOK.md`](docs/PLAYBOOK.md) | Everyday usage guide (Roman Urdu) |
| [`docs/adr/`](docs/adr/) | Architecture Decision Records |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | How to add skills, agents, workflows, and run checks |
| [`SECURITY.md`](SECURITY.md) | Vulnerability reporting and security boundaries |
| [`CHANGELOG.md`](CHANGELOG.md) | Project milestones and changes |

---

## Third-Party Attribution & License

Vendored components under `references/` remain under their original licenses and pinned commits (tracked in `registry/approved-sources.json` and each folder's `SOURCE.json`):

| Source | License | Pinned Scope |
|---|---|---|
| [`affaan-m/ECC`](https://github.com/affaan-m/ECC) | MIT | 26 skills, 4 agents (`v2.2.3`) |
| [`anthropics/skills`](https://github.com/anthropics/skills) | Apache-2.0 | `webapp-testing`, `frontend-design`, `theme-factory` |
| [`mtalhaamin/Security-Gate-Skill`](https://github.com/mtalhaamin/Security-Gate-Skill) | MIT | `security-gate` |
| [`WordPress/agent-skills`](https://github.com/WordPress/agent-skills) | GPL-2.0-or-later ([full text](references/wordpress-agent-skills/COPYING)) | 9 skills, unmodified |
| [`coreyhaines31/marketingskills`](https://github.com/coreyhaines31/marketingskills) | MIT | 8 skills |
| [`umbraco/Umbraco-CMS-Backoffice-Skills`](https://github.com/umbraco/Umbraco-CMS-Backoffice-Skills) | MIT (per its README) | 10 skills |

> **Original platform code:** Licensed under the [MIT License](LICENSE). Third-party vendored components under `references/` remain under their own licenses listed above. If you redistribute them, keep their licence files; the WordPress skills stay under GPL-2.0-or-later. The roadmap.sh topics in `engineering-rubrics` are links only, because that content may not be republished.

---

## Contributing

Contributions—new skills, routing improvements, documentation fixes, and bug reports—are welcome! Please read [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) before opening a pull request.
