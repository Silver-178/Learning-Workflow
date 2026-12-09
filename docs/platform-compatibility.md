# Platform compatibility

Only observed execution is marked verified. Static inspection and a configured CI
matrix are not substitutes for a completed run.

## Verified

| Platform | Python | What passed | Evidence |
|---|---|---|---|
| Windows 11 | 3.13.17 | local install, full project test suite, pip check, doctor, both learning examples, reinstall with learner data present, uninstall with a system interpreter, reinstall | local regression log in .release-audit/ |
| Windows runner | 3.12 | full project test suite | [CI run 48261083940](https://github.com/Silver-178/Learning-Workflow/actions/runs/48261083940) |
| Windows runner | 3.13 | full project test suite | same CI run |
| Ubuntu runner | 3.12, 3.13 | full project test suites | same CI run |
| macOS runner | 3.12, 3.13 | full project test suites | same CI run |
| Windows, Ubuntu, macOS | 3.13 | clean install, re-install preserving learner data, uninstall/re-install, both examples | same CI run |

**Remote CI status: PASS ? 12/12 jobs succeeded.** The run includes six OS/Python
test combinations, three installation-lifecycle jobs, deterministic artifact
construction and independent verification, hygiene scanning, and dependency
advisory checks.

The lifecycle jobs extract the source into a directory containing spaces and
non-ASCII characters. They verify that learner data and local memory survive
re-installation and that uninstall removes only the managed environment.

## macOS path handling

macOS exposes /var as a system-managed alias to /private/var (and /tmp to
/private/tmp). The path guard permits only these exact aliases when the
resolved target matches the expected canonical path. Other symlinked ancestors
and all in-project links or Windows reparse points remain refused. A regression
test verifies both the permitted alias and rejection of arbitrary or mismatched
targets.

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

1. Native skill import and real use in each recipient client.
2. Real-learner teaching quality and longer-term learning outcomes.

These are separate product-validation tasks; the green CI run does not claim
either one.
