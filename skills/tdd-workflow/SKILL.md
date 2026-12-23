---
name: tdd-workflow
description: >-
  Test-driven development loop: derive cases from acceptance criteria, write a failing test, make it pass minimally, refactor, and verify. Use when implementing behavior changes, bug fixes or refactors in C# (xUnit/NUnit), TypeScript (Vitest/Jest) or Python (pytest). Local custom skill; replaces ECC's tdd-workflow.
---

# TDD Workflow

1. Restate the behavior as acceptance criteria and edge cases (null/empty, boundaries, failure paths, authorization).
2. **Red:** write the smallest failing test; run it; confirm it fails for the *right* reason.
3. **Green:** the minimum code to pass. No extra features.
4. **Refactor:** clean up with tests green; keep behavior identical.
5. **Verify:** run the full relevant suite and build. Report counts and failures verbatim.
6. Choose the level: unit for logic, integration for DB/HTTP boundaries (real or containerized dependencies only if available), few E2E for critical journeys. Synthetic data only.
7. Test names state behavior. No sleeping, no real network, no shared mutable state.
Where a solution has no test project (most Umbraco solutions), propose adding one with the first change rather than skipping tests silently.
