# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the version scheme
is described in [docs/versioning.md](docs/versioning.md).

## [Unreleased]

Nothing yet.

## [0.1.5] - 2026-12-10

A compatible feature update focused on first-use setup and course continuity.

### Added

- first-use setup for reusable global preferences and independent course onboarding, including practice, source materials, lecture and assessment formats. Confirmed course defaults and curated memory persist by kind and stable course ID; partial updates, deferral and restoration are scoped. Existing course databases and global preferences are preserved.
- Reusable global defaults reduce repeated questions, but each course confirms its own materials, assessment requirements and output formats. Existing courses keep their original learning records.
- Course memories are local-only and excluded from release archives. Preferences do not override evidence or assessment safety rules.
- Both learning tracks use the same onboarding entry; installation remains non-interactive and no extra dependencies are required.

### Verification boundary

- Automated tests validate persistence, scope, restoration and compatibility. Actual host-native agent activation and adherence to the interview remain dependent on the client and model.

## [0.1.0] - 2026-12-09

The first usable release of Learning Workflow. This is a regular `v0.1.0` release,
not a beta or pre-release. The project remains in the 0.x initial-development
series, so compatibility may evolve before the 1.0.0 stability commitment.

### Added

- Two learning tracks (`professional-study` and `programming-study`) behind one
  `SKILL.md` entry point.
- Structured learning plans, guided study, assessment, mistake remediation and
  spaced repetition.
- Per-course SQLite state, derived mastery, mistake book and review queue.
- Consent-bounded code execution: `--trusted-code` plus a `--consent` token bound
  to the exact submission.
- Read-only lesson blueprint validation and hash-verified interrupted-session resume.
- One path-scope guard used by filesystem entry points, plus safe install,
  reinstall and uninstall behaviour that preserves learner data and local memory.
- Reproducible release builds, per-file SHA256 manifests, independent artifact
  verification and tamper detection.
- Bilingual documentation, two runnable learning examples and adapters for
  supported AI coding clients.

### Changed

- Python support is unified at 3.12–3.13.
- Runtime dependencies are separated from test tooling.
- Learner memory is kept outside the tracked source tree in `memory/local/`.
- Unknown or unreadable state fails loudly rather than appearing as an empty history.
- Versioning now starts at `v0.1.0`; future compatible fixes use patch versions,
  while feature releases use the next 0.x minor version.

### Verification

- Latest completed cross-platform CI before this version migration: 12/12 jobs
  passed across Windows, Ubuntu and macOS, with Python 3.12 and 3.13.
- The local v0.1.0 migration suite passed 361 tests, with 5 skipped and 0 failed.
- The v0.1.0 tag run must pass the updated CI and release checks before publication.

### Licensing

- Original project code and documentation: MIT, © 2026 CyberSilver.
- `shared/learning-core.md` remains CC BY-SA 4.0 and is not relicensed as MIT.
- Vendored third-party resources retain their original MIT notices.

### Known limits

- Native Skill loading in recipient clients has not yet been verified.
- Real-world learner teaching quality and longer-term outcomes have not yet been evaluated.
- Formal hidden coding assessment remains disabled and fails closed.
- Public pytest grading is not a security sandbox.
