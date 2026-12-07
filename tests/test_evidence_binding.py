"""P2.3 — historical evidence must be bound to its course, not merely hash-consistent."""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build(tmp_path: Path, *, manifest_files=None, state=None, config_patch=None) -> Path:
    archive = tmp_path / "data" / "programming" / "demo" / "archive"
    archive.mkdir(parents=True)

    state_body = state if state is not None else {
        "unit": "U3", "phase": "practice", "version": "v2", "gate": "open",
        "kind": "programming", "course": "demo",
    }
    state_bytes = json.dumps(state_body).encode("utf-8")
    (archive / "state.json").write_bytes(state_bytes)
    notes_bytes = b"excerpt\n"
    (archive / "notes.md").write_bytes(notes_bytes)

    default_files = {"state.json": sha(state_bytes), "notes.md": sha(notes_bytes)}
    files = manifest_files(default_files, archive) if manifest_files else default_files
    manifest_bytes = json.dumps({"files": files}).encode("utf-8")
    (archive / "manifest.json").write_bytes(manifest_bytes)

    curriculum = {"version": 2, "lessons": [{"id": "U1"}, {"id": "U2"}, {"id": "U3"}]}
    curriculum_bytes = json.dumps(curriculum).encode("utf-8")
    course_dir = tmp_path / "data" / "programming" / "demo"
    course_dir.mkdir(parents=True, exist_ok=True)
    (course_dir / "curriculum.json").write_bytes(curriculum_bytes)

    config = {
        "schema": 1, "kind": "programming", "course": "demo",
        "archive": "data/programming/demo/archive",
        "manifest_sha256": sha(manifest_bytes),
        "anchor": {"unit": "U3", "phase": "practice", "version": "v2", "gate": "open"},
        "curriculum": {
            "path": "data/programming/demo/curriculum.json",
            "sha256": sha(curriculum_bytes), "version": 2, "planned_lessons": 3,
        },
    }
    if config_patch:
        config_patch(config)
    (course_dir / "context.json").write_text(json.dumps(config), encoding="utf-8")
    return tmp_path


def test_a_manifest_entry_cannot_escape_the_archive(tmp_path):
    from course_context import context

    def escape(default, archive):
        outside = archive.parent / "outside.json"
        outside.write_text("{}", encoding="utf-8")
        return {**default, "../outside.json": sha(b"{}")}

    build(tmp_path, manifest_files=escape)
    with pytest.raises(ValueError):
        context(tmp_path, "programming", "demo", "2026-12-07")


def test_state_must_be_covered_by_the_manifest(tmp_path):
    from course_context import context

    def omit_state(default, archive):
        return {"notes.md": default["notes.md"]}

    build(tmp_path, manifest_files=omit_state)
    with pytest.raises(ValueError, match="state"):
        context(tmp_path, "programming", "demo", "2026-12-07")


def test_state_identity_must_match_the_course(tmp_path):
    from course_context import context

    build(tmp_path, state={
        "unit": "U3", "phase": "practice", "version": "v2", "gate": "open",
        "kind": "programming", "course": "another-course",
    })
    with pytest.raises(ValueError, match="course|identity"):
        context(tmp_path, "programming", "demo", "2026-12-07")


def test_a_valid_context_still_works(tmp_path):
    from course_context import context

    build(tmp_path)
    result = context(tmp_path, "programming", "demo", "2026-12-07")
    assert result["unit"] == "U3"
    assert result["historical_evidence_only"] is True


def test_attempt_count_refuses_a_corrupt_database(tmp_path):
    from course_context import existing_attempt_count

    db = tmp_path / "data" / "programming" / "demo" / "study.sqlite3"
    db.parent.mkdir(parents=True)
    db.write_bytes(b"not a database")

    with pytest.raises(ValueError):
        existing_attempt_count(tmp_path, "programming", "demo")


def test_attempt_count_refuses_a_database_without_the_attempts_table(tmp_path):
    from course_context import existing_attempt_count

    db = tmp_path / "data" / "programming" / "demo" / "study.sqlite3"
    db.parent.mkdir(parents=True)
    connection = sqlite3.connect(db)
    connection.executescript("CREATE TABLE concepts(id TEXT PRIMARY KEY);")
    connection.commit()
    connection.close()

    with pytest.raises(ValueError):
        existing_attempt_count(tmp_path, "programming", "demo")


def test_attempt_count_reads_a_healthy_database(tmp_path):
    from course_context import existing_attempt_count

    db = tmp_path / "data" / "programming" / "demo" / "study.sqlite3"
    db.parent.mkdir(parents=True)
    connection = sqlite3.connect(db)
    connection.executescript("CREATE TABLE attempts(id TEXT PRIMARY KEY);")
    connection.executemany("INSERT INTO attempts VALUES(?)", [("a1",), ("a2",)])
    connection.commit()
    connection.close()

    assert existing_attempt_count(tmp_path, "programming", "demo") == 2


# --------------------------------------------------------------------------
# blueprint hardening
# --------------------------------------------------------------------------

def blueprint(**overrides) -> dict:
    task = {
        "id": "t1", "family": "audit", "goal": "trace", "minutes": 30,
        "operation_points": 70, "explanation_points": 30, "independent_tasks": 1,
        "input": "pseudocode", "output": "table", "validation": "self-check",
    }
    task.update(overrides.pop("task", {}))
    doc = {"unit": "U3", "tasks": [task]}
    doc.update(overrides)
    return doc


def test_duplicate_task_ids_are_rejected():
    from blueprint import validate

    doc = blueprint()
    doc["tasks"].append(dict(doc["tasks"][0]))
    result = validate(doc)
    assert result["ok"] is False
    assert any("duplicate" in error for error in result["errors"])


def test_oversized_input_is_rejected():
    from blueprint import validate

    many = {"unit": "U3", "tasks": [dict(blueprint()["tasks"][0], id=f"t{i}") for i in range(500)]}
    assert validate(many)["ok"] is False

    long_text = blueprint(task={"goal": "x" * 5000})
    assert validate(long_text)["ok"] is False


def test_invalid_structure_is_rejected():
    from blueprint import validate

    assert validate({"unit": "U3", "tasks": "nope"})["ok"] is False
    assert validate({"unit": 3, "tasks": [1, 2]})["ok"] is False
