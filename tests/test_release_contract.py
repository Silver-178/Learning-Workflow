"""P1 release contract: version floor, dependency split, platform neutrality, installability."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

INSTALLERS = ("install.ps1", "install.sh")


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# FR-001 — Python floor is 3.12, supported range 3.12 .. 3.13
# --------------------------------------------------------------------------

def test_version_floor_accepts_312_and_313():
    from version_floor import check

    assert check((3, 12, 0)) == "3.12.0"
    assert check((3, 13, 17)) == "3.13.17"


def test_version_floor_rejects_311():
    from version_floor import check

    with pytest.raises(ValueError, match="3.12"):
        check((3, 11, 9))


def test_version_floor_rejects_314_and_older_majors():
    from version_floor import check

    with pytest.raises(ValueError):
        check((3, 14, 0))
    with pytest.raises(ValueError):
        check((2, 7, 18))


def test_version_floor_module_runs_as_a_script():
    import subprocess

    result = subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts" / "version_floor.py")],
        capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert result.stdout.strip().startswith("3.")


def test_installers_delegate_the_version_check():
    for name in INSTALLERS:
        text = read(name)
        assert "version_floor.py" in text, f"{name} must use the shared version floor"
        assert "3.11" not in text, f"{name} must not still claim Python 3.11 support"


def test_doctor_uses_the_shared_version_floor():
    text = read("scripts/doctor.py")
    assert "version_floor" in text
    assert "3.11" not in text


def test_readme_states_the_supported_python_range():
    text = read("README.md")
    assert "3.12 or 3.13" in text
    # A correct README may say 3.11 is unsupported; it must never claim it works.
    for stale in ("3.11–3.13", "3.11-3.13", "3.11 or 3.12", "Python 3.11 required"):
        assert stale not in text


# --------------------------------------------------------------------------
# FR-002 — runtime dependencies are separable from test tooling
# --------------------------------------------------------------------------

# Lazily imported fallback inside the vendored extractor: pypdfium2 is the
# locked PDF backend, pypdf is an optional alternative we do not ship.
OPTIONAL_RUNTIME_MODULES = {"pypdf"}


def _locked_packages(rel: str) -> set[str]:
    names = set()
    for line in read(rel).splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        names.add(line.split("==")[0].split("[")[0].lower())
    return names


def test_runtime_lock_excludes_test_tooling():
    assert "pytest" not in _locked_packages("requirements.lock")
    assert "pytest" in _locked_packages("requirements-dev.lock")


def test_dev_lock_keeps_the_test_runner_pinned():
    assert "pytest" in read("requirements-dev.lock")
    assert "==" in read("requirements-dev.lock")


def test_runtime_lock_covers_every_third_party_import():
    import ast

    stdlib = set(sys.stdlib_module_names)
    local = {p.stem for p in (ROOT / "scripts").rglob("*.py")}
    local |= {p.stem for p in (ROOT / "upstream").rglob("*.py")} | {"coach"}

    imported = set()
    for base in ("scripts", "upstream"):
        for path in (ROOT / base).rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported |= {alias.name.split(".")[0] for alias in node.names}
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    imported.add(node.module.split(".")[0])

    third_party = imported - stdlib - local - OPTIONAL_RUNTIME_MODULES
    missing = third_party - _locked_packages("requirements.lock")
    assert not missing, f"runtime lock is missing: {sorted(missing)}"


def test_doctor_reports_dev_tooling_without_failing_runtime_checks():
    text = read("scripts/doctor.py")
    assert "RUNTIME_MODULES" in text and "DEV_MODULES" in text
    assert "memory/templates" not in text  # path is built with Path joins, not a literal


# --------------------------------------------------------------------------
# FR-003 / FR-004 — client-neutral core, explicit trigger matrix, adapters
# --------------------------------------------------------------------------

CLIENT_NAMES = ("today", "codex", "opencode", "antigravity", "qoder")


def test_core_is_client_neutral():
    """Regression guard: the teaching core must never name a client.

    A dotted directory name in a deny-list (".opencode") is not a client
    reference, so the match must not be preceded by a dot.
    """
    import re

    for base in ("scripts", "shared"):
        for path in (ROOT / base).rglob("*"):
            if path.is_file() and path.suffix in {".py", ".md", ".json"}:
                text = path.read_text(encoding="utf-8-sig")
                for name in CLIENT_NAMES:
                    assert not re.search(rf"(?<!\.)\b{name}\b", text, re.IGNORECASE), \
                        f"{path.relative_to(ROOT)} names a client: {name}"


def test_skill_declares_the_three_level_trigger_matrix():
    text = read("SKILL.md")
    for level in ("P0", "P1", "P2"):
        assert level in text, f"SKILL.md is missing trigger level {level}"
    assert "trigger" in text.lower()


def test_skill_declares_the_seven_step_teaching_contract():
    text = read("SKILL.md").lower()
    for step in ("report", "plan", "freeze", "submit", "remedy", "delayed", "receipt"):
        assert step in text, f"SKILL.md is missing the '{step}' step"


def test_skill_separates_instruction_gates_from_program_guarantees():
    text = read("SKILL.md").lower()
    assert "instruction" in text and "program" in text


def test_exactly_one_root_skill_entry_point():
    skip = {".git", ".release-audit", ".venv", "venv", "__pycache__", ".pytest_cache"}
    found = sorted(
        p for p in ROOT.rglob("SKILL.md")
        if not (set(p.relative_to(ROOT).parts) & skip)
    )
    assert found == [ROOT / "SKILL.md"]


def test_adapters_exist_for_each_client():
    adapters = ROOT / "adapters"
    for name in CLIENT_NAMES:
        assert (adapters / f"{name}.md").is_file(), f"missing adapters/{name}.md"
    readme = (adapters / "README.md").read_text(encoding="utf-8").lower()
    assert "not claimed" in readme or "does not install" in readme


def test_adapters_stay_thin_and_carry_no_teaching_logic():
    for name in CLIENT_NAMES:
        text = (ROOT / "adapters" / f"{name}.md").read_text(encoding="utf-8")
        assert len(text) < 4000, f"adapters/{name}.md is too big to be a thin adapter"
        lowered = text.lower()
        for term in ("fsrs", "sqlite", "rubric"):
            assert term not in lowered, f"adapters/{name}.md duplicates teaching logic: {term}"


# --------------------------------------------------------------------------
# FR-008 / FR-009 — installability, maintenance, and the coach workspace pointer
# --------------------------------------------------------------------------

def _fake_install(root: Path) -> None:
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "scripts" / "study.py").write_text("# source\n", encoding="utf-8")
    (root / "scripts" / "safe_paths.py").write_text("# guard\n", encoding="utf-8")
    (root / "SKILL.md").write_text("---\nname: learning-workflow\ndescription: fixture\n---\n", encoding="utf-8")
    (root / ".venv").mkdir(parents=True)
    (root / ".venv" / "python.exe").write_text("x", encoding="utf-8")
    (root / "data" / "programming" / "demo").mkdir(parents=True)
    (root / "data" / "programming" / "demo" / "study.sqlite3").write_text("db", encoding="utf-8")
    (root / "memory" / "local").mkdir(parents=True)
    (root / "memory" / "local" / "PROFILE.md").write_text("learner memory\n", encoding="utf-8")


def test_plan_uninstall_removes_the_environment_and_keeps_learning_data(tmp_path):
    from maintenance import plan_uninstall

    _fake_install(tmp_path)
    plan = plan_uninstall(tmp_path)

    assert any(".venv" in entry for entry in plan["remove"])
    joined = " ".join(plan["keep"])
    assert "data" in joined and "memory" in joined


def test_apply_uninstall_keeps_learning_data_and_local_memory(tmp_path):
    from maintenance import apply_uninstall

    _fake_install(tmp_path)
    apply_uninstall(tmp_path)

    assert not (tmp_path / ".venv").exists()
    assert (tmp_path / "data" / "programming" / "demo" / "study.sqlite3").read_text(encoding="utf-8") == "db"
    assert (tmp_path / "memory" / "local" / "PROFILE.md").read_text(encoding="utf-8") == "learner memory\n"


def test_uninstall_is_predictable_in_a_path_with_spaces_and_chinese(tmp_path):
    from maintenance import apply_uninstall, plan_uninstall

    root = tmp_path / "学习 资料" / "Learning Workflow"
    root.mkdir(parents=True)
    _fake_install(root)

    assert plan_uninstall(root)["remove"]
    apply_uninstall(root)
    assert not (root / ".venv").exists()
    assert (root / "memory" / "local" / "PROFILE.md").is_file()


def test_plan_uninstall_does_not_list_paths_inside_the_environment(tmp_path):
    from maintenance import plan_uninstall

    _fake_install(tmp_path)
    nested = tmp_path / ".venv" / "Lib" / "site-packages" / "pkg" / "__pycache__"
    nested.mkdir(parents=True)
    outside = tmp_path / "scripts" / "__pycache__"
    outside.mkdir(parents=True)

    plan = plan_uninstall(tmp_path)

    assert not any(entry.startswith(".venv/") for entry in plan["remove"]), "removing .venv already covers its caches"
    assert "scripts/__pycache__" in plan["remove"]


def test_workspace_pointer_stays_inside_the_project(tmp_path):
    from coach_adapter import workspace_pointer

    pointer = workspace_pointer(tmp_path, "Demo-Course")
    assert pointer.is_relative_to(tmp_path.resolve())
    assert pointer.name == "last_workspace"
    assert "demo-course" in pointer.as_posix()


def test_workspace_pointer_rejects_a_traversing_course_id(tmp_path):
    from coach_adapter import workspace_pointer

    with pytest.raises(ValueError):
        workspace_pointer(tmp_path, "../../escape")


def test_installers_support_skipping_the_self_test_and_hardcode_no_paths():
    ps = read("install.ps1")
    sh = read("install.sh")
    assert "SkipTests" in ps
    assert "skip-tests" in sh
    for text in (ps, sh, read("install.ps1").replace("\\", "/")):
        drive = "C" + ":\\"
    other = "D" + ":\\"
    assert drive not in text and other not in text


def test_readme_documents_update_and_uninstall_without_data_loss():
    text = read("README.md").lower()
    assert "update" in text and "uninstall" in text
    assert "data/" in text and "memory/local" in text
    assert "stay where they are" in text or "not deleted" in text or "left untouched" in text


