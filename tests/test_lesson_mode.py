import json
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from onboarding import save_schedule, schedule_status, status as onboarding_status
from study import Study
from course_plan import align as align_course


class Clock:
    def __init__(self):
        self.value = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.value

    def advance(self, days=1):
        from datetime import timedelta
        self.value += timedelta(days=days)


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "SKILL.md").write_text("name: learning-workflow\n", encoding="utf-8")
    shutil.copytree(ROOT / "scripts", root / "scripts")
    return root


def anchor(study, *, question="q1", concept="c1"):
    study.concept({"id": concept, "title": "Recall concept"})
    return study.freeze({
        "id": question,
        "concept": concept,
        "prompt": "What is the verified answer?",
        "source": {"kind": "user", "reference": "learner-provided"},
        "type": "fill",
        "role": "basic",
        "answers": ["correct"],
        "recall": True,
    })


def answer(study, attempt_id, question_id="q1", value="correct"):
    study.submit({
        "id": attempt_id,
        "question": question_id,
        "answer": value,
        "assistance": "solo",
        "confirmed": True,
    })
    return study.grade(attempt_id)


def test_new_course_defaults_to_lesson_and_prompts_for_choice(workspace):
    state = onboarding_status(workspace, "professional", "biology")
    assert state["schedule_mode"] == "lesson"
    assert state["schedule"]["source"] == "new_course_lesson_default"
    assert state["schedule"]["choice_required"] is True
    assert not (workspace / "data" / "professional" / "biology").exists()


def test_lesson_intervals_expand_and_failure_resets_to_next_lesson(workspace):
    clock = Clock()
    study = Study(workspace, "professional", "biology", clock)
    try:
        assert study.schedule_mode == "lesson"
        assert study.conn.execute("PRAGMA user_version").fetchone()[0] == 2
        study.start_lesson("lesson-1")
        anchor(study)
        first = study.report()["review_items"]["q1"]
        assert first["due_lesson"] == 2
        assert first["is_due"] is False
        answer(study, "attempt-1")
        study.complete_lesson("lesson-1")

        study.start_lesson("lesson-2")
        assert study.report()["due"] == ["q1"]
        answer(study, "attempt-2")
        study.complete_lesson("lesson-2")
        state = study.report()["review_items"]["q1"]
        assert state["interval"] == 2
        assert state["repetitions"] == 1
        assert state["due_lesson"] == 4
        assert state["is_due"] is False

        study.start_lesson("lesson-3")
        assert study.report()["due"] == []
        study.complete_lesson("lesson-3")

        study.start_lesson("lesson-4")
        assert study.report()["due"] == ["q1"]
        plan = study.plan({"minutes": 30})
        recall = next(task for task in plan["tasks"] if task["action"] == "recall")
        assert recall["due_lesson"] == 4
        answer(study, "attempt-3", value="wrong")
        study.complete_lesson("lesson-4")
        state = study.report()["review_items"]["q1"]
        assert state["interval"] == 1
        assert state["repetitions"] == 0
        assert state["due_lesson"] == 5
        assert state["is_due"] is True

        study.start_lesson("lesson-5")
        answer(study, "attempt-4")
        study.complete_lesson("lesson-5")
        state = study.report()["review_items"]["q1"]
        assert state["interval"] == 2
        assert state["due_lesson"] == 7
    finally:
        study.close()


def test_active_lesson_resumes_and_completion_is_idempotent(workspace):
    study = Study(workspace, "professional", "biology", Clock())
    try:
        first = study.start_lesson("stable-session")
        resumed = study.start_lesson("stable-session")
        assert first["id"] == resumed["id"]
        assert first["lesson_number"] == resumed["lesson_number"] == 1
        assert resumed["resumed"] is True
        with pytest.raises(ValueError, match="another lesson"):
            study.start_lesson("different-session")
        completed = study.complete_lesson("stable-session")
        repeated = study.complete_lesson("stable-session")
        assert completed["already_completed"] is False
        assert repeated["already_completed"] is True
        assert study.lesson_status()["completed_lessons"] == 1
        assert study.lesson_status()["active_session"] is None
    finally:
        study.close()


