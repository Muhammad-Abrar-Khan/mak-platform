---
name: repository-onboarding
description: >-
  Workflow for understanding an unfamiliar repository: detect stack and versions, map structure, find build and test tooling, assess security hygiene, and summarize conventions. Invoke on first contact with a repository. Read-only by default.
---

# Repository Onboarding

Read-only. Use `code-explorer`.
1. **Detect stack:** solution/project files, TargetFramework, CMS and package versions, package.json, Docker/CI files.
2. **Map:** layers/projects, entry points, data access, configuration layering (names only), generated code and where it comes from.
3. **Build and test:** exact commands, whether tests exist, CI definitions.
4. **Security hygiene:** tracked secrets or secret-bearing files (path and key name only), gitignore gaps, risky pipelines. Never print values.
5. **Conventions:** naming, layering, rendering/serialization style actually used.
6. **Output:** a concise repository map. Offer to save it as `docs/ai/REPO-MAP.md` (template `templates/repository-map.md`) only if the user wants a file in the repo; local-only exclusion is preferred for machine-local files.
