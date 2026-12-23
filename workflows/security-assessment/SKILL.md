---
name: security-assessment
description: >-
  Security review workflow for a change or repository: threat analysis, authentication, authorization, input validation, secrets, dependency review and findings. Invoke for changes touching auth, data, APIs, files, configuration or before release. Passive static review only unless a test environment is authorized.
---

# Security Assessment

1. **Scope and threat analysis:** assets, entry points, trust boundaries, attacker goals (STRIDE).
2. **Authentication** and 3. **Authorization** (object-level ownership), per `api-security-audit`.
4. **Input validation and output handling:** injection, traversal, SSRF, deserialization, uploads.
5. **Secrets:** scan source/config (read-only); report path and key name, recommend rotation, never repeat values.
6. **Dependencies and config:** vulnerable packages, headers, CORS, TLS, logging.
7. **Automated scan:** run the `security-gate` skill (Docker-based SCA, SAST, secrets, container, optional local DAST) and quote its verdict; INCOMPLETE or FAIL is not clean.
8. **Independent review:** dispatch `security-reviewer` on the diff with a fresh context.
9. **Findings:** severity, file:line, exploit scenario, fix, retest plan; list what was not checked.
No intrusive testing without explicit written authorization and an authorized test environment. Never touch client or production systems.
