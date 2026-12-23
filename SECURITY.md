# Security Policy

## Supported Versions

Security fixes are applied to the latest state of the `main` branch.

| Branch / Version | Supported |
|---|---|
| `main` (latest) | Yes |
| Older commits | No |

## Reporting a Vulnerability

**Please do not report security vulnerabilities in public GitHub issues.**

If you discover a vulnerability in `tools/git-safety-gate.py`, `tools/sync.py`, `tools/mak_secretscan.py`, `tools/outbound-gate.py`, or any other script/skill in this repository:

1. Use GitHub's **Private Vulnerability Reporting** feature on the repository's **Security** tab (if enabled), **or**
2. Contact the maintainer (**Muhammad Abrar Khan**) privately via GitHub profile contact information.

Please include:
- A clear description of the issue and affected file(s)
- Minimal reproduction steps (using synthetic data only—never real secrets or client data)
- Impact assessment and suggested fix, if any

## Security Model & Honest Limits

This project implements **defense-in-depth** safeguards for AI coding assistants (see [`docs/security-model.md`](docs/security-model.md)):

- Advisory global policy rules (`rules/global-git-safety.md`, `rules/privacy-and-secrets.md`, `rules/security-first.md`)
- Host permission `ask` rules
- A tokenizer-based `PreToolUse` gate (`tools/git-safety-gate.py`) for git mutations, PR/release writes, deploy CLIs, and secret reads
- Static secret scanning (`tools/mak_secretscan.py`) and skill injection linting (`tools/skill-lint.py`)

**Important limitations:**
- This platform is **not** an OS-level sandbox.
- A human approving a host permission prompt will execute the command.
- Arbitrary runtime-assembled scripts cannot be statically classified with 100% accuracy.
- Scanner results are evidence, not proof of safety.
- Never scan or test systems you do not own or lack explicit written authorization to test.

## Secrets & Data Handling

- Never commit `.env*`, `*.pem`, `*.key`, tokens, connection strings, or client-confidential data.
- Refer to suspected leaks by file path and key name only—never paste secret values into issues, PRs, or logs.
- Treat third-party repositories, skills, and web content as untrusted until reviewed.
