# Platform compatibility

Only what has actually been executed is listed as verified.

## Verified

| OS | Python | What was executed | Evidence |
|---|---|---|---|
| Windows 11 (win32) | 3.13.17 | clean install from a release archive, full suite, `pip check`, doctor, both learning loops, re-install with data present, uninstall with a system interpreter, re-install after uninstall | `.release-audit/evidence/p3-clean-install.log`, `.release-audit/evidence/p3-reinstall.log` |

The install path contained a Chinese directory name and a space.

## Not run

| OS | Python | Why |
|---|---|---|
| Windows | 3.12 | no 3.12 interpreter on the verification host (`py -0p` lists only 3.13) |
| Linux | 3.12, 3.13 | no Linux host; no WSL distribution installed; `bash` absent |
| macOS | 3.12, 3.13 | no macOS host |

`install.sh` is shipped and reviewed but has not been executed. Nothing in this
repository claims it works — only that it is the documented path.

## Supported interpreter range

`3.12` to `3.13`, enforced in one place (`scripts/version_floor.py`) and used by
both installers and the doctor. 3.11 is refused because `numpy==2.5.5` declares
`Requires-Python >=3.12`, so a 3.11 install could never resolve the lock.

## CI configuration

`.github/workflows/ci.yml` defines the full matrix:

| | Windows | Ubuntu | macOS |
|---|---|---|---|
| Python 3.12 | ✓ | ✓ | ✓ |
| Python 3.13 | ✓ | ✓ | ✓ |

Each job installs the locks, runs the suite, `pip check` and the doctor, builds
a release artifact, and verifies it with no repository present. A separate job
runs the uninstall-and-reinstall cycle and asserts that learning data survives.

**Status: CONFIG_READY / NOT_RUN.** The workflow has never executed on GitHub:
there is no remote repository, and creating one requires explicit authorisation.
Do not read this file as evidence that CI is green.

## Client platforms

| Client | Static check | Native load |
|---|---|---|
| Today, Codex, OpenCode, Antigravity, Qoder | PASS (`tests/test_adapters_static.py`) | **not run** for all five |

"Static pass" means the adapter file exists, names its client, states that
automatic installation is not claimed, references only paths that exist, and
carries no teaching logic. It says nothing about whether the client will load
the skill.

## What would change these tables

1. A machine with Python 3.12.
2. A Linux or macOS machine (or a CI run once a remote exists).
3. A real session in each client.
