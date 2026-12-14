# Platform compatibility

Only observed execution is marked verified. Static inspection and a configured CI
matrix are not substitutes for a completed run.

## Verified

| Platform | Python | What passed | Evidence |
|---|---|---|---|
| Windows 11 | 3.13.17 | v0.2.0 local suite: 406 passed / 7 skipped / 0 failed; pip check, doctor, both examples, hygiene scan and reproducible preview-artifact verification. | [VERIFICATION.md](../VERIFICATION.md) |
| Windows runner | 3.12, 3.13 | Earlier release baseline only; not yet rerun for v0.2.0. | [Earlier CI run 48261083940](https://github.com/Silver-178/Learning-Workflow/actions/runs/48261083940) |
| Ubuntu runner | 3.12, 3.13 | Earlier release baseline only; not yet rerun for v0.2.0. | same CI run |
| macOS runner | 3.12, 3.13 | Earlier release baseline only; not yet rerun for v0.2.0. | same CI run |

Remote CI status: PASS — 12/12 jobs succeeded on the earlier baseline, but it is not evidence for the v0.2.0
source tree. The v0.2.0 tag has not run CI yet. A fresh tag-triggered CI run is required before the v0.2.0 release
workflow can publish authorised assets.

## Supported interpreter range

Python 3.12 to 3.13, enforced by scripts/version_floor.py and used by both
installers and the doctor. Python 3.11 is refused because the pinned NumPy
dependency requires Python 3.12 or newer.

## Client platforms

| Client | Static adapter check | Native load in recipient client |
|---|---|---|
| Today, Codex, OpenCode, Antigravity, Qoder | PASS (tests/test_adapters_static.py) | **not run** for all five |

A static pass means the adapter file exists, names its client, states that
automatic installation is not claimed, references existing paths, and carries
no teaching logic. It does not prove that a client will load the skill.

## Still unverified

1. Cross-platform CI for v0.2.0.
2. Native skill import and real use in each recipient client.
3. Real-learner teaching quality and longer-term learning outcomes.
4. Formal hidden coding assessment, which remains disabled by design.
