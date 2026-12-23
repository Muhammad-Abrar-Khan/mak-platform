---
name: api-security-audit
description: >-
  Audits REST, GraphQL and web API code for authentication, authorization (object-level ownership), input validation, rate limiting, headers, secrets and OWASP API Top 10 issues. Use when writing or reviewing endpoints, auth middleware, token handling, file upload or data access.
---

# API Security Audit

Work from the diff or the endpoint list. For each endpoint answer: who can call it, what do they own, what input is trusted.

## Checklist
1. **AuthN:** standard mechanism (JWT/OIDC/cookie), no Basic Auth, token validation (issuer, audience, expiry, signature), login throttling, secure session cookies (HttpOnly, Secure, SameSite).
2. **AuthZ (BOLA/IDOR):** every route taking an id verifies the caller may access *that object*; function-level checks on admin routes; no client-supplied user/tenant ids trusted.
3. **Input:** validate type, length, range and allow-lists server-side; parameterized queries; reject unexpected fields (mass assignment); safe file handling (type, size, path traversal, store outside web root).
4. **Output:** encode for context; do not leak stack traces, internal ids or excess fields.
5. **Abuse:** rate limiting and quotas, pagination limits, request size limits.
6. **Transport/headers:** HTTPS + HSTS, strict CORS (no wildcard with credentials), CSP and security headers, directory listing off.
7. **Secrets:** none in source/config committed; rotation noted when found; never print values.
8. **SSRF/redirects:** allow-list outbound targets; validate redirect URLs.
9. **Logging:** security events logged, sensitive data not.
10. **Dependencies:** known-vulnerable packages (SCA) and framework patch level.

## Output
Findings as: severity, file:line, exploit scenario, fix. State what was **not** checked. Scanners (Semgrep, Sonar) are evidence, not proof. Test only systems you are authorized to test; never probe production or client systems.
Rubric: see `engineering-rubrics` (API Security Best Practices).
