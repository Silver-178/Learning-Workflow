"""P1.4 — memory templates must be shipped read-only; runtime memory must be local-only."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

TEMPLATE_NAMES = ("PROFILE.md", "ENVIRONMENT.json", "EXPERIENCE.md", "README.md")


def test_templates_ship_as_blank_read_only_templates():
    templates = ROOT / "memory" / "templates"
    for name in TEMPLATE_NAMES:
        assert (templates / name).is_file(), f"missing template {name}"
    assert "intentionally empty" in (templates / "PROFILE.md").read_text(encoding="utf-8")
    env = json.loads((templates / "ENVIRONMENT.json").read_text(encoding="utf-8"))
    assert env["initialized"] is False
    assert "No recipient-specific experience" in (templates / "EXPERIENCE.md").read_text(encoding="utf-8")


def test_legacy_tracked_memory_paths_are_gone():
    for name in TEMPLATE_NAMES:
        assert not (ROOT / "memory" / name).exists(), f"{name} must live under memory/templates/"


def test_ensure_local_copies_once_and_never_overwrites(tmp_path):
    from memory_store import TEMPLATE_NAMES, ensure_local

    templates = tmp_path / "memory" / "templates"
    templates.mkdir(parents=True)
    for name in TEMPLATE_NAMES:
        (templates / name).write_text(f"template {name}\n", encoding="utf-8")

    first = ensure_local(tmp_path)
    assert sorted(first["created"]) == sorted(TEMPLATE_NAMES)
    assert first["kept"] == []
    local = tmp_path / "memory" / "local" / "PROFILE.md"
    assert local.read_text(encoding="utf-8") == "template PROFILE.md\n"

    local.write_text("learner wrote this\n", encoding="utf-8")
    second = ensure_local(tmp_path)
    assert second["created"] == []
    assert sorted(second["kept"]) == sorted(TEMPLATE_NAMES)
    assert local.read_text(encoding="utf-8") == "learner wrote this\n"


def test_templates_are_not_mutated_by_initialisation(tmp_path):
    from memory_store import TEMPLATE_NAMES, ensure_local

    templates = tmp_path / "memory" / "templates"
    templates.mkdir(parents=True)
    for name in TEMPLATE_NAMES:
        (templates / name).write_text(f"template {name}\n", encoding="utf-8")
    before = {p.name: p.read_bytes() for p in templates.iterdir()}

    ensure_local(tmp_path)
    (tmp_path / "memory" / "local" / "PROFILE.md").write_text("mine\n", encoding="utf-8")
    ensure_local(tmp_path)

    after = {p.name: p.read_bytes() for p in templates.iterdir()}
    assert after == before


@pytest.mark.parametrize(
    "bad",
    ["../evil.md", "../../etc/passwd", "/etc/passwd", "C:" + "\\Windows\\win.ini", "unknown.md", "sub/PROFILE.md", ""],
)
def test_local_path_rejects_escapes_and_unknown_names(tmp_path, bad):
    from memory_store import local_path

    templates = tmp_path / "memory" / "templates"
    templates.mkdir(parents=True)
    (templates / "PROFILE.md").write_text("x", encoding="utf-8")

    with pytest.raises(ValueError):
        local_path(tmp_path, bad)


def test_local_path_returns_project_local_file(tmp_path):
    from memory_store import local_path

    templates = tmp_path / "memory" / "templates"
    templates.mkdir(parents=True)
    (templates / "PROFILE.md").write_text("x", encoding="utf-8")

    resolved = local_path(tmp_path, "PROFILE.md")
    assert resolved == (tmp_path / "memory" / "local" / "PROFILE.md").resolve()
    assert resolved.is_relative_to(tmp_path.resolve())


def test_runtime_memory_path_is_git_ignored(tmp_path):
    git = shutil.which("git")
    if not git:
        pytest.skip("git not available")
    # Verify the shipped ignore rules even in an extracted, Git-free release.
    # A synthetic repo avoids altering the installed copy or using global rules.
    fixture = tmp_path / "repo"
    fixture.mkdir()
    shutil.copyfile(ROOT / ".gitignore", fixture / ".gitignore")
    subprocess.run([git, "init", "-q"], cwd=fixture, check=True, capture_output=True)
    empty_excludes = tmp_path / "empty-excludes"
    empty_excludes.write_text("", encoding="utf-8")
    result = subprocess.run(
        [git, "-c", f"core.excludesFile={empty_excludes}", "check-ignore", "-v",
         "memory/local/PROFILE.md"],
        cwd=fixture, capture_output=True, text=True, encoding="utf-8",
    )
    assert result.returncode == 0, "shipped memory/local/ must be git-ignored"
    assert result.stdout.startswith(".gitignore:"), result.stdout
    if (ROOT / ".git").exists():
        result = subprocess.run(
            [git, "check-ignore", "-q", "memory/local/PROFILE.md"],
            cwd=ROOT, capture_output=True,
        )
        assert result.returncode == 0, "checkout memory/local/ must remain git-ignored"


def test_doctor_and_docs_point_at_templates():
    doctor = (ROOT / "scripts" / "doctor.py").read_text(encoding="utf-8")
    assert 'memory" / "templates"' in doctor or "memory/templates" in doctor
    for rel in ("SKILL.md", "README.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "memory/templates" in text or "memory\\templates" in text
