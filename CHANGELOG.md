# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the version scheme
is described in [docs/versioning.md](docs/versioning.md).

## [Unreleased]

Nothing yet.

## [1.0.0-beta.1] — unreleased candidate

First candidate for review. Licensed **MIT** for original work, © 2026
CyberSilver, with `shared/learning-core.md` keeping CC BY-SA 4.0. Public release
is not yet authorized; a build without `--authorised` still stamps
`PREVIEW_NOT_DISTRIBUTABLE`.

### Added

- Two mutually exclusive learning tracks (`professional-study`,
  `programming-study`) behind one `SKILL.md` entry point.
- Deterministic state: one SQLite database per course, derived mastery, mistake
  book and review queue, FSRS scheduling.
- Frozen assessments: prompts, sources and rubric or public-test hashes are
  fixed before the learner answers.
- Mistake remediation with a distinct variant and a delayed re-check.
- Consent-bounded code execution: `--trusted-code` plus a `--consent` token bound
  to the exact submission.
- Read-only lesson blueprint validation and generalised interrupted-session
  resume from a hash-verified historical anchor.
- One path-scope guard (`scripts/safe_paths.py`) used by every filesystem entry
  point, refusing drive roots, UNC roots, the user home, links and linked
  ancestors.
- Safe uninstall that never removes learning data or local memory and refuses to
  run from inside the environment it would delete.
- Reproducible release build with a per-file SHA256 manifest, a byte-identical
  repeat build, and a git-free artifact verifier.
- Two runnable examples, bilingual README, quickstart, architecture, platform and
  troubleshooting documents.

### Changed

- Python floor unified at 3.12 (numpy 2.5.5 requires it).
- Runtime dependencies split from test tooling.
- Learner memory moved out of the tracked tree into `memory/local/`.
- Assessment of unreadable or unknown state now fails loudly instead of
  reporting empty history.

### Security

- A clean install no longer requires the audit directory, and a re-install no
  longer fails after the learner has produced data.
- Archive contents are resolved against the archive, not the project, so a
  manifest entry cannot reach another course.
- Release mode requires a digest per file; a name-only manifest is refused.

### Known limits

- Formal hidden coding assessment is disabled and fails closed.
- Public pytest grading is not a sandbox.
- Only Windows with CPython 3.13 has been executed end to end.
- No client has been verified to load the skill natively.
