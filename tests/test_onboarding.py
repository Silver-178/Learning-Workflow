import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from memory_store import TEMPLATE_NAMES, ensure_local
from onboarding import FIELDS, NAME, defer, save, status
from build_release import collect


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "workspace"
    (root / "scripts").mkdir(parents=True)
    (root / "SKILL.md").write_text("name: learning-workflow\n", encoding="utf-8")
    for name in ("onboarding.py", "memory_store.py", "safe_paths.py", "coach_adapter.py"):
        shutil.copyfile(ROOT / "scripts" / name, root / "scripts" / name)
    shutil.copytree(ROOT / "memory" / "templates", root / "memory" / "templates")
    return root


def cli(root, *args, data=None):
    return subprocess.run(
        [sys.executable, "-B", str(root / "scripts" / "onboarding.py"), *args],
        input=None if data is None else json.dumps(data, ensure_ascii=False).encode("utf-8"),
        capture_output=True,
        cwd=root,
        timeout=20,
    )


def test_fresh_status_is_read_only(workspace):
    result = status(workspace)
    assert result["status"] == "new"
    assert set(result["missing"]) == set(FIELDS)
    assert not (workspace / "memory" / "local").exists()


def test_partial_save_requires_confirmation_and_persists_across_processes(workspace):
    rejected = cli(workspace, "save", data={"practice": "regular"})
    assert rejected.returncode == 2
    assert not (workspace / "memory" / "local").exists()
    first = cli(workspace, "save", "--confirm", data={"practice": "regular", "materials": "PDF和PPT，课件优先"})
    assert first.returncode == 0, first.stderr
    assert json.loads(first.stdout)["status"] == "incomplete"
    second = cli(workspace, "status")
    assert second.returncode == 0
    assert json.loads(second.stdout)["preferences"]["materials"] == "PDF和PPT，课件优先"
    assert set(json.loads(second.stdout)["missing"]) == {"question_style", "lecture_output", "assessment_output"}
    third = cli(workspace, "save", "--confirm", data={
        "question_style": "五道简答题，答案后置",
        "lecture_output": "Markdown，中文",
        "assessment_output": "PDF，答案单独放置",
    })
    assert third.returncode == 0, third.stderr
    assert json.loads(third.stdout)["status"] == "configured"
    assert json.loads(cli(workspace, "status").stdout)["missing"] == []


def test_no_questions_is_valid_complete_configuration(workspace):
    result = save(workspace, {"practice": "none", "materials": "none", "lecture_output": "chat"}, confirmed=True)
    assert result["status"] == "configured"
    assert result["missing"] == []
    assert result["preferences"]["question_style"] is None
    changed = save(workspace, {"practice": "on_request"}, confirmed=True)
    assert changed["status"] == "incomplete"
    assert set(changed["missing"]) == {"question_style", "assessment_output"}


def test_defer_preserves_answers_and_explicit_save_resumes(workspace):
    save(workspace, {"practice": "regular"}, confirmed=True)
    with pytest.raises(ValueError, match="confirmation"):
        defer(workspace)
    assert defer(workspace, confirmed=True)["status"] == "deferred"
    assert status(workspace)["preferences"]["practice"] == "regular"
    assert json.loads(cli(workspace, "status").stdout)["status"] == "deferred"
    assert save(workspace, {"materials": "none"}, confirmed=True)["status"] == "incomplete"
    assert status(workspace)["preferences"]["practice"] == "regular"


def test_existing_profile_and_templates_are_not_overwritten(workspace):
    ensure_local(workspace)
    local = workspace / "memory" / "local"
    (local / "PROFILE.md").write_text("Existing learner preference", encoding="utf-8")
    before = {n: (local / n).read_bytes() for n in TEMPLATE_NAMES}
    templates = {p.name: p.read_bytes() for p in (workspace / "memory" / "templates").iterdir()}
    save(workspace, {"lecture_output": "Markdown"}, confirmed=True)
    save(workspace, {"materials": "PDF"}, confirmed=True)
    assert save(workspace, {"materials": None}, confirmed=True)["preferences"]["materials"] is None
    ensure_local(workspace)
    assert {n: (local / n).read_bytes() for n in TEMPLATE_NAMES} == before
    assert {p.name: p.read_bytes() for p in (workspace / "memory" / "templates").iterdir()} == templates
    assert status(workspace)["preferences"]["lecture_output"] == "Markdown"


@pytest.mark.parametrize("patch", [{}, {"unknown": "x"}, {"practice": "sometimes"},
                                 {"materials": []}, {"lecture_output": " "},
                                 {"question_style": "x" * 2001}])
