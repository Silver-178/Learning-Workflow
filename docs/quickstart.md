# Quick start

Fifteen minutes from clone to your first graded answer.

## 1. Install

```bash
# Windows
powershell -ExecutionPolicy Bypass -File .\install.ps1

# macOS / Linux
bash ./install.sh
```

What it does: creates `.venv/` inside the project, installs `requirements.lock`,
installs `requirements-dev.lock` because it verifies itself, runs the suite, runs
`scripts/doctor.py`. It writes nothing outside the project folder.

If you only want the runtime and will not run the suite:

```bash
powershell -ExecutionPolicy Bypass -File .\install.ps1 -SkipTests
bash ./install.sh --skip-tests
```

Expected last line: `Learning Workflow installation, dependency check and doctor completed successfully.`

## 2. Load the skill

Open your agent with this folder as the project, then ask it to read
`SKILL.md`. That file is the only entry point; the two workflow modules under
`references/` are loaded on demand, never both.

Per-client notes: [`adapters/`](../adapters/README.md). None of them claims the
client installs anything automatically.

Before teaching, the agent identifies the course kind and stable ID, then runs scripts/onboarding.py status --kind professional --course biology-101 (adapt to the course). Every new course gets its own first-use interview, including Day or Lesson (new courses default to Lesson; legacy v1 databases default to Day; v2 databases with Lesson session history recover Lesson mode if the schedule file is missing). Global defaults are reusable suggestions. It restores course-specific preferences and memory on subsequent sessions. See [first-use setup](onboarding.md). You may defer or study without saving.

## 3. Start a professional course

```bash
# 1. put a chapter where the workflow expects it
data/professional/biology-101/materials/ch1.md

# 2. optional: build the material cache used for PDFs and figures
.venv/Scripts/python.exe scripts/coach_adapter.py biology-101 setup     # Windows
.venv/bin/python scripts/coach_adapter.py biology-101 setup             # macOS/Linux

# 3. optional: create/inspect the single course master plan, then align before studying
.venv/Scripts/python.exe scripts/study.py professional biology-101 align
.venv/Scripts/python.exe scripts/study.py professional biology-101 report
.venv/Scripts/python.exe scripts/study.py professional biology-101 plan

# 4. Lesson mode only: start/resume, then complete the session when finished
.venv/Scripts/python.exe scripts/study.py professional biology-101 lesson-start
.venv/Scripts/python.exe scripts/study.py professional biology-101 lesson-status
.venv/Scripts/python.exe scripts/study.py professional biology-101 lesson-complete

# 5. optional: validate generated handouts or exported .md/.docx files
.venv/Scripts/python.exe scripts/output_quality.py --platform obsidian --file data/professional/biology-101/outputs/ch1.md --kind professional --course biology-101
```

Course IDs are lowercase. Each course gets its own `study.sqlite3`.

## 4. Start a programming course

```bash
# a public test you trust, in the course's own directory
data/programming/python-basics/public-tests/basic/double_test.py

.venv/Scripts/python.exe scripts/study.py programming python-basics report
```

When you want a submission executed, the workflow needs two things from you: an
explicit `--trusted-code` intent **and** the `--consent` token printed for that
exact submission. Without both, nothing runs and no grade is written.

## 5. See it work without a model

```bash
python examples/professional-course/run.py
python examples/programming-course/run.py
```

Both use a temporary workspace and print a JSON summary.

## 6. Check your install

```bash
.venv/Scripts/python.exe -B scripts/doctor.py
.venv/Scripts/python.exe -m pip check
.venv/Scripts/python.exe -B -m pytest -q tests
```

## Where to look when something refuses

| Message | Meaning |
|---|---|
| `Python 3.12 or 3.13 required` | the interpreter is outside the supported range |
| `learner authorisation required` | code execution needs `--consent` for that submission |
| `formal isolated coding judge unavailable; fail closed` | formal assessment is intentionally off |
| `database is missing required tables` | the course database was altered; do not "fix" it in place |
| `refusing to remove ... interpreter is running from inside it` | run the uninstall with a system Python |

More in [troubleshooting.md](troubleshooting.md).
