#!/usr/bin/env python3
"""Programming example.

Runs the programming loop against a temporary workspace with a synthetic
exercise, including the consent boundary and an independent variant.

    python examples/programming-course/run.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from blueprint import validate  # noqa: E402
from study import Study  # noqa: E402

BLUEPRINT = {
    "unit": "U1",
    "tasks": [{
        "id": "t1", "family": "audit", "goal": "implement double(x)",
        "minutes": 20, "operation_points": 70, "explanation_points": 30,
        "independent_tasks": 1, "input": "function signature",
        "output": "working function", "validation": "public test",
    }],
}
CORRECT = "def double(x):\n    return x * 2\n"
WRONG = "def double(x):\n    return x + 2\n"


def write_test(directory: Path, body: str) -> str:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "double_test.py").write_text(body, encoding="utf-8")
    return (directory / "double_test.py").as_posix()


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="lw-programming-") as temp:
        root = Path(temp)
        base = root / "data" / "programming" / "demo-course" / "public-tests"
        write_test(base / "basic", "from double import double\n\ndef test_double():\n    assert double(2) == 4\n")
        write_test(base / "variant", "from double import double\n\ndef test_negative():\n    assert double(-3) == -6\n")

        assert validate(BLUEPRINT)["ok"] is True
        duplicated = {"unit": "U1", "tasks": [BLUEPRINT["tasks"][0], BLUEPRINT["tasks"][0]]}
        assert validate(duplicated)["ok"] is False, "duplicate task ids are invalid"

        study = Study(root, "programming", "demo-course")
        try:
            session = study.start_lesson()
            study.concept({"id": "c1", "title": "functions", "prerequisites": []})
            study.freeze({
                "id": "q1", "concept": "c1", "prompt": "implement double(x)",
                "source": {"kind": "ai-generated", "reference": "synthetic exercise"},
                "type": "code", "role": "basic",
                "test_ref": {"path": "data/programming/demo-course/public-tests/basic/double_test.py",
                             "module": "double"},
            })
            study.submit({"id": "a1", "question": "q1", "answer": CORRECT,
                          "assistance": "solo", "confirmed": True})

            refused = False
            try:
                study.grade("a1", trusted=True)
            except ValueError:
                refused = True
            assert refused, "code must not run without an explicit approval"
            assert study.conn.execute(
                "SELECT grade FROM attempts WHERE id='a1'").fetchone()["grade"] is None

            token = study.consent_required("a1")
            passed = study.grade("a1", trusted=True, consent=token)["grade"]
            assert passed["passed"] is True
            assert passed["evidence"]["mode"] == "trusted-public-practice"
            assert passed["evidence"]["formal_isolation"] is False

            study.freeze({
                "id": "q2", "concept": "c1", "prompt": "implement double(x) again",
                "source": {"kind": "ai-generated", "reference": "synthetic exercise"},
                "type": "code", "role": "variant", "variant_of": "q1",
                "test_ref": {"path": "data/programming/demo-course/public-tests/variant/double_test.py",
                             "module": "double"},
            })
            study.submit({"id": "a2", "question": "q2", "answer": WRONG,
                          "assistance": "hinted", "confirmed": True})
            failed = study.grade("a2", trusted=True, consent=study.consent_required("a2"))["grade"]
            assert failed["passed"] is False

            formal_refused = False
            try:
                study.freeze({
                    "id": "q3", "concept": "c1", "prompt": "formal", "role": "basic",
                    "source": {"kind": "ai-generated", "reference": "synthetic exercise"},
                    "type": "code", "purpose": "formal",
                    "test_ref": {"path": "data/programming/demo-course/public-tests/basic/double_test.py",
                                 "module": "double"},
                })
            except ValueError:
                formal_refused = True
            assert formal_refused, "formal hidden assessment must stay closed"

            completed = study.complete_lesson(session["id"])
            state = study.report()
            print(json.dumps({
                "questions": len(state["questions"]),
                "answered_questions": sum(1 for q in state["questions"] if q["attempted"]),
                "lesson_number": completed["lesson_number"],
                "completed_lessons": state["schedule"]["completed_lessons"],
                "approval_required": refused,
                "correct_submission_passed": passed["passed"],
                "wrong_submission_passed": failed["passed"],
                "formal_assessment_refused": formal_refused,
                "formal_isolation": state["formal_coding_isolation"],
            }, indent=2))
        finally:
            study.close()

    print("programming example: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
