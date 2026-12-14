# Learning Workflow

<p align="center">
  <img src="assets/logo.png" alt="Learning Workflow logo" width="160">
</p>


**Beyond answers. Built for structured learning.**

Learning Workflow is an open-source, local-first learning workflow for AI agents.
It helps you plan what to learn, study systematically, assess your own understanding
and return to earlier material over time. It is a **Skill package** — a folder of
teaching rules plus small deterministic scripts — not a hosted service or a chatbot.

## First-use setup

After installation, ask your agent to set up Learning Workflow or start a course. Each new course gets its own interview, including the choice between **Day** (calendar-based FSRS for regular long-term study) and **Lesson** (self-paced sessions; the default for new courses). Practice, question style, available materials and lecture/assessment formats are configured independently per course. Reusable global defaults reduce repeated questions; confirmed course preferences and curated memory are stored independently and restored on return. See [first-use setup](docs/onboarding.md).

## Who is it for?

| Learner | How the workflow helps |
|---|---|
| High school and university students | Learn school subjects and university courses using your textbooks, lecture notes and course objectives. |
| Independent learners exploring another discipline | Use an AI agent as a curriculum designer, tutor and assessor; build a learning path from foundations to more advanced topics. |
| Candidates preparing for external examinations and professional assessments | Bring reliable syllabuses, textbooks, question banks and answer keys to organise preparation, practise and revisit mistakes. |
| Programming beginners | Start from zero with a structured learning plan, explanations, incremental coding practice and assessment. The shipped exercises focus on Python. |

The aim is independent understanding, not having an agent do the learning for you.
The workflow structures learning and records evidence; it does not guarantee correct
AI answers, exam results or learning gains.

**Four things it does that a prompt alone does not:**

1. **Two learning tracks, one contract — with or without local materials.**
   `professional-study` for course material and exam prep, `programming-study`
   for code practice. Both share one teaching sequence and support
   `with_materials`, `partial_materials`, and autonomous `no_materials` study
   (cross-checked authoritative sources, knowledge map DAG, verified vs.
   inferred vs. disputed epistemic tags).
2. **State and master plan you can trust.** One SQLite database and one
   authoritative `course_plan.json` per course, FSRS spaced review, pre-task
   5-point `align` checks, protected exam scope, questions frozen before you
   answer, and cross-process resume.
3. **Two review rhythms.** Choose calendar-based Day/FSRS or self-paced Lesson
   scheduling. Lesson reviews progress by completed sessions, not elapsed days;
   intervals expand after successful recall.
4. **Multi-platform output quality & agent-neutral core.** Built-in output
   verification (`check-output`) adapts and read-back-checks Obsidian, Word
   (`.docx`), standard Markdown, and plain text deliverables. Per-client notes
   live in [`adapters/`](adapters/README.md); none is claimed to install
   automatically.

## Quick start

Requirements: **Python 3.12 or 3.13**. No administrator rights, no global
packages, no network service.

```bash
# Windows
powershell -ExecutionPolicy Bypass -File .\install.ps1

# macOS / Linux
bash ./install.sh
```

The installer creates a project-local `.venv`, installs the pinned
dependencies, runs the test suite and then the environment doctor. Paths with
spaces or non-ASCII characters are supported.

Then load the root [`SKILL.md`](SKILL.md) in your client, and ask for one
workflow explicitly:

> "Teach me this chapter — professional study."

For a runnable end-to-end demonstration with no model and no network:

```bash
python examples/professional-course/run.py
python examples/programming-course/run.py
```

Both write only to a temporary directory and print a summary. They prove the
state machine runs; they are not evidence of learning outcomes.

## What a session looks like

1. `align`, `report`, then `plan` restore state and verify the single course master plan, knowledge map, materials, and preferences.
2. You get explanation, or recall, or an assessment — chosen from your evidence (with local materials or cross-checked external sources).
3. Before an assessment, the question and its criteria are frozen.
4. You answer. Only then is it graded, against the frozen criteria.
5. A mistake becomes a diagnosis, a smaller hint, a new variant, and a delayed
   re-check.
6. Any generated handout or document passes `check-output` (with real file read-back), and the session ends with a receipt and the next concrete action.

Pure explanation is a valid session. It does not manufacture an assessment
record.

## Repository layout

