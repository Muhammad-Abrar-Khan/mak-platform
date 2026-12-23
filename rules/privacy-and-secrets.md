# Privacy and Secrets

- Never read, print, copy or summarize the values of `.env*`, `*.pem`, `*.key`, credential stores, token files, or connection strings. Refer to them by path and key name only.
- If a secret is found in source, report its location and key name and recommend rotation. Do not repeat the value.
- Do not send private code or data to external services (including web fetch, MCP, uploads) without explicit authorization.
- Keep machine-local AI configuration (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `.claude/`, `.agents/`) out of shared repositories unless the user asks; use `.git/info/exclude` for local-only files.
- Telemetry: prefer tools and settings that keep metrics off (for example Semgrep `--metrics=off`).