def test_invalid_input_does_not_write(workspace, patch):
    with pytest.raises(ValueError):
        save(workspace, patch, confirmed=True)
    assert not (workspace / "memory" / "local").exists()


def test_invalid_existing_state_is_not_replaced(workspace):
    ensure_local(workspace)
    p = workspace / "memory" / "local" / NAME
    p.write_bytes(b'{"schema_version":999}')
    with pytest.raises(ValueError):
        save(workspace, {"practice": "none"}, confirmed=True)
    assert p.read_bytes() == b'{"schema_version":999}'


def test_profile_is_excluded_from_release_and_separate_workspaces(workspace, tmp_path):
    save(workspace, {"materials": "private course preferences"}, confirmed=True)
    assert "memory/local/" + NAME not in collect(workspace)
    other = tmp_path / "second"
    shutil.copytree(workspace / "memory" / "templates", other / "memory" / "templates")
    assert status(other)["status"] == "new"


def test_link_is_refused(workspace, tmp_path):
    ensure_local(workspace)
    external = tmp_path / "external.json"
    external.write_text("untouched", encoding="utf-8")
    target = workspace / "memory" / "local" / NAME
    try:
        target.symlink_to(external)
    except (OSError, NotImplementedError):
        pytest.skip("symlink privileges not available")
    with pytest.raises(ValueError):
        save(workspace, {"practice": "none"}, confirmed=True)
    assert external.read_text(encoding="utf-8") == "untouched"


def test_integration_has_one_entry_and_explicit_confirmation():
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    guide = (ROOT / "docs" / "onboarding.md").read_text(encoding="utf-8")
    assert "onboarding.py status" in skill
    assert "docs/onboarding.md" in skill
    assert "save --confirm" in guide
    assert "defer --confirm" in guide
    assert "current explicit request overrides" in guide
    assert "memory/local/LEARNING_PREFERENCES.json" in guide

def course_cli(root, course, command="status", *, kind="professional", data=None, confirm=False):
    args = [command, "--kind", kind, "--course", course]
    if confirm:
        args += ["--confirm"]
    result = cli(root, *args, data=data)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_three_courses_join_independently_and_restore(workspace):
    # Existing global setup is complete, but does not complete any course.
    global_defaults = {"practice": "regular", "question_style": "choice",
                       "materials": "global policy, not a course file list",
                       "lecture_output": "Markdown", "assessment_output": "PDF"}
    assert json.loads(cli(workspace, "save", "--confirm", data=global_defaults).stdout)["status"] == "configured"
    a = course_cli(workspace, "cell-biology")
    assert a["status"] == "new" and set(a["missing"]) == set(FIELDS)
    assert a["suggested_defaults"]["lecture_output"] == "Markdown"
    assert a["effective_preferences"]["materials"] is None
    assert "materials" not in a["suggested_defaults"]
    a = course_cli(workspace, "cell-biology", "save", confirm=True, data={
        "practice": "regular", "question_style": "short answer", "materials": "cell biology PPT",
        "lecture_output": "Markdown", "assessment_output": "PDF"})
    assert a["status"] == "configured"
    course_cli(workspace, "cell-biology", "remember", confirm=True, data="Confirmed emphasis: membrane transport; verified weak point: diffusion.")
    # Simulate later joining new courses in separate processes; no time-based trigger.
    b = course_cli(workspace, "biochemistry")
    assert b["status"] == "new" and b["memory"] == ""
    assert b["preferences"]["materials"] is None
    assert b["suggested_defaults"]["question_style"] == "choice"
    b = course_cli(workspace, "biochemistry", "save", confirm=True, data={
        "practice": "none", "materials": "enzyme textbook", "lecture_output": "DOCX"})
    assert b["status"] == "configured"
    c = course_cli(workspace, "genetics")
    assert c["status"] == "new"
    assert c["memory"] == ""
    c = course_cli(workspace, "genetics", "save", confirm=True, data={"practice": "on_request"})
    assert c["status"] == "incomplete"
    assert course_cli(workspace, "GENETICS", "defer", confirm=True)["status"] == "deferred"
    restored = course_cli(workspace, "CELL-BIOLOGY")
    assert restored["status"] == "configured"
    assert restored["preferences"]["materials"] == "cell biology PPT"
    assert "diffusion" in restored["memory"]
    assert course_cli(workspace, "biochemistry")["preferences"]["lecture_output"] == "DOCX"
    assert json.loads(cli(workspace, "status").stdout)["preferences"] == global_defaults
    # Same slug in different workflows is independent.
    assert course_cli(workspace, "cell-biology", kind="programming")["status"] == "new"


