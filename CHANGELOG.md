# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the version scheme
is described in [docs/versioning.md](docs/versioning.md).

## [Unreleased]

Nothing yet.

## [0.2.1] - 2026-12-14

A compatible scheduling update adding per-course Day and Lesson rhythms.

### Added

- **Day / Lesson choice**: each course selects its own schedule. New courses default to Lesson; legacy v1 databases without a saved mode default to Day to preserve FSRS calendar behaviour. If a v2 database already has Lesson session history but its schedule file is missing, Lesson mode is inferred so an interrupted session remains resumable. The choice is persisted in data/<kind>/<course>/schedule.json.
- **Lesson sessions**: explicit start/resume/status/complete commands. Interrupted sessions resume under the same ID and count only once when completed.
- **Lesson review queue**: first recall is due next Lesson; successful reviews expand to 2, 4, then 8 Lessons; failure resets to the next Lesson. Only valid solo recall evidence advances intervals.
- **SQLite schema v2 migration**: adds session, Lesson review and scheduler-mode event tables transactionally while preserving existing concepts, questions, attempts and Day/FSRS evidence.

### Compatibility

- Day mode retains the existing FSRS scheduler and calendar due dates.
- Lesson scheduling is independent of Day/FSRS and never converts days into Lessons.
- A course cannot change schedule mode while a Lesson session is active.
- If a schedule file is lost after Lesson sessions exist, the mode is inferred as Lesson so an active session can be resumed.
- Day and Lesson review histories remain isolated when switching modes.

### Verification boundary

- Automated migration, interval progression, failure reset, resume/idempotency, mode-switch guard, scheduler isolation and Day/FSRS regression tests are included. Actual learning effectiveness and native client Skill loading remain host- and learner-dependent.

## [0.2.0] - 2026-12-14

A feature release adding autonomous no-materials study, single-source course master-plan alignment, and multi-platform output quality verification while keeping existing SQLite state (`PRAGMA user_version=1`), FSRS scheduling, grading, and onboarding contracts backward-compatible.

### Added

- **Autonomous no-materials and partial-materials study (`scripts/course_plan.py`, `shared/autonomous-study.md`)**: supports `with_materials`, `partial_materials`, and `no_materials` modes; requires curated authoritative external sources (`textbook`, `university-course`, `paper`, `official-docs`, `reference`) with URL/locator provenance, cross-check status, and strict epistemic separation (`verified` with source refs vs. `inferred` vs. `disputed`).
- **Single authoritative course master plan & 5-point alignment (`study.py master-plan`, `study.py align`)**: stores one `data/<kind>/<course>/course_plan.json` per course with unit prerequisite DAG validation, protected `objective`/`exam_scope`/`target_date`/`material_mode` change guard (`--allow-scope-change`), read-only 5-point pre-task alignment, and 5-tier precedence (`request` > `course_config` > `course_plan` > `global_defaults` > `workflow_defaults`).
- **External assessment provenance & plan-ordered scheduling (`scripts/study.py`)**: `freeze` accepts `source.kind = "external"` with `verified` or `cross-checked` status and URL/locator/page provenance; `plan` orders unmastered concepts by the knowledge map and prioritizes exam-scope core units in exam mode without mutating FSRS.
- **Multi-platform output quality gate (`scripts/output_quality.py`, `study.py check-output`, `shared/output-standards.md`)**: validates encoding, structure, tables, math/links/Mermaid syntax, platform compatibility (`obsidian`, `word`, `markdown`, `plain_text`), alignment/citations, and content integrity, including real `.md` and `.docx` file read-back checks.

### Verification boundary

- Automated tests cover all three material modes, DAG/conflict/scope guards, 5-tier precedence, multi-platform `.md`/`.docx` read-back checks, and end-to-end loops. Real-world web retrieval quality, native client Skill loading, and long-term learning outcomes remain host- and learner-dependent.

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
