#!/usr/bin/env python3
"""Professional-course example.

Runs the whole loop against a temporary workspace built from a synthetic
chapter, so nothing is written into the repository and nothing personal is
involved.

    python examples/professional-course/run.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from study import Study  # noqa: E402

CHAPTER = """# Chapter 1 — Muscle contraction

Myosin heads must bind ATP before they can detach from actin.
Calcium released from the sarcoplasmic reticulum triggers tropomyosin movement.
ATP hydrolysis supplies the energy that resets the head.

(Synthetic text written for this example. It is not from any real textbook.)
"""


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="lw-professional-") as temp:
        root = Path(temp)
        materials = root / "data" / "professional" / "demo-course" / "materials"
        materials.mkdir(parents=True)
        (materials / "ch1.md").write_text(CHAPTER, encoding="utf-8")

        study = Study(root, "professional", "demo-course")
        try:
            session = study.start_lesson()
            assert study.report()["concepts"] == [], "a new course starts empty"
            study.concept({"id": "c1", "title": "muscle contraction", "prerequisites": []})

            study.freeze({
                "id": "q1", "concept": "c1", "prompt": "What must bind to myosin before it detaches?",
                "source": {"kind": "material", "reference": "ch1.md", "page": 1},
                "type": "fill", "role": "basic", "answers": ["ATP"], "recall": True,
            })

            public = study.question("q1")
            assert "answers" not in public, "the frozen answer must not be shown before submission"

            study.submit({"id": "a1", "question": "q1", "answer": "ATP",
                          "assistance": "solo", "confirmed": True})
            first = study.grade("a1")["grade"]
            assert first["passed"] is True

            study.freeze({
                "id": "q2", "concept": "c1", "prompt": "Which ion triggers the contraction?",
                "source": {"kind": "material", "reference": "ch1.md", "page": 1},
                "type": "fill", "role": "basic", "answers": ["calcium"], "recall": True,
            })
            study.submit({"id": "a2", "question": "q2", "answer": "sodium",
                          "assistance": "solo", "confirmed": True})
            second = study.grade("a2")["grade"]
            assert second["passed"] is False, "a wrong answer must not pass"

            study.remedy("a2", {"diagnosis": "confused the trigger ion",
                                "plan": "re-read the excitation-contraction coupling step",
                                "tags": ["concept"]})

            study.freeze({
                "id": "q3", "concept": "c1", "prompt": "Name the ion released by the sarcoplasmic reticulum.",
                "source": {"kind": "material", "reference": "ch1.md", "page": 1},
                "type": "fill", "role": "variant", "variant_of": "q2",
                "answers": ["calcium"], "recall": True,
            })
            study.submit({"id": "a3", "question": "q3", "answer": "calcium",
                          "assistance": "solo", "confirmed": True})
            assert study.grade("a3")["grade"]["passed"] is True

            completed = study.complete_lesson(session["id"])
            state = study.report()
            plan = study.plan({"mode": "exam", "minutes": 30, "exam_date": "2026-12-20"})

            print(json.dumps({
                "concepts": [c["id"] for c in state["concepts"]],
                "questions": len(state["questions"]),
                "answered_questions": sum(1 for q in state["questions"] if q["attempted"]),
                "review_queue": len(state["review_items"]),
                "lesson_number": completed["lesson_number"],
                "completed_lessons": state["schedule"]["completed_lessons"],
                "planned_tasks": len(plan["tasks"]),
                "first_attempt_passed": first["passed"],
                "wrong_attempt_passed": second["passed"],
                "variant_passed": True,
            }, indent=2))
        finally:
            study.close()

    print("professional example: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
