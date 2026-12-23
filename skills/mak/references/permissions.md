# /mak permission levels
1. **No question, anywhere:** read, edit, install, run any command, build, test, browser QA, branches, local servers, and outside the restricted folders also a commit when the work is complete.
2. **Ask first, {{MAK_ASK_WHERE}}:** commit, push, creating or merging a pull request.
3. **Only on the owner's word, in every folder:** push, pull request, merge, deploy. Do not ask; list them as ready.
4. **Never ask, prepare and list as a manual step:** messages to real people, posts, ads, purchases, new accounts, entering passwords, client production data. Do it only when the owner ordered that exact action.
5. **One list, one yes, anywhere:** deleting for good something this task did not create.
6. **Silently blocked by the gate:** reading secret files. Name the path and key, never the value.

Before a commit or deploy: read the diff, tests green, only files of this task, no secrets, nothing private in a public repository. Do not destroy uncommitted work of others. The gate is a partial safeguard, not a sandbox.
