# Agent Orchestration

- Simple task (one file, clear fix): do it directly. No subagents, no workflow.
- Non-trivial task: explore (read-only agent) -> plan -> implement -> independent review -> verify. Use the matching workflow skill.
- The implementing agent never approves its own change. Security-sensitive changes also get an independent security review; behavior changes get a QA/test check.
- Subagents return concise evidence-based reports: verdict, findings with file:line, next action. Never dump whole files.
- Do not load large references up front. Use skills and references on demand (progressive disclosure).
- Parallelize only independent read-only work. Writers never share files.
- Persist decisions as ADRs under `docs/adr/` and repository maps under `docs/ai/` when the project already keeps such docs.