def test_schedule_cannot_change_while_a_lesson_is_active(workspace):
    study = Study(workspace, "professional", "biology", Clock())
    try:
        study.start_lesson("active")
        with pytest.raises(ValueError, match="active lesson"):
            save_schedule(workspace, "professional", "biology", "day", confirmed=True)
        study.complete_lesson("active")
        saved = save_schedule(workspace, "professional", "biology", "day", confirmed=True)
        assert saved["mode"] == "day"
    finally:
        study.close()
    day_study = Study(workspace, "professional", "biology", Clock())
    try:
        assert day_study.schedule_mode == "day"
        with pytest.raises(ValueError, match="only in Lesson"):
            day_study.start_lesson()
    finally:
        day_study.close()


def test_existing_v1_database_defaults_to_day_and_migrates_without_losing_rows(workspace):
    folder = workspace / "data" / "professional" / "legacy"
    folder.mkdir(parents=True)
    db = folder / "study.sqlite3"
    connection = sqlite3.connect(db)
    connection.executescript("""
        CREATE TABLE concepts(id TEXT PRIMARY KEY, body TEXT NOT NULL);
        CREATE TABLE questions(id TEXT PRIMARY KEY, concept TEXT NOT NULL REFERENCES concepts(id),
            body TEXT NOT NULL, created TEXT NOT NULL, invalid_reason TEXT);
        CREATE TABLE attempts(id TEXT PRIMARY KEY, question TEXT NOT NULL REFERENCES questions(id),
            body TEXT NOT NULL, submitted TEXT NOT NULL, grade TEXT, graded TEXT, remedy TEXT);
        CREATE INDEX attempt_question ON attempts(question, graded);
        INSERT INTO concepts VALUES('legacy', '{"id":"legacy","title":"Preserved","prerequisites":[]}');
        INSERT INTO questions VALUES('legacy-q','legacy',
            '{"id":"legacy-q","concept":"legacy","type":"fill","recall":true,"review_item":"legacy-q"}',
            '2026-12-01T00:00:00+00:00',NULL);
        INSERT INTO attempts VALUES('legacy-attempt','legacy-q',
            '{"id":"legacy-attempt","question":"legacy-q","answer":"correct","assistance":"solo","confirmed":true}',
            '2026-12-01T00:00:00+00:00','{"valid":true,"passed":true}',
            '2026-12-01T00:01:00+00:00',NULL);
        PRAGMA user_version=1;
    """)
    connection.commit()
    connection.close()

    study = Study(workspace, "professional", "legacy", Clock())
    try:
        assert study.schedule_mode == "day"
        assert study.conn.execute("PRAGMA user_version").fetchone()[0] == 2
        assert study.conn.execute("SELECT body FROM concepts WHERE id='legacy'").fetchone()[0].find("Preserved") >= 0
        tables = {row[0] for row in study.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"study_sessions", "lesson_review_state", "lesson_review_attempts",
                "review_schedule_events"} <= tables
        legacy_event = study.conn.execute(
            "SELECT mode FROM review_schedule_events WHERE attempt_id='legacy-attempt'"
        ).fetchone()
        assert legacy_event["mode"] == "day"
        assert schedule_status(workspace, "professional", "legacy")["source"] == "saved"
    finally:
        study.close()


def test_day_mode_keeps_fsrs_calendar_due_dates(workspace):
    folder = workspace / "data" / "professional" / "legacy"
    folder.mkdir(parents=True)
    db = folder / "study.sqlite3"
    connection = sqlite3.connect(db)
    connection.executescript("""
        CREATE TABLE concepts(id TEXT PRIMARY KEY, body TEXT NOT NULL);
        CREATE TABLE questions(id TEXT PRIMARY KEY, concept TEXT NOT NULL REFERENCES concepts(id),
            body TEXT NOT NULL, created TEXT NOT NULL, invalid_reason TEXT);
        CREATE TABLE attempts(id TEXT PRIMARY KEY, question TEXT NOT NULL REFERENCES questions(id),
            body TEXT NOT NULL, submitted TEXT NOT NULL, grade TEXT, graded TEXT, remedy TEXT);
        CREATE INDEX attempt_question ON attempts(question, graded);
        PRAGMA user_version=1;
    """)
    connection.commit()
    connection.close()
    clock = Clock()
    study = Study(workspace, "professional", "legacy", clock)
    try:
        anchor(study)
        answer(study, "day-attempt")
        event = study.conn.execute(
            "SELECT mode FROM review_schedule_events WHERE attempt_id='day-attempt'"
        ).fetchone()
        assert event["mode"] == "day"
        report = study.report()
        assert len(report["review_items"]["q1"]["reviews"]) == 1
        assert "due" in report["review_items"]["q1"]
        assert "due_lesson" not in report["review_items"]["q1"]
        assert report["schedule"]["mode"] == "day"
    finally:
        study.close()


