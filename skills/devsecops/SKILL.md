---
name: devsecops
description: >-
  Plans and applies security gates across the delivery pipeline: threat modeling, secrets scanning, SAST, dependency/SCA, container and IaC scanning, SBOM, and what runs locally versus in CI versus in an authorized test environment. Use when adding or reviewing security automation, CI pipelines or release gates.
---

# DevSecOps

Shift security left, but be honest about coverage: passing scanners does not make a system secure.

| Stage | Control | Where |
|---|---|---|
| Design | threat model (STRIDE), data classification | agent-assisted, human approved |
| Commit | secrets scan (Gitleaks; Betterleaks under evaluation), formatter | pre-commit (local) |
| Build | SAST (Semgrep with `--metrics=off`; or Sonar where a repository already uses it), dependency scan, tests | CI |
| Package | container/IaC scan (Trivy), SBOM | CI (needs Docker) |
| Test env | DAST (OWASP ZAP baseline) | **authorized test environment only** |
| Release | independent security review, human sign-off | human |

Rules: pin tool versions and verify checksums; keep scanner telemetry off; reuse existing Sonar pipelines; never scan or test client/production/third-party systems without explicit written authorization; never upload code or credentials to external services without authorization; report findings by file/key name, never values. The `security-gate` skill (Docker-based scanner runner) is the local implementation of the build/package rows; use `security-assessment` for the full review procedure. CI templates live in `templates/ci/` (GitHub, Azure DevOps, Bitbucket).
