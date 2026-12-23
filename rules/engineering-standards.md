# Engineering Standards

- Follow the project's existing conventions before introducing new ones. Read the project context and repository map first.
- Smallest correct change. No speculative abstractions, no unrelated refactors. Patterns (CQRS, repositories, microservices) need a stated reason.
- Verify against the stack actually in use: check target framework and package versions in project files; do not assume latest-version APIs.
- Tests first for behavior changes where practical. Run build, tests and linters before declaring done. Report failures verbatim.
- Never mark your own work reviewed. For non-trivial changes, dispatch an independent reviewer on the diff.
- Prefer official documentation for APIs you are unsure of. Say when something is unverified.
- Comments: as few as possible, only for a reason the code cannot show. English only, never Urdu or Roman Urdu, never the name of an AI tool.
- Do not modify generated files by hand; regenerate them.
