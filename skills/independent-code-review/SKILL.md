---
name: independent-code-review
description: >-
  Independent review of a diff for correctness, security, maintainability and test adequacy, performed by someone other than the author. Use after implementation of any non-trivial change; never to approve your own code. Renamed from code-review to avoid clashing with the built-in code-review skill.
---

# Independent Code Review

Reviewer must not be the author. Review the **diff** (read-only: `git diff`, `git diff --staged`), plus the surrounding code needed to judge it.

Review pyramid (spend effort top-down; leave style to linters):
1. **Correctness:** does it do what the requirement says; edge cases; error paths; concurrency; data integrity.
2. **Security:** hand off to `security-reviewer` when auth, data, APIs, files, secrets or config change.
3. **Design:** fit with existing conventions; unnecessary abstraction; coupling; legacy constraints.
4. **Tests:** do they fail without the change; do they cover edge/failure paths; are there regression risks.
5. **Operability:** logging, config, migrations, backward compatibility.
6. **Maintainability:** naming, size, duplication (lowest priority).

Output: verdict (approve / changes needed / blocked), findings with severity, file:line, evidence and suggested fix; what was not reviewed. Do not approve if tests were not run or the diff is not understood.
