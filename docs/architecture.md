# Architecture

The package is deliberately small: markdown rules for the agent, Python for
anything that must be deterministic, and one SQLite file per course.

## Layers

```
client (any agent)
   │  reads
   ▼
SKILL.md ──► references/{professional,programming}-study.md   ← one at a time
   │              │
   │              └──► shared/{learning-core,autonomous-study,output-standards,assessment-rules,runtime-guide}.md
   ▼
scripts/study.py  ── the only writer of learning state
   ├── scripts/course_plan.py    single master plan, source governance & 5-point align
   ├── scripts/output_quality.py multi-platform output check & real file/DOCX read-back
   ├── scripts/grade.py          frozen public-test execution
   ├── scripts/course_context.py historical anchors (read-only)
   ├── scripts/blueprint.py      lesson structure validation (pure)
   ├── scripts/memory_store.py   template → memory/local/
   ├── scripts/maintenance.py    safe uninstall
   └── scripts/safe_paths.py     every filesystem boundary
```

Two of these matter more than the rest.

**`study.py` is the single writer.** Concepts, questions and attempts live in
one SQLite database per course. Nothing else may write them: not a skill file,
not a client, not a helper script. Grading is derived from the frozen question
and the stored attempt, so a report can always be recomputed from evidence.

**`safe_paths.py` is the single boundary.** Every read, write, walk and delete
resolves through it. It refuses drive roots, UNC roots, the user home and its
ancestors, relative or missing roots, and any link in the path or its ancestry.
Project identity is checked by the `SKILL.md` entry name plus the presence of
the guard module, so "a folder with a scripts directory" is not accepted.

## Why the agent cannot simply write the database

Instruction-layer rules can be ignored by a model. The program layer cannot be
argued with: an unknown schema version raises, a missing table raises, a frozen
test whose hash changed raises, a submission without a matching consent token
raises. When the two layers disagree, the program wins and the conflict is
reported instead of worked around.

## State model

| Table | Holds |
|---|---|
| `concepts` | one row per knowledge point, with prerequisites |
| `questions` | frozen prompts, sources, answers or rubrics, test hashes |
| `attempts` | the learner's real submission, assistance level, grade |
| `study_sessions` | Lesson start/resume/completion and the monotonically increasing Lesson number |
| `lesson_review_state` | per-anchor Lesson interval, next due Lesson and successful repetitions |
| `lesson_review_attempts` | eligible solo recall grades bound to the active Lesson session |
| `review_schedule_events` | whether each eligible recall grade belongs to Day/FSRS or Lesson scheduling |

Mastery and the mistake book remain derived from attempts. Day review cards are
replayed through FSRS; Lesson review state is updated transactionally only when
a session is explicitly completed. The two schedulers are independent.

When a course defines a master plan, it lives in one file per course:
`data/<kind>/<course>/course_plan.json` (validated and written atomically by
`scripts/course_plan.py`). It holds `material_mode` (`with_materials`,
`partial_materials`, or `no_materials`), protected goals and exam scope, curated
sources with epistemic status (`verified`, `inferred`, `disputed`), the unit
prerequisite DAG (`knowledge_map`), conflicts, and knowledge gaps. The per-course
Day/Lesson choice is stored separately in `data/<kind>/<course>/schedule.json`;
it does not enter or overwrite the master plan. `study.py align`
performs a read-only 5-point check before teaching, and `study.py check-output`
(`scripts/output_quality.py`) validates generated handouts and `.md`/`.docx` files
against the resolved target platform (`obsidian`, `word`, `markdown`, or
`plain_text`).

Day-mode FSRS scheduling and Lesson-mode scheduling live in the same per-course
database. Day mode uses calendar timestamps. Lesson mode counts completed
sessions only: the first recall is due next Lesson, then successful reviews
expand to 2, 4 and 8 Lessons; failure resets to the next Lesson. An interrupted
session resumes under the same ID and does not advance the counter. A review
that is not due cannot be marked done.

## Execution boundary

`grade.py` runs a frozen public test in a scratch directory with a filtered
environment and a timeout. It is explicit that this is **not** a sandbox: no
filesystem, network or process isolation. Formal hidden assessment therefore
fails closed until a real OS-level boundary exists.

## Historical anchors

`course_context.py` lets a course resume from a verified historical point. The
course declares its archive, anchor and curriculum; every hash is checked and
the archive must live inside the course's own directory. What comes back is
**historical evidence only** — it never rewrites mastery, and a newer attempt
count cannot move the anchor.

Hash integrity proves the archive is internally consistent and unchanged since
the course config was written. It does not prove the records are authentic.

## Determinism

Same input, same output:

- the release build sorts entries and pins zip timestamps, so two builds from one
  commit produce identical bytes;
- validation is pure where it can be (`blueprint.py`, `safe_paths.py`);
- anything that touches state takes a bounded path and an explicit transaction.
