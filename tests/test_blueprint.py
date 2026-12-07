"""P1.5 — read-only lesson blueprint validation."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

TASK_FIELDS = (
    "id", "family", "goal", "minutes", "operation_points",
    "explanation_points", "independent_tasks", "input", "output", "validation",
)


def blueprint(**overrides) -> dict:
    task = {
        "id": "t1", "family": "audit", "goal": "trace the loop",
        "minutes": 30, "operation_points": 70, "explanation_points": 30,
        "independent_tasks": 1, "input": "pseudocode", "output": "trace table",
        "validation": "self-check against the boundary cases",
    }
    task.update(overrides.pop("task", {}))
    doc = {"unit": "U3", "tasks": [task]}
    doc.update(overrides)
    return doc


def test_a_valid_blueprint_passes():
    from blueprint import validate

    result = validate(blueprint())
    assert result["ok"] is True
    assert result["errors"] == []


def test_missing_required_field_is_reported_by_name():
    from blueprint import validate

    doc = blueprint()
    del doc["tasks"][0]["validation"]
    result = validate(doc)
    assert result["ok"] is False
    assert any("validation" in error for error in result["errors"])


def test_points_must_total_one_hundred():
    from blueprint import validate

    result = validate(blueprint(task={"operation_points": 60}))
    assert result["ok"] is False
    assert any("100" in error for error in result["errors"])


def test_non_positive_minutes_are_rejected():
    from blueprint import validate

    result = validate(blueprint(task={"minutes": 0}))
    assert result["ok"] is False
    assert any("minutes" in error for error in result["errors"])


def test_negative_points_are_rejected():
    from blueprint import validate

    result = validate(blueprint(task={"operation_points": 120, "explanation_points": -20}))
    assert result["ok"] is False
    assert any("explanation_points" in error for error in result["errors"])


def test_unknown_fields_are_rejected():
    from blueprint import validate

    result = validate(blueprint(task={"teacher_answer": "42"}))
    assert result["ok"] is False
    assert any("teacher_answer" in error for error in result["errors"])


def test_empty_task_list_is_rejected():
    from blueprint import validate

    assert validate({"unit": "U3", "tasks": []})["ok"] is False
    assert validate({"tasks": [blueprint()["tasks"][0]]})["ok"] is False


def test_non_object_input_is_rejected():
    from blueprint import validate

    for bad in (None, [], "U3", 3):
        result = validate(bad)
        assert result["ok"] is False
        assert result["errors"]


def test_validation_never_writes_anything(tmp_path):
    from blueprint import validate

    before = {p.as_posix() for p in tmp_path.rglob("*")}
    validate(blueprint())
    validate({"unit": "", "tasks": [{}]})
    after = {p.as_posix() for p in tmp_path.rglob("*")}
    assert before == after


def test_check_lesson_cli_prints_json(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    for source in sorted((ROOT / "scripts").glob("*.py")):
        (scripts / source.name).write_bytes(source.read_bytes())
    (tmp_path / "upstream").mkdir()
    (tmp_path / "resources").mkdir()

    payload = tmp_path / "blueprint.json"
    payload.write_text(json.dumps(blueprint()), encoding="utf-8")

    result = subprocess.run(
        [sys.executable, "-B", str(scripts / "study.py"), "programming", "demo",
         "check-lesson", "--input", "blueprint.json"],
        capture_output=True, text=True, cwd=tmp_path,
    )
    assert result.returncode == 0, result.stderr
    parsed = json.loads(result.stdout)
    assert parsed["ok"] is True
    assert not (tmp_path / "data").exists(), "blueprint validation must not create state"
