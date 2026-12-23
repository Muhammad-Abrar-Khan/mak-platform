# Git and Release Policy (canonical)

Applies to every agent and subagent, in Claude Code, Antigravity and other tools.

## The one restriction

This holds {{MAK_ASK_WHERE}}: **ask the owner before** `git commit`, `git push`, creating or merging a pull request. Everything else there (edit, build, test, run, install, branch, stash, pull) goes ahead without a question.

## Everywhere else

- **Commit** when the work is complete and the tests are green, without asking.
- **Push, pull request, merge and deploy** only when the owner says so. Do not ask for it: list it as ready at the end.
- Everything else: do not ask "should I proceed?" or offer "recommended" options. Decide, do it, say what you assumed, and keep going until the work is complete.

## Deleting

Before anything is deleted for good that this task did not create: show one complete list and wait for one yes.

## How to do it well (never a reason to ask)

- Before a commit: read the diff, run build and tests, commit only files of this task. No secrets, no environment files, no client or private facts in a public repository.
- Before a deploy: build and tests are green. Afterwards open the live page and check it; roll back when it is broken.
- Work that is not yours stays: do not discard, reset, clean or overwrite uncommitted changes of someone else.
- No force-push and no rewriting of published history unless the owner ordered it.
- Author and email are the ones git selects for the folder. No tool names and no co-author lines.

## Limits

The gate `tools/git-safety-gate.py` asks for the restricted folders and silently blocks reading secret files. It is a partial safeguard: a script can hide a commit from it, so there follow the rule yourself.
