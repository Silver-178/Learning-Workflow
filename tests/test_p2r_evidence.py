"""P2-R R02/R03 — course-owned archives, mandatory identity, and safe read-only SQLite."""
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


def build(tmp_path: Path, *, archive_rel: str | None = None, state=None, omit_manifest_state=False):
    course = tmp_path / "data" / "programming" / "demo"
    archive = course / "archive"
    archive.mkdir(parents=True)

    state_body = state if state is not None else {
        "unit": "U3", "phase": "practice", "version": "v2", "gate": "open",
        "kind": "programming", "course": "demo",
    }
    state_bytes = json.dumps(state_body).encode("utf-8")
    (archive / "state.json").write_bytes(state_bytes)
    notes = b"excerpt\n"
    (archive / "notes.md").write_bytes(notes)

    files = {"notes.md": sha(notes)}
    if not omit_manifest_state:
        files["state.json"] = sha(state_bytes)
    manifest_bytes = json.dumps({"files": files}).encode("utf-8")
    (archive / "manifest.json").write_bytes(manifest_bytes)

    curriculum = {"version": 2, "lessons": [{"id": "U1"}, {"id": "U2"}, {"id": "U3"}]}
    curriculum_bytes = json.dumps(curriculum).encode("utf-8")
    (course / "curriculum.json").write_bytes(curriculum_bytes)

    config = {
        "schema": 1, "kind": "programming", "course": "demo",
        "archive": archive_rel or "data/programming/demo/archive",
        "manifest_sha256": sha(manifest_bytes),
        "anchor": {"unit": "U3", "phase": "practice", "version": "v2", "gate": "open"},
        "curriculum": {
            "path": "data/programming/demo/curriculum.json",
            "sha256": sha(curriculum_bytes), "version": 2, "planned_lessons": 3,
        },
    }
    (course / "context.json").write_text(json.dumps(config), encoding="utf-8")
    return tmp_path


def test_a_course_owned_archive_is_accepted(tmp_path):
    from course_context import context

    build(tmp_path)
    result = context(tmp_path, "programming", "demo", "2026-12-07")
    assert result["unit"] == "U3"


def test_an_archive_outside_the_course_directory_is_refused(tmp_path):
    from course_context import context

    stray = tmp_path / "quarantine" / "elsewhere"
    stray.mkdir(parents=True)
    build(tmp_path, archive_rel="quarantine/elsewhere")
    with pytest.raises(ValueError, match="course"):
        context(tmp_path, "programming", "demo", "2026-12-07")


def test_an_archive_for_another_course_is_refused(tmp_path):
    from course_context import context

    other = tmp_path / "data" / "programming" / "other" / "archive"
    other.mkdir(parents=True)
    build(tmp_path)
    moved = tmp_path / "data" / "programming" / "demo" / "archive"
    for item in list(moved.iterdir()):
        (other / item.name).write_bytes(item.read_bytes())

    config_path = tmp_path / "data" / "programming" / "demo" / "context.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["archive"] = "data/programming/other/archive"
    config_path.write_text(json.dumps(config), encoding="utf-8")

    with pytest.raises(ValueError, match="course"):
        context(tmp_path, "programming", "demo", "2026-12-07")


@pytest.mark.parametrize("field", ["kind", "course"])
def test_state_must_declare_its_identity(tmp_path, field):
    from course_context import context

    state = {"unit": "U3", "phase": "practice", "version": "v2", "gate": "open",
             "kind": "programming", "course": "demo"}
    state.pop(field)
    build(tmp_path, state=state)
    with pytest.raises(ValueError, match="identity|kind|course"):
        context(tmp_path, "programming", "demo", "2026-12-07")


@pytest.mark.parametrize("field", ["unit", "phase", "version", "gate"])
def test_state_must_declare_every_anchor_field(tmp_path, field):
    from course_context import context

    state = {"unit": "U3", "phase": "practice", "version": "v2", "gate": "open",
             "kind": "programming", "course": "demo"}
    state.pop(field)
    build(tmp_path, state=state)
    with pytest.raises(ValueError, match="anchor|identity"):
        context(tmp_path, "programming", "demo", "2026-12-07")


def test_state_must_be_covered_by_the_manifest(tmp_path):
    from course_context import context

    build(tmp_path, omit_manifest_state=True)
    with pytest.raises(ValueError, match="state"):
        context(tmp_path, "programming", "demo", "2026-12-07")


def test_read_only_history_query_handles_awkward_paths(tmp_path):
    """Spaces, '#', '%' and non-ASCII must not break the read-only URI."""
    from course_context import existing_attempt_count

    root = tmp_path / "学习 资料#1" / "100% 完成"
    db = root / "data" / "programming" / "demo" / "study.sqlite3"
    db.parent.mkdir(parents=True)
    connection = sqlite3.connect(db)
    connection.executescript("CREATE TABLE attempts(id TEXT PRIMARY KEY);")
    connection.executemany("INSERT INTO attempts VALUES(?)", [("a1",), ("a2",), ("a3",)])
    connection.commit()
    connection.close()

    assert existing_attempt_count(root, "programming", "demo") == 3


def test_reading_history_does_not_modify_the_archive(tmp_path):
    from course_context import context

    build(tmp_path)
    archive = tmp_path / "data" / "programming" / "demo" / "archive"
    before = {p.name: p.read_bytes() for p in archive.iterdir()}
    context(tmp_path, "programming", "demo", "2026-12-07")
    after = {p.name: p.read_bytes() for p in archive.iterdir()}
    assert before == after
