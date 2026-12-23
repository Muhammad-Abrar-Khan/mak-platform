---
name: release-readiness
description: >-
  Release readiness checklist workflow: build, tests, static analysis, security checks, migration review and deployment readiness. Invoke before a release. It NEVER deploys, publishes, commits or pushes; it only reports readiness.
---

# Release Readiness

**This workflow reports. It never deploys, publishes, tags, commits or pushes.**
1. **Build** from clean (`dotnet build -c Release` / `npm run build`) and record results.
2. **Tests:** full suite; list skipped/failing tests and coverage gaps.
3. **Static analysis:** Sonar/analyzers/lint results already produced by CI or run locally.
4. **Security:** run `security-gate`; secrets scan; dependency review.
5. **Migrations and content:** list DB migrations and content-type/serialization changes with rollback plans.
6. **Config and secrets:** environment settings required (names only), feature flags.
7. **Deployment readiness:** deploy steps (as documented in the repo), monitoring, rollback; flag manual steps.
8. **Verdict:** GO / NO-GO with blocking items. The user performs any commit, tag, push or deployment.
