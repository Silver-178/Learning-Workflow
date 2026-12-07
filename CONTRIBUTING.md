# Contributing

Thanks for considering a contribution. This project is a **learning workflow**,
not a framework: it should stay small, readable and boring.

Before anything else, read the current limits:

- Formal hidden coding assessment is disabled and must stay that way until a real
  OS-level isolation boundary exists.
- Public pytest grading is explicitly **not** a sandbox. Do not describe it as one.
- The teaching core must stay client-neutral: no client name belongs in
  `scripts/` or `shared/`.
- Learner data never enters Git. `data/` and `memory/local/` are ignored for a
  reason.

## Ground rules

1. **Tests first.** A behaviour change needs a test that fails before the change
   and passes after it. "I ran it manually" is not evidence.
2. **Small diffs.** One concern per pull request. Refactors separate from
   behaviour changes.
3. **No new dependencies** unless the pull request explains why the standard
   library cannot do the job, and pins the version in the right lock file.
4. **No silent fallbacks.** If something cannot be verified, refuse and say so.
   Never turn an error into an empty result.
5. **UTF-8 everywhere.** Use an editor that writes UTF-8, not the Windows default
   code page.

## Workflow

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.lock -r requirements-dev.lock   # Windows
.venv/bin/python -m pip install -r requirements.lock -r requirements-dev.lock           # macOS/Linux

PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 \
  .venv/Scripts/python.exe -B -m pytest -q tests -p no:cacheprovider
```

Before opening a pull request, also run:

```bash
.venv/Scripts/python.exe -m pip check
.venv/Scripts/python.exe -B scripts/doctor.py
.venv/Scripts/python.exe -B scripts/build_release.py --version v1.0.0-beta.1
.venv/Scripts/python.exe -B scripts/build_release.py --check dist/<archive>.zip --manifest dist/<archive>.manifest.json
```

## What a good pull request contains

- The failing test, then the fix.
- The exact commands you ran and their output (test count included).
- A note on what is **not** covered by the change.
- A `CHANGELOG.md` entry when the change is user-visible.

## What will be rejected

- Deleting or weakening a test to make a build pass.
- Marking something "verified" without a command and its output.
- Adding a client name to the core.
- Claiming the grader is isolated, or that formal assessment works.
- Writing to the user's home directory or global configuration.

## Licence

This repository is **MIT** for original work, © 2026 CyberSilver. See
[`LICENSE`](LICENSE).

It is mixed-licence and the split matters:

- `shared/learning-core.md` stays **CC BY-SA 4.0**: it adapts educational
  material and is not relicensed as MIT. Do not relicense it.
- `upstream/exam-cram-coach/**` and `resources/exercism/**` keep their upstream
  MIT notices; do not strip them.
- Runtime dependencies are not bundled.

By contributing you confirm you have the right to submit the work, and you agree
that your contribution is licensed under MIT — except where it modifies
`shared/learning-core.md` or a third-party file, in which case the existing
licence of that file applies. See
[`LICENSES/THIRD_PARTY_NOTICES.md`](LICENSES/THIRD_PARTY_NOTICES.md).
