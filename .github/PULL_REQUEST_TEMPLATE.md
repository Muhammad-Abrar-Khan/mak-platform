## Summary

<!-- Describe what this PR changes and why. -->

## Type of Change

- [ ] Bug fix
- [ ] New skill / workflow / agent
- [ ] Tooling / router improvement
- [ ] Documentation
- [ ] Security / policy update

## Verification

Paste the commands you ran and summarize the result (`PASS` / `FAIL` / `UNVERIFIED`):

- [ ] `python tools/tests/test_mak_registry.py`
- [ ] `python -m unittest` suite in `tools/tests/` (excluding standalone `test_mak_registry.py`)
- [ ] `python tools/mak-registry.py check`
- [ ] `python tools/build-capability-map.py --check`
- [ ] `python tools/skill-lint.py --summary`

## Safety & Hygiene Checklist

- [ ] No secrets, tokens, `.env*` values, or client-confidential data included
- [ ] No unreviewed third-party installers or unpinned external code added
- [ ] No unrelated edits or machine-specific hardcoded paths introduced
- [ ] Docs updated if user-facing behavior or commands changed
