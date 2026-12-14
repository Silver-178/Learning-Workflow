# Verification record

This file records what has actually been executed for this repository. Absence
of a claim here means it was not verified.

## Environment

| Item | Value |
|---|---|
| Local verification host | Windows 11, CPython 3.13.17 (64-bit) |
| Supported Python range | 3.12–3.13, enforced by `scripts/version_floor.py` |
| Dependency locks | `requirements.lock` (runtime), `requirements-dev.lock` (tests) |

## Recorded results

- Local suite for v0.2.0 on Windows 11 with CPython 3.13.17: **406 passed, 7 skipped, 0 failed** (including all v0.2.0 autonomous-study, master-plan/alignment, and multi-platform output-quality tests plus all single-`SKILL.md` entry checks after removing the leftover untracked `dist/v015-a/extracted` scratch directory).
- `pip check`, `scripts/doctor.py` (`PASS`), `scripts/hygiene_check.py . --json` (`PASS`, 153 files scanned, 0 findings), and both `examples/professional-course/run.py` and `examples/programming-course/run.py` passed.
- Reproducible v0.2.0 preview release build in a clean temporary directory (excluding `.git` and local `dist/`) produced byte-identical archives (`file_count=163`), and both `build_release.py` check and `verify_release.py` returned `PASS`.
- Local suite after the v0.1.0 version migration: **361 passed, 5 skipped,
  0 failed** on Windows 11 with CPython 3.13.17.
- `pip check`, `scripts/doctor.py` and the version-floor check passed.
- The release builder produced byte-identical archives on repeated builds.
  The builder check, independent verifier, tamper self-test and hygiene scan passed.
- GitHub Actions run
  [48261083940](https://github.com/Silver-178/Learning-Workflow/actions/runs/48261083940)
  completed with **12/12 jobs passing**. It covered Windows, Ubuntu and macOS
  with Python 3.12 and 3.13, three installation-lifecycle jobs, artifact
  verification, hygiene and dependency advisory checks.
- The v0.1.0 release tag runs the same cross-platform CI again. The published
  release is gated on that run succeeding.

## Not verified

- Native Skill import and real use in each recipient client (Today, Codex,
  OpenCode, Antigravity and Qoder).
- Real learner teaching quality and longer-term outcomes.
- Formal hidden coding assessment, which remains disabled by design.

## Distribution boundaries

- Public pytest grading is not a sandbox and is only run for explicitly
  authorised practice code. Execution requires both `--trusted-code` and the
  `--consent` token printed for that exact submission; the token binds the
  approval to those bytes and is not a human signature.
- No model calls are made by this package, and no data leaves the machine.
- Formal hidden coding assessment fails closed.
- The installer and runtime do not require administrator rights or a global
  background service.

## Licence

Original code and documentation: **MIT**, © 2026 CyberSilver (see `LICENSE`).

Mixed licensing is deliberate:

- `shared/learning-core.md` remains **CC BY-SA 4.0** with attribution; it is an
  adaptation of CC BY-SA 4.0 material and is not relicensed as MIT.
- `upstream/exam-cram-coach/**` (MIT, ZeKaiNie) and `resources/exercism/**`
  (MIT, Exercism) keep their own notices.
- Runtime dependencies are installed from PyPI, not distributed.

Per-file map: `LICENSES/THIRD_PARTY_NOTICES.md`.
