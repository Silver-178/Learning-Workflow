# Examples

Two runnable examples that exercise the real workflow code. Each one builds its
own workspace in the system temporary directory, writes nothing into this
repository, and needs no network access or model call.

| Example | What it shows |
|---|---|
| `professional-course/run.py` | synthetic chapter → concept → frozen question → submission → grading → remediation → variant → FSRS review queue |
| `programming-course/run.py` | lesson blueprint → frozen public test → refusal without approval → approved run → wrong answer → variant → formal assessment refused |

Run them from the repository root, after installing dependencies:

```bash
python examples/professional-course/run.py
python examples/programming-course/run.py
```

Each prints a short JSON summary and `... OK`, then exits 0.

## What these are not

The "learner" here is a script. These examples prove the workflow's state
machine runs and refuses what it should refuse. They are **not** evidence of
learning effectiveness, teaching quality, or real-learner outcomes.

## Why the workspace is temporary

The learning database is runtime data. If an example wrote it next to its own
source, it would end up in Git. Every example therefore creates a fresh
directory under the system temp path and discards it on exit. The repository
stays clean; `git status` after running both examples shows no change.
