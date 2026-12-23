# Data Governance

- Classify data before moving it: public, internal, client-confidential, personal, secret. Default to client-confidential for anything under a client folder.
- Client data, source code and credentials stay on this machine unless the user explicitly authorizes a named external service.
- No production data in tests, fixtures, prompts or logs. Use synthetic data.
- Do not paste personal data into issue trackers, PRs, pastebins or external tools.
- Keep derived reports free of secrets and personal data; reference file paths and key names instead.
