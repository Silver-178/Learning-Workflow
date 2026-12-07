# Verification record

This file records what has actually been executed for this repository. Absence
of a claim here means it was not verified.

## Environment

| Item | Value |
|---|---|
| Python used for verification | CPython 3.13.17 (Windows, 64-bit) |
| Supported range | 3.12 and 3.13 (enforced by `scripts/version_floor.py`) |
| Dependency lock | `requirements.lock` (runtime), `requirements-dev.lock` (tests) |

## Recorded results

See `.release-audit/` for the machine-readable reports and the exact commands.
The short version:

- Full test suite passes; the count is recorded in `P1-TEST-REPORT.json`.
- `pip check` reports no broken requirements.
- `scripts/doctor.py` reports `status: PASS` with no missing files and no failed
  runtime imports.
- Privacy scan finds no absolute host path, credential shape, private course
  marker, database file or virtual environment in the shipped tree.
- The private source project and the precursor portable package are re-hashed
  against the frozen baseline with zero drift.

## Not verified

- Installation on Linux and macOS. The `install.sh` bootstrap is shipped but has
  not been executed: the verification host has no bash and no WSL distribution.
- Installation on Python 3.12. Only 3.13 is present on the verification host;
  3.12 acceptance is enforced by the shared version check, not by an executed
  install.
- Native skill import in any client. See `adapters/`.
- Real learner outcomes over a long period.
- Formal hidden coding assessment, which remains disabled by design.

## Distribution boundaries

- Public pytest grading is not a sandbox and is only run for explicitly
  authorised practice code. Execution requires both `--trusted-code` and the
  `--consent` token printed for that exact submission; the token binds the
  approval to those bytes and is not a human signature.
- No model calls are made by this package, and no data leaves the machine.
- Formal hidden coding assessment fails closed.

## Licence

Original code and documentation: **MIT**, © 2026 CyberSilver (see `LICENSE`).

Mixed-licence, and the split is deliberate:

- `shared/learning-core.md` remains **CC BY-SA 4.0** with attribution; it is an
  adaptation of CC BY-SA 4.0 material and is not relicensed as MIT.
- `upstream/exam-cram-coach/**` (MIT, ZeKaiNie) and `resources/exercism/**`
  (MIT, Exercism) keep their own notices.
- Runtime dependencies are installed from PyPI, not distributed.

Per-file map: `LICENSES/THIRD_PARTY_NOTICES.md`.
