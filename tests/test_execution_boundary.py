"""P2.4 — code never runs without an approval bound to the exact submission."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

CODE = "def double(x):\n    return x * 2\n"
WRONG_CODE = "def double(x):\n    return x + 2\n"


def project(tmp_path: Path):
    from study import Study

    tests = tmp_path / "data" / "programming" / "demo" / "public-tests"
    tests.mkdir(parents=True)
    (tests / "double_test.py").write_text(
        "from double import double\n\ndef test_double():\n    assert double(2) == 4\n",
        encoding="utf-8",
    )

    study = Study(tmp_path, "programming", "demo")
    study.concept({"id": "c1", "title": "functions", "prerequisites": []})
    study.freeze({
        "id": "q1", "concept": "c1", "prompt": "implement double", "role": "basic",
        "source": {"kind": "ai-generated", "reference": "synthetic fixture"},
        "type": "code",
        "test_ref": {"path": "data/programming/demo/public-tests/double_test.py", "module": "double"},
    })
    return study


def submit(study, answer=CODE, attempt="a1"):
    study.submit({
        "id": attempt, "question": "q1", "answer": answer,
        "assistance": "solo", "confirmed": True,
    })
    return study.consent_required(attempt)


def test_grade_without_consent_is_refused_and_writes_nothing(tmp_path):
    study = project(tmp_path)
    try:
        submit(study)
        with pytest.raises(ValueError, match="authorisation"):
            study.grade("a1", trusted=True)
        row = study.conn.execute("SELECT grade FROM attempts WHERE id='a1'").fetchone()
        assert row["grade"] is None, "a refused grade must not be recorded"
    finally:
        study.close()


def test_grade_with_the_wrong_consent_is_refused(tmp_path):
    study = project(tmp_path)
    try:
        submit(study)
        other = submit(study, answer=WRONG_CODE, attempt="a2")
        with pytest.raises(ValueError, match="authorisation"):
            study.grade("a1", trusted=True, consent=other)
    finally:
        study.close()


def test_consent_is_bound_to_the_exact_bytes(tmp_path):
    study = project(tmp_path)
    try:
        first = submit(study, answer=CODE, attempt="a1")
        second = submit(study, answer=WRONG_CODE, attempt="a2")
        assert first != second, "different submissions must require different approvals"
    finally:
        study.close()


def test_grade_with_the_matching_consent_runs_the_frozen_test(tmp_path):
    study = project(tmp_path)
    try:
        token = submit(study)
        result = study.grade("a1", trusted=True, consent=token)
        grade = result["grade"]
        assert grade["evidence"]["mode"] == "trusted-public-practice"
        assert grade["evidence"]["passed"] == 1 and grade["evidence"]["total"] == 1
        assert grade["evidence"]["formal_isolation"] is False
        assert grade["consent"]["token"] == token
        assert grade["consent"]["bound_to"] == "submission-sha256"
    finally:
        study.close()


def test_a_tampered_test_file_is_refused(tmp_path):
    study = project(tmp_path)
    try:
        token = submit(study)
        target = tmp_path / "data" / "programming" / "demo" / "public-tests" / "double_test.py"
        target.write_text("def test_double():\n    assert True\n", encoding="utf-8")

        with pytest.raises(ValueError, match="frozen test|changed"):
            study.grade("a1", trusted=True, consent=token)
    finally:
        study.close()


def test_a_test_from_another_course_is_refused(tmp_path):
    study = project(tmp_path)
    try:
        token = submit(study)
        foreign = tmp_path / "data" / "programming" / "other" / "public-tests"
        foreign.mkdir(parents=True)
        (foreign / "double_test.py").write_text("def test_x():\n    assert True\n", encoding="utf-8")

        study.conn.execute(
            "UPDATE questions SET body=? WHERE id='q1'",
            (
                '{"concept":"c1","prompt":"implement double","role":"basic",'
                '"source":{"kind":"ai-generated","reference":"synthetic fixture"},'
                '"type":"code","test_ref":{"path":"data/programming/other/public-tests/double_test.py","module":"double"}}',
            ),
        )
        with pytest.raises(ValueError, match="approved|course|public test"):
            study.grade("a1", trusted=True, consent=token)
    finally:
        study.close()


def test_a_timed_out_run_commits_no_grade(tmp_path, monkeypatch):
    study = project(tmp_path)
    try:
        token = submit(study)

        def timeout(*args, **kwargs):
            raise subprocess.TimeoutExpired(cmd="pytest", timeout=20)

        monkeypatch.setattr(subprocess, "run", timeout)
        with pytest.raises(ValueError, match="timed out"):
            study.grade("a1", trusted=True, consent=token)
        row = study.conn.execute("SELECT grade FROM attempts WHERE id='a1'").fetchone()
        assert row["grade"] is None
    finally:
        study.close()


def test_formal_purpose_is_still_fail_closed(tmp_path):
    study = project(tmp_path)
    try:
        with pytest.raises(ValueError, match="formal"):
            study.freeze({
                "id": "q9", "concept": "c1", "prompt": "formal assessment", "role": "basic",
                "source": {"kind": "ai-generated", "reference": "synthetic fixture"},
                "type": "code", "purpose": "formal",
                "test_ref": {"path": "data/programming/demo/public-tests/double_test.py", "module": "double"},
            })
    finally:
        study.close()


def test_the_sandbox_claim_stays_honest():
    text = (ROOT / "scripts" / "grade.py").read_text(encoding="utf-8").lower()
    assert "not a security sandbox" in text or "not a sandbox" in text
    assert "harm\0" not in text
