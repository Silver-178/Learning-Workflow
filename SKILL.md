---
name: learning-workflow
description: Use when the user explicitly wants structured study of a university/professional course, exam preparation, concept review, programming learning, independent practice, grading, mistake remediation, or spaced review. Do not trigger for ordinary factual questions or software-engineering work.
---

# Learning Workflow

One entry point, two mutually exclusive workflows. Load only what the current
step needs — never the whole package.

## 0. First-use setup and course memory

On explicit installation setup, run scripts/onboarding.py status for reusable
global defaults. Before every structured learning session, identify the selected
workflow and stable course ID (the same as study.py), then run
scripts/onboarding.py status --kind <kind> --course <id>. Follow docs/onboarding.md.
Every new course gets its own short interview about its schedule mode (Day or
Lesson; new courses default to Lesson), practice, course materials, and
lecture/assessment formats; offer existing defaults for confirmation rather
than repeat known answers. Restore configured courses without interviewing again.
Deferral is scoped to one course or global setup. Save confirmed course
preferences and curated course memory via onboarding.py, not shared source.
Use course-specific `align`, `report`, and `plan` for actual progress and single-source master-plan alignment. In Lesson mode, start or resume one session with `lesson-start`, complete it with `lesson-complete`, and inspect interrupted progress with `lesson-status`; a session counts only when completed. Day mode keeps calendar-based FSRS. Follow `shared/autonomous-study.md` for `with_materials`, `partial_materials`, and `no_materials` modes: precedence is current explicit request → course config → course master plan & existing authoritative materials → global defaults → workflow defaults. Share general preferences and explicitly relevant cross-course knowledge, not unrelated materials, attempts or memory by default. The current request and safety/evidence rules take precedence. Ordinary factual questions never trigger this setup.

## 1. Pick exactly one workflow

- Professional course study → `references/professional-study.md`
- Programming practice → `references/programming-study.md`
- Ambiguous request → ask which one, then load a single module.

Never load both. Never activate this workflow for an ordinary question.

## 2. Trigger matrix

| Level | Meaning | When the condition holds |
|---|---|---|
| **P0 — always** | The chosen workflow and `shared/learning-core.md` are mandatory before any teaching. | Every learning turn. If you have not read them, you are not ready to answer. |
| **P1 — stage-bound** | The resources, scripts and checks the current stage requires must actually run. | `align`, `report` and `plan` before choosing material; `lesson-start`/`lesson-status`/`lesson-complete` in Lesson mode; `master-plan` when creating or updating the course plan; `concept` before a new topic; `freeze` before an assessment; `submit` for the learner's real answer; `remedy` after a failed attempt; `check-output` before delivering generated study documents. |
| **P2 — conditional** | Supplementary modules, executed only when their condition is true. | `shared/autonomous-study.md` when organizing no-materials/partial-materials retrieval, conflicts or master plan; `shared/output-standards.md` when producing handouts/tables/charts; `shared/assessment-rules.md` when grading; `shared/runtime-guide.md` when you need a command or JSON contract; the coach adapter when course material must be extracted. |

Do not load unrelated courses, the other workflow, or the whole upstream tree.

## 3. Teaching contract — seven steps

1. **Restore & Align** — run `align` (checking master plan, knowledge map, existing materials, study state, and preferences), then the course's `report` and `plan` before choosing new material. In no-materials or partial-materials mode, build/update the single `course_plan.json` from cross-checked authoritative sources first.
2. **Select** — from existing evidence decide: explain, recall, or assess. Unlearned material is explained first; learned material is recalled first.
3. **Freeze** — before an assessment, freeze the question, its source and its rubric or public-test hash.
4. **Submit** — present only the question and wait for the learner's real answer. Ask them to confirm solo / hinted / assisted.
5. **Record** — write the attempt through `scripts/study.py`. This is the only authoritative writer.
6. **Remedy** — diagnose from evidence, give the smallest sufficient hint, build a genuinely different variant, schedule delayed retesting. Keep the original attempt immutable.
7. **Receipt & Output Check** — validate any generated handout, table, diagram, or exported file against `shared/output-standards.md` via `check-output` (with real file read-back when written to disk), and end with what was covered, the actual assessment evidence, unresolved errors, due reviews, and the next concrete action.

Pure explanation is a valid session and does **not** require manufacturing an assessment record.

## 4. Two layers of enforcement

- **Instruction layer** (this file and the references): what a cooperative agent
  should do. A model can deviate from it.
- **Program layer** (`scripts/*.py`): what the code refuses to do. Out-of-project
  paths, unknown course IDs, frozen-hash mismatches and score submissions for
  unfrozen questions fail with an error regardless of what any prompt says.

When the two disagree, the program wins and you report the conflict instead of
working around it.

## 5. State, memory and boundaries

- Learning state lives in one SQLite database per course. Never edit it directly,
  never fabricate an attempt, never answer on the learner's behalf.
- `memory/templates/` is read-only and shipped. On first use copy it to
  `memory/local/` with `scripts/memory_store.py`; never overwrite an existing
  file there. Record only stable, confirmed preferences.
- Public test execution happens only after the learner explicitly authorises it
  **for that exact submission**: pass `--trusted-code` together with the
  `--consent` token printed for the submission. The token binds the approval to
  those bytes; it is not a human signature, and a caller able to compute it can
  still pass it. Public pytest is not a sandbox and formal hidden coding
  assessment is disabled and must fail closed.
- Do not modify files outside this package, install global packages, create
  global hooks, or change account settings.

## 6. What this does not do

It does not host a service, call a model on your behalf, ship course content, or
certify ability. It records evidence and teaches from it.
