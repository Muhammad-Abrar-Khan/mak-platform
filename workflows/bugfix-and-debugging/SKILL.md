---
name: bugfix-and-debugging
description: >-
  Workflow for fixing a bug: reproduce, find root cause, write a failing test, apply the minimal fix, run regression tests and get independent review. Invoke for defects, regressions or failing tests. Follows the owner's git rule.
---

# Bugfix and Debugging

1. **Reproduce** (skill `debugging-and-root-cause`). No repro: stop and ask.
2. **Root cause** with evidence (file:line), not a symptom patch.
3. **Failing test** that captures it (`qa-tdd-engineer`).
4. **Minimal fix**; no unrelated refactors.
5. **Regression:** run the surrounding suite and build; look for sibling occurrences.
6. **Independent review** of the diff (`csharp-reviewer`/`typescript-reviewer`; `security-reviewer` if relevant).
7. **Report:** cause, fix, tests, residual risk. Commit, push and deploy as the git rule says: without asking, but {{MAK_ASK_WHERE}} commit, push and pull requests need the owner's yes.
