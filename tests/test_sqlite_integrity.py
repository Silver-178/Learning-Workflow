"""P2.2 — the state database must refuse unknown or damaged files instead of rebuilding them."""
import sqlite3
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def prepare(tmp_path: Path, *, version: int = 1) -> Path:
    db = tmp_path / "data" / "programming" / "demo" / "study.sqlite3"
    db.parent.mkdir(parents=True)
    connection = sqlite3.connect(db)
    connection.executescript(
        "CREATE TABLE concepts(id TEXT PRIMARY KEY, body TEXT NOT NULL);"
        "CREATE TABLE questions(id TEXT PRIMARY KEY, concept TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL, invalid_reason TEXT);"
        "CREATE TABLE attempts(id TEXT PRIMARY KEY, question TEXT NOT NULL, body TEXT NOT NULL, submitted TEXT NOT NULL, grade TEXT, graded TEXT, remedy TEXT);"
        f"PRAGMA user_version={version};"
    )
    connection.commit()
    connection.close()
    return db


def test_a_fresh_course_creates_the_schema(tmp_path):
    from study import Study

    study = Study(tmp_path, "programming", "demo")
    try:
        assert study.conn.execute("PRAGMA user_version").fetchone()[0] == 1
    finally:
        study.close()


def test_unknown_schema_version_is_refused(tmp_path):
    from study import Study

    prepare(tmp_path, version=99)
    with pytest.raises(ValueError, match="schema"):
        Study(tmp_path, "programming", "demo")


def test_a_corrupt_database_is_refused_and_left_alone(tmp_path):
    from study import Study

    db = tmp_path / "data" / "programming" / "demo" / "study.sqlite3"
    db.parent.mkdir(parents=True)
    payload = b"this is not a sqlite database at all"
    db.write_bytes(payload)

    with pytest.raises(ValueError, match="database"):
        Study(tmp_path, "programming", "demo")
    assert db.read_bytes() == payload, "a refused database must not be rewritten"


def test_missing_tables_are_refused_instead_of_recreated(tmp_path):
    from study import Study

    db = prepare(tmp_path)
    connection = sqlite3.connect(db)
    connection.executescript("DROP TABLE attempts;")
    connection.commit()
    connection.close()

    with pytest.raises(ValueError, match="table"):
        Study(tmp_path, "programming", "demo")

    connection = sqlite3.connect(db)
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    connection.close()
    assert "attempts" not in tables, "the refusal must not have silently recreated the table"


def _register(study, concept_id="c1", question_id="q1"):
    study.concept({"id": concept_id, "title": "loop", "prerequisites": []})
    study.freeze({
        "id": question_id, "concept": concept_id, "prompt": "trace it",
        "source": {"kind": "material", "reference": "a.md", "page": 1},
        "type": "fill", "role": "basic", "answers": ["3"], "recall": True,
    })


def test_repeated_submit_is_idempotent(tmp_path):
    from study import Study

    study = Study(tmp_path, "programming", "demo")
    try:
        _register(study)
        payload = {"id": "a1", "question": "q1", "answer": "3", "assistance": "solo", "confirmed": True}
        study.submit(payload)
        study.submit(payload)
        count = study.conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
        assert count == 1
    finally:
        study.close()


def test_concurrent_submits_of_the_same_attempt_write_one_row(tmp_path):
    from study import Study

    study = Study(tmp_path, "programming", "demo")
    try:
        _register(study)
    finally:
        study.close()

    payload = {"id": "a1", "question": "q1", "answer": "3", "assistance": "solo", "confirmed": True}
    errors = []

    def worker():
        try:
            instance = Study(tmp_path, "programming", "demo")
            try:
                instance.submit(payload)
            finally:
                instance.close()
        except Exception as exc:  # recorded, asserted below
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    study = Study(tmp_path, "programming", "demo")
    try:
        count = study.conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
    finally:
        study.close()
    assert count == 1
    assert not errors, f"concurrent submits raised: {errors[:2]}"


def test_a_failed_transaction_leaves_no_partial_row(tmp_path):
    from study import Study

    study = Study(tmp_path, "programming", "demo")
    try:
        _register(study)
        with pytest.raises(ValueError):
            with study.tx():
                study.conn.execute(
                    "INSERT INTO attempts VALUES('aX','q1','{}','now',NULL,NULL,NULL)"
                )
                raise ValueError("forced failure")
        assert study.conn.execute("SELECT COUNT(*) FROM attempts WHERE id='aX'").fetchone()[0] == 0
    finally:
        study.close()


def test_courses_remain_isolated(tmp_path):
    from study import Study

    first = Study(tmp_path, "programming", "demo")
    second = Study(tmp_path, "programming", "other")
    try:
        _register(first)
        assert second.conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 0
    finally:
        first.close()
        second.close()