def test_global_deferral_and_course_deferral_independent(workspace):
    assert json.loads(cli(workspace, "defer", "--confirm").stdout)["status"] == "deferred"
    assert course_cli(workspace, "a")["status"] == "new"
    assert course_cli(workspace, "a", "defer", confirm=True)["status"] == "deferred"
    assert course_cli(workspace, "b")["status"] == "new"
    assert course_cli(workspace, "a", "save", confirm=True, data={"practice": "none"})["status"] == "incomplete"
    assert json.loads(cli(workspace, "status").stdout)["status"] == "deferred"


def test_course_updates_and_memory_do_not_touch_other_scopes(workspace):
    course_cli(workspace, "a", "save", confirm=True, data={"practice": "regular", "materials": "a PDF"})
    course_cli(workspace, "b", "save", confirm=True, data={"materials": "b PPT"})
    p = workspace / "memory" / "local" / "courses" / "professional"
    before_b = (p / "b.json").read_bytes()
    before_a = (p / "a.json").read_bytes()
    assert cli(workspace, "remember", "--kind", "professional", "--course", "a", data="no permission").returncode == 2
    assert (p / "a.json").read_bytes() == before_a
    course_cli(workspace, "a", "remember", confirm=True, data="confirmed course note")
    assert course_cli(workspace, "a")["preferences"]["materials"] == "a PDF"
    assert (p / "b.json").read_bytes() == before_b
    course_cli(workspace, "a", "save", confirm=True, data={"materials": None})
    assert course_cli(workspace, "a")["memory"] == "confirmed course note"
    course_cli(workspace, "a", "remember", confirm=True, data="")
    assert course_cli(workspace, "a")["memory"] == ""
    assert (p / "b.json").read_bytes() == before_b
    assert not (workspace / "memory" / "local" / NAME).exists()
    assert not any(x.startswith("memory/local/") for x in collect(workspace))


@pytest.mark.parametrize("course", ["../x", "a/b", "a\\b", "CON", "NUL", "", "x" * 65])
def test_invalid_course_scope_refused_without_writes(workspace, course):
    result = cli(workspace, "save", "--kind", "professional", "--course", course, "--confirm", data={"practice": "none"})
    assert result.returncode == 2
    assert not (workspace / "memory" / "local").exists()


def test_partial_scope_or_unscoped_remember_refused(workspace):
    assert cli(workspace, "status", "--kind", "professional").returncode == 2
    assert cli(workspace, "status", "--course", "a").returncode == 2
    assert cli(workspace, "remember", "--confirm", data="no course").returncode == 2
    assert not (workspace / "memory" / "local").exists()


def test_course_corruption_does_not_affect_other_course(workspace):
    course_cli(workspace, "a", "save", confirm=True, data={"practice": "none"})
    p = workspace / "memory" / "local" / "courses" / "professional" / "a.json"
    p.write_text('{"schema_version":999}', encoding="utf-8")
    assert cli(workspace, "save", "--kind", "professional", "--course", "a", "--confirm", data={"practice": "regular"}).returncode == 2
    assert p.read_text(encoding="utf-8") == '{"schema_version":999}'
    assert course_cli(workspace, "b")["status"] == "new"


def test_course_memory_does_not_create_study_state_or_finish_interview(workspace):
    course_cli(workspace, "a", "remember", confirm=True, data="course note")
    assert course_cli(workspace, "a")["status"] == "new"
    assert not (workspace / "data").exists()
    assert cli(workspace, "remember", "--kind", "professional", "--course", "a", "--confirm", data="x" * 12001).returncode == 2
    assert course_cli(workspace, "a")["memory"] == "course note"


def test_course_confirmed_defaults_survive_global_changes(workspace):
    assert cli(workspace, "save", "--confirm", data={"lecture_output": "PDF"}).returncode == 0
    course_cli(workspace, "a", "save", confirm=True, data={"lecture_output": "PDF"})
    assert cli(workspace, "save", "--confirm", data={"lecture_output": "DOCX"}).returncode == 0
    assert course_cli(workspace, "a")["effective_preferences"]["lecture_output"] == "PDF"
    assert course_cli(workspace, "b")["effective_preferences"]["lecture_output"] == "DOCX"


def test_course_link_refused(workspace, tmp_path):
    ensure_local(workspace)
    outside = tmp_path / "outside"
    outside.mkdir()
    courses = workspace / "memory" / "local" / "courses"
    try:
        courses.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink privileges not available")
    result = cli(workspace, "save", "--kind", "professional", "--course", "a", "--confirm", data={"practice": "none"})
    assert result.returncode == 2
    assert list(outside.iterdir()) == []
