---
name: debugging-and-root-cause
description: >-
  Systematic debugging: reproduce, form hypotheses, isolate, find the root cause, and prove the fix with a failing test. Use for bugs, failing tests, regressions, flaky behavior or production-like incidents in local reproductions.
---

# Debugging and Root Cause

1. **Reproduce** reliably; capture the exact input, environment and error. If you cannot reproduce, say so and ask for data. Do not guess a fix.
2. **Observe before changing:** read the error and stack, recent changes (`git log -p` read-only), and logs. List 2-3 hypotheses with the evidence that would confirm or kill each.
3. **Isolate:** bisect the code or the commit range (read-only `git log`/`git diff`; do not use `git bisect` or checkout over user changes), minimize the repro, add targeted logging or a debugger.
4. **Root cause, not symptom:** keep asking why until the cause is a code or design fact you can point to (file:line).
5. **Failing test first** that captures the root cause, then the minimal fix, then run the broader suite.
6. **Check for siblings:** the same mistake elsewhere; add a guard or a note.
7. **Report:** cause, evidence, fix, tests added, remaining risk. Never "fix" by suppressing errors or weakening checks.
Never touch production data or systems while debugging.
