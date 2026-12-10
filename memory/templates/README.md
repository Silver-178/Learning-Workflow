# Learner memory

This folder ships read-only blank templates. Nothing here is personal data.

| Path | Role | Tracked? |
|---|---|---|
| `memory/templates/` | blank templates shipped with the package | yes, always |
| `memory/local/` | the learner's own memory, created on first use | **never** |

- PROFILE.md: stable learning preferences this learner explicitly stated or confirmed.
- LEARNING_PREFERENCES.json (local only, created after confirmation): reusable defaults for practice, materials, lecture and assessment output.
- courses/<kind>/<course>.json (local only): independent course interview status, confirmed preferences and curated memory. Both are managed by scripts/onboarding.py.
- `ENVIRONMENT.json`: only machine facts directly observed in this workspace.
- `EXPERIENCE.md`: reusable workflow improvements with evidence and validation.

`memory/local/` is listed in `.gitignore`. Keep it that way: a learner's
memory must never become a tracked file, so that a copy of this project can
be shared without carrying anyone's history.

Do not store credentials, tokens, passwords, private identifiers, sensitive
personal data, raw conversation dumps, or unverified model guesses. Separate
facts from hypotheses. Correct stale facts instead of silently accumulating
contradictions.