def test_corrupt_schedule_file_fails_closed(workspace):
    target = workspace / "data" / "professional" / "biology" / "schedule.json"
    target.parent.mkdir(parents=True)
    target.write_text('{"schema_version":999,"mode":"lesson"}', encoding="utf-8")
    before = target.read_bytes()
    with pytest.raises(ValueError, match="unsupported"):
        schedule_status(workspace, "professional", "biology")
    assert target.read_bytes() == before


def test_schedule_mode_requires_explicit_confirmation(workspace):
    with pytest.raises(ValueError, match="confirmation"):
        save_schedule(workspace, "professional", "biology", "day")
    assert not (workspace / "data").exists()


def test_day_and_lesson_review_histories_remain_independent(workspace):
    study = Study(workspace, "professional", "biology", Clock())
    try:
        study.start_lesson("lesson-one")
        anchor(study)
        answer(study, "lesson-attempt-one")
        study.complete_lesson("lesson-one")
        study.start_lesson("lesson-two")
        answer(study, "lesson-attempt-two")
        study.complete_lesson("lesson-two")
        lesson_state = study.report()["review_items"]["q1"]
        assert lesson_state["interval"] == 2
        assert len(lesson_state["reviews"]) == 2
        assert lesson_state["reviews"][-1]["applied"] is True
    finally:
        study.close()

    save_schedule(workspace, "professional", "biology", "day", confirmed=True)
    day = Study(workspace, "professional", "biology", Clock())
    try:
        day_state = day.report()["review_items"]["q1"]
        assert day_state["reviews"] == []
    finally:
        day.close()

    save_schedule(workspace, "professional", "biology", "lesson", confirmed=True)
    lesson = Study(workspace, "professional", "biology", Clock())
    try:
        restored = lesson.report()["review_items"]["q1"]
        assert restored["interval"] == 2
        assert restored["due_lesson"] == 4
        assert len(restored["reviews"]) == 2
    finally:
        lesson.close()


def test_alignment_does_not_persist_an_unselected_schedule_default(workspace):
    folder = workspace / "data" / "professional" / "legacy"
    folder.mkdir(parents=True)
    db = folder / "study.sqlite3"
    connection = sqlite3.connect(db)
    connection.executescript("""
        CREATE TABLE concepts(id TEXT PRIMARY KEY, body TEXT NOT NULL);
        CREATE TABLE questions(id TEXT PRIMARY KEY, concept TEXT NOT NULL REFERENCES concepts(id),
            body TEXT NOT NULL, created TEXT NOT NULL, invalid_reason TEXT);
        CREATE TABLE attempts(id TEXT PRIMARY KEY, question TEXT NOT NULL REFERENCES questions(id),
            body TEXT NOT NULL, submitted TEXT NOT NULL, grade TEXT, graded TEXT, remedy TEXT);
        CREATE INDEX attempt_question ON attempts(question, graded);
        PRAGMA user_version=1;
    """)
    connection.commit()
    connection.close()
    result = align_course(workspace, "professional", "legacy")
    assert result["effective"]["schedule_mode"] == "day"
    assert not (folder / "schedule.json").exists()



def test_missing_schedule_file_recovers_existing_lesson_session(workspace):
    study = Study(workspace, "professional", "biology", Clock())
    active = study.start_lesson("recover-me")
    study.close()

    schedule_file = workspace / "data" / "professional" / "biology" / "schedule.json"
    schedule_file.unlink()
    inferred = schedule_status(workspace, "professional", "biology")
    assert inferred["mode"] == "lesson"
    assert inferred["source"] == "existing_lesson_history_default"

    recovered = Study(workspace, "professional", "biology", Clock())
    try:
        state = recovered.lesson_status()
        assert state["active_session"]["id"] == active["id"]
        resumed = recovered.start_lesson()
        assert resumed["resumed"] is True
        recovered.complete_lesson(active["id"])
    finally:
        recovered.close()
