# Security model

## Defense in depth for commit/push/release
1. **Rules text** (CLAUDE.md block, GEMINI.md block, rules/global-git-safety.md): advisory.
2. **Claude Code permission rules** (`~/.claude/settings.json` -> `permissions.ask`): ~120 ask rules incl. mid-command wildcards (`git * push*`) because `Bash(git push *)` does NOT match `git -C . push`. Edit/Write on safety files also asks. No allow rule auto-approves commit/push/PR.
3. **PreToolUse gate** (`tools/git-safety-gate.py`, both hosts): tokenizer-based classifier: global git options (`-C`, `-c`, `--git-dir`), wrappers (`env`, `sudo`, `timeout`, `nohup`, `xargs`, `find -exec`), shells (`bash -c`, `cmd /c`, `powershell -Command`, `wsl`), PowerShell call/`iex`/encoded commands, command substitution, `gh` write verbs, `gh api` non-GET, publish/deploy CLIs, mutating MCP tools. Unclassifiable input fails SAFE to approval. Claude: `permissionDecision: ask`; Antigravity: `force_ask`.
4. **Tests**: `tools/tests/test_git_safety_gate.py` (226 classification cases, 12 hook-payload tests, disposable-repo test) and `test_sync.py` (15 sandbox tests).

## Known limits (honest)
- Not an OS sandbox. A user-approved prompt executes. A human can approve by mistake.
- Gate/hook failure modes: if Python is unavailable the hook errors and the host proceeds (Claude `onFailure: block` needs v2.1.295+); the permission `ask` rules remain as layer 2. Claude's own docs say hooks `if` matching is best-effort and permission rules are the hard control.
- Obfuscation beyond the parser (e.g. commands assembled at runtime inside scripts, `python script.py` that shells out to git) cannot be fully classified; script names that look like deploy/release/publish/push are gated, others are not.
- Antigravity: with an eager auto-execution policy in `config.json` the hook is the only prompt; it returns `force_ask` for git mutations but the IDE hook behaviour was verified only with simulated payloads, not inside a live IDE session. Verify once: ask Antigravity to run `git -C <scratch repo> push --dry-run` and confirm the prompt.
- Subagents: Claude runs settings hooks inside subagents (documented); Antigravity subagent behaviour not verified.
- The safety files are protected by ask rules and the gate, not by file ACLs. `attrib +R` on `tools/git-safety-gate.py`, `rules/global-git-safety.md` and `hosts/` is an optional extra the owner can apply.

## Third-party code
Treated as untrusted until reviewed. Reviews recorded in references/<source>/SOURCE.json and registry/adoption-register.json. Installers/hooks of external projects are never run by the platform.

## Where the gate asks
The setup answer `ask_before_commit` is a folder, `everywhere` or `nowhere`. If the profile is missing or cannot be read, the gate asks everywhere. "Office folder" below means the folder from that answer.

## Owner policy 2026-12-23 (replaces every older statement about approval prompts here)
The gate asks only when a commit, push or pull request runs inside the office folder. All other questions were removed, also for edits of the safety files. It still blocks silently: secret files, the hold-out list, the platform's `state/` folder. Known limits: git aliases, scripts that commit internally and unknown tools are not recognised.