```
SKILL.md              single entry point for every client
AGENTS.md             the rules the agent operates under
adapters/             per-client setup notes (manual route only)
references/           the two workflow modules
shared/               teaching contract, routing, command reference
scripts/              deterministic state, grading and maintenance
data/                 your course state          (created at runtime, never tracked)
memory/templates/     blank memory templates     (shipped, read-only)
memory/local/         your own memory            (created at runtime, never tracked)
examples/             two runnable examples
docs/                 quickstart, architecture, platforms, troubleshooting
resources/            sample practice exercises
upstream/             vendored Exam Cram Coach runtime
LICENSES/             third-party notices and licence texts
```

## Where your data lives

| Path | Contents | In Git? |
|---|---|---|
| `data/` | course databases, schedule choices, caches, submissions, judge runs | never |
| `memory/local/` | your profile and validated experience | never |
| `memory/templates/` | blank read-only templates | yes |
| `dist/` | local release builds | never |

`data/` and `memory/local/` are created on first use and are listed in
`.gitignore`, so a copy of this project never carries anyone's history.

## Platform status

| Platform | Evidence actually completed | Status |
|---|---|---|
| Windows 11 + Python 3.13 | v0.2.1: 419 passed, 7 skipped; pip check, doctor, examples, hygiene, CLI smoke and preview-artifact verification. Earlier v0.2.0 install lifecycle also passed. | **v0.2.1 locally verified** |
| Windows + Python 3.12 | v0.2.0 test suite | **previous CI baseline only** |
| Ubuntu + Python 3.12 / 3.13 | v0.2.0 tests, dependency checks and install lifecycle | **previous CI baseline only** |
| macOS + Python 3.12 / 3.13 | v0.2.0 tests, dependency checks and install lifecycle | **previous CI baseline only** |

[GitHub Actions run 48261083940](https://github.com/Silver-178/Learning-Workflow/actions/runs/48261083940)
completed with **12/12 jobs passing** for the v0.2.0 baseline across Windows, Ubuntu and macOS.
The new v0.2.1 scheduler changes have been verified locally on Windows 11 / Python 3.13;
cross-platform CI for v0.2.1 has **not yet run**. Native skill loading in recipient
clients and real-learner outcomes also remain unverified. See
[docs/platform-compatibility.md](docs/platform-compatibility.md) for the evidence.

## Update and uninstall

- **Update:** replace the project files with a newer release, then re-run the
  installer. `data/` and `memory/local/` are left untouched.
- **Uninstall:** `python scripts/maintenance.py plan` shows what would be
  removed. `apply` removes only the local environment and caches; your learning
  data and memory stay where they are. Run it with a system Python, not the
  project's own interpreter — the tool refuses otherwise rather than leaving a
  half-deleted environment.

## Safety and known limits

- **Public pytest grading is not a sandbox.** It runs trusted practice tests only
  after explicit authorisation, restricts environment variables and enforces a
  timeout; it does not isolate the file system, network or child processes.
- **Code needs your approval for that exact submission.** Execution requires
  `--trusted-code` plus the `--consent` token printed for the submission. The
  token binds the approval to those bytes. It is not a human signature and it
  cannot stop a caller willing to compute it.
- **These checks constrain this codebase, not your shell.** The path guard limits
  what these scripts read, write and delete; it does not constrain arbitrary
  commands run outside them.
- **Formal hidden coding assessment is disabled** and fails closed until an
  independent OS-level isolation boundary exists.
- Model-based grading of free-form answers still needs real evidence and human
  judgement.

See [docs/troubleshooting.md](docs/troubleshooting.md) when something refuses to
run, and [VERIFICATION.md](VERIFICATION.md) for what has actually been executed.

## Documentation

- [Quick start](docs/quickstart.md)
- [Architecture](docs/architecture.md)
- [Platform compatibility](docs/platform-compatibility.md)
- [Troubleshooting](docs/troubleshooting.md)
- [中文说明](README.zh-CN.md)

## License

Original code and documentation in this repository are **MIT**, © 2026 CyberSilver
— see [`LICENSE`](LICENSE).

The repository is mixed-licence:

| Content | Licence |
|---|---|
| Original scripts, docs, tests, examples, installers | MIT |
| Exam Cram Coach runtime (`upstream/exam-cram-coach/**`) | MIT, © 2026 ZeKaiNie |
| Exercism exercises (`resources/exercism/**`) | MIT, © 2021 Exercism |
| `shared/learning-core.md` (adapted educational material) | **CC BY-SA 4.0** |
| Runtime dependencies | their own; installed, not bundled |

`shared/learning-core.md` is not relicensed as MIT: it adapts CC BY-SA 4.0
material and keeps that licence with attribution. The full per-file map is in
[`LICENSES/THIRD_PARTY_NOTICES.md`](LICENSES/THIRD_PARTY_NOTICES.md).
