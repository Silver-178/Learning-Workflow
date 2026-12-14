"""P3.3 / P3.4 — run both learning loops end to end on synthetic fixtures.

These are programme-simulated learners. Nothing here is evidence of real
learning effectiveness: it verifies the workflow's state machine, not a person.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def project(tmp_path: Path) -> Path:
    """A minimal project root: the real scripts, a synthetic course, nothing else."""
    root = tmp_path / "project"
    scripts = root / "scripts"
    scripts.mkdir(parents=True)
    for source in sorted((ROOT / "scripts").glob("*.py")):
        (scripts / source.name).write_bytes(source.read_bytes())
    (root / "SKILL.md").write_text("---\nname: learning-workflow\n---\n", encoding="utf-8")
    return root


def run_cli(root: Path, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(root / "scripts" / "study.py"), *args],
        capture_output=True, text=True, cwd=root, input=stdin,
    )


# --------------------------------------------------------------------------
# P3.3 professional course loop
# --------------------------------------------------------------------------

def test_professional_course_loop(tmp_path):
    from study import Study
    from onboarding import save_schedule

    root = project(tmp_path)
    materials = root / "data" / "professional" / "pe-demo" / "materials"
    materials.mkdir(parents=True)
    (materials / "ch1.md").write_text(
        "# Chapter 1\n\nMuscle contraction requires ATP binding to myosin.\n", encoding="utf-8"
    )

    save_schedule(root, "professional", "pe-demo", "day", confirmed=True)
    study = Study(root, "professional", "pe-demo")
    try:
        # 1. empty course restores cleanly
        empty = study.report()
        assert empty["concepts"] == [] and empty["questions"] == []

        # 2. concept from the synthetic source
        study.concept({"id": "c1", "title": "muscle contraction", "prerequisites": []})

        # 3. frozen assessment grounded in the material
        study.freeze({
            "id": "q1", "concept": "c1", "prompt": "What must bind to myosin?",
            "source": {"kind": "material", "reference": "ch1.md", "page": 1},
            "type": "fill", "role": "basic", "answers": ["ATP"], "recall": True,
        })

        # 4. the public question must not leak the answer
        public = study.question("q1")
        assert set(public) >= {"id", "prompt", "source", "fingerprint"}
        assert "answers" not in public, "the frozen answer must not be part of the public question"
        assert "ATP" not in public["prompt"]

        # 5. correct submission, then grading from the frozen criteria
        study.submit({"id": "a1", "question": "q1", "answer": "ATP", "assistance": "solo", "confirmed": True})
        graded = study.grade("a1")["grade"]
        assert graded["passed"] is True
        assert graded["evidence"]["method"] == "deterministic"

        # 6. a wrong attempt is diagnosed and remediated
        study.freeze({
            "id": "q2", "concept": "c1", "prompt": "Which ion is released?",
            "source": {"kind": "material", "reference": "ch1.md", "page": 1},
            "type": "fill", "role": "basic", "answers": ["calcium"], "recall": True,
        })
        study.submit({"id": "a2", "question": "q2", "answer": "sodium", "assistance": "solo", "confirmed": True})
        failed = study.grade("a2")["grade"]
        assert failed["passed"] is False
        assert failed["error_tags"]

        study.remedy("a2", {"diagnosis": "confused the trigger ion", "plan": "re-read the coupling step",
                            "tags": ["concept"]})

        # 7. a genuinely different variant of the same family
        study.freeze({
            "id": "q3", "concept": "c1", "prompt": "Which ion triggers the contraction?",
            "source": {"kind": "material", "reference": "ch1.md", "page": 1},
            "type": "fill", "role": "variant", "variant_of": "q2",
            "answers": ["calcium"], "recall": True,
        })
        study.submit({"id": "a3", "question": "q3", "answer": "calcium", "assistance": "solo", "confirmed": True})
        assert study.grade("a3")["grade"]["passed"] is True

        # 8. delayed review is scheduled, not faked as done
        plan = study.plan({"mode": "exam", "minutes": 30, "exam_date": "2026-12-20"})
        assert plan["tasks"] is not None
        state = study.report()
        assert state["review_items"], "a recall item must enter the FSRS queue"
        assert all("due" in item for item in state["review_items"].values())

        # 9. the original attempt stays immutable
        rows = {row["id"]: row for row in study.conn.execute("SELECT id, body, grade FROM attempts")}
        assert rows["a2"]["grade"] is not None
        assert json.loads(rows["a2"]["body"])["answer"] == "sodium"
    finally:
        study.close()

    # 10. a brand-new process restores the same state
    result = run_cli(root, "professional", "pe-demo", "report")
    assert result.returncode == 0, result.stderr
    restored = json.loads(result.stdout)
    assert {c["id"] for c in restored["concepts"]} == {"c1"}
    assert len(restored["questions"]) == 3
    assert restored["review_items"]


# --------------------------------------------------------------------------
# P3.4 programming loop
# --------------------------------------------------------------------------

def test_programming_course_loop(tmp_path):
    from blueprint import validate
    from study import Study

    root = project(tmp_path)
    tests = root / "data" / "programming" / "py-demo" / "public-tests"
    tests.mkdir(parents=True)
    (tests / "double_test.py").write_text(
        "from double import double\n\ndef test_double():\n    assert double(2) == 4\n", encoding="utf-8"
    )
    variant_dir = tests / "variant"
    variant_dir.mkdir()
    (variant_dir / "double_test.py").write_text(
        "from double import double\n\ndef test_double_negative():\n    assert double(-3) == -6\n",
        encoding="utf-8",
    )

    # 1. blueprint validation before any state exists
    good = {"unit": "U1", "tasks": [{
        "id": "t1", "family": "audit", "goal": "implement double", "minutes": 20,
        "operation_points": 70, "explanation_points": 30, "independent_tasks": 1,
        "input": "spec", "output": "function", "validation": "public test",
    }]}
    assert validate(good)["ok"] is True
    bad = {"unit": "U1", "tasks": [dict(good["tasks"][0]), dict(good["tasks"][0])]}
    assert validate(bad)["ok"] is False

    study = Study(root, "programming", "py-demo")
    try:
        study.concept({"id": "c1", "title": "functions", "prerequisites": []})
        study.freeze({
            "id": "q1", "concept": "c1", "prompt": "implement double",
            "source": {"kind": "ai-generated", "reference": "synthetic fixture"},
            "type": "code", "role": "basic",
            "test_ref": {"path": "data/programming/py-demo/public-tests/double_test.py", "module": "double"},
        })

        # 2. no approval -> no execution, no grade
        study.submit({"id": "a1", "question": "q1", "answer": "def double(x):\n    return x * 2\n",
                      "assistance": "solo", "confirmed": True})
        with pytest.raises(ValueError, match="authorisation"):
            study.grade("a1", trusted=True)
        assert study.conn.execute("SELECT grade FROM attempts WHERE id='a1'").fetchone()["grade"] is None

        # 3. approval bound to the submission -> the frozen test runs
        token = study.consent_required("a1")
        correct = study.grade("a1", trusted=True, consent=token)["grade"]
        assert correct["passed"] is True
        assert correct["evidence"]["mode"] == "trusted-public-practice"

        # 4. a wrong answer is scored, tagged, and not silently passed
        study.freeze({
            "id": "q2", "concept": "c1", "prompt": "implement double again",
            "source": {"kind": "ai-generated", "reference": "synthetic fixture"},
            "type": "code", "role": "variant", "variant_of": "q1",
            "test_ref": {"path": "data/programming/py-demo/public-tests/variant/double_test.py", "module": "double"},
        })
        study.submit({"id": "a2", "question": "q2", "answer": "def double(x):\n    return x + 2\n",
                      "assistance": "hinted", "confirmed": True})
        wrong = study.grade("a2", trusted=True, consent=study.consent_required("a2"))["grade"]
        assert wrong["passed"] is False
        assert json.loads(study.conn.execute("SELECT body FROM attempts WHERE id='a2'").fetchone()["body"])["assistance"] == "hinted"

        # 5. formal hidden assessment stays closed
        with pytest.raises(ValueError, match="formal"):
            study.freeze({
                "id": "q9", "concept": "c1", "prompt": "formal", "role": "basic",
                "source": {"kind": "ai-generated", "reference": "synthetic fixture"},
                "type": "code", "purpose": "formal",
                "test_ref": {"path": "data/programming/py-demo/public-tests/double_test.py", "module": "double"},
            })

        # 6. course isolation
        other = Study(root, "programming", "other-demo")
        assert other.report()["questions"] == []
        other.close()
    finally:
        study.close()

    # 7. cross-process recovery of the programming course
    result = run_cli(root, "programming", "py-demo", "report")
    assert result.returncode == 0, result.stderr
    restored = json.loads(result.stdout)
    assert len(restored["questions"]) == 2
    assert restored["formal_coding_isolation"] is False


def test_interrupted_session_resume(tmp_path):
    """P3.4 — an interrupted unit resumes from a verified historical anchor."""
    from course_context import context

    root = project(tmp_path)
    course = root / "data" / "programming" / "py-demo"
    archive = course / "archive"
    archive.mkdir(parents=True)
    state = {"unit": "U2", "phase": "practice", "version": "v1", "gate": "open",
             "kind": "programming", "course": "py-demo"}
    state_bytes = json.dumps(state).encode("utf-8")
    (archive / "state.json").write_bytes(state_bytes)
    manifest = {"files": {"state.json": hashlib.sha256(state_bytes).hexdigest()}}
    manifest_bytes = json.dumps(manifest).encode("utf-8")
    (archive / "manifest.json").write_bytes(manifest_bytes)
    curriculum = {"version": 1, "lessons": [{"id": "U1"}, {"id": "U2"}]}
    curriculum_bytes = json.dumps(curriculum).encode("utf-8")
    (course / "curriculum.json").write_bytes(curriculum_bytes)
    (course / "context.json").write_text(json.dumps({
        "schema": 1, "kind": "programming", "course": "py-demo",
        "archive": "data/programming/py-demo/archive",
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "anchor": {"unit": "U2", "phase": "practice", "version": "v1", "gate": "open"},
        "curriculum": {"path": "data/programming/py-demo/curriculum.json",
                       "sha256": hashlib.sha256(curriculum_bytes).hexdigest(),
                       "version": 1, "planned_lessons": 2},
    }), encoding="utf-8")

    assert context(root, "programming", "py-demo", "2026-12-07")["unit"] == "U2"

    result = run_cli(root, "programming", "py-demo", "resume")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["unit"] == "U2"
    assert payload["historical_evidence_only"] is True
    assert payload["rewinds_mastery"] is False
