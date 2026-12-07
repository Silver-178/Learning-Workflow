"""P2.1 — memory writes and uninstall must be confined, validated first, and report failures."""
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

TEMPLATES = ("PROFILE.md", "ENVIRONMENT.json", "EXPERIENCE.md", "README.md")


def _make_junction(target: Path, link: Path) -> bool:
    if os.name != "nt":
        return False
    result = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True, text=True,
    )
    return result.returncode == 0 and link.exists()


def _make_link(target: Path, link: Path) -> bool:
    try:
        os.symlink(target, link, target_is_directory=target.is_dir())
        return True
    except (OSError, NotImplementedError):
        return False


def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    (root / "memory" / "templates").mkdir(parents=True)
    for name in TEMPLATES:
        (root / "memory" / "templates" / name).write_text(f"template {name}\n", encoding="utf-8")
    (root / "scripts").mkdir()
    (root / "scripts" / "safe_paths.py").write_text("# guard\n", encoding="utf-8")
    (root / "SKILL.md").write_text("---\nname: learning-workflow\ndescription: fixture\n---\n", encoding="utf-8")
    return root


# --------------------------------------------------------------------------
# memory_store — the write target must be memory/local/, not "anywhere in root"
# --------------------------------------------------------------------------

def test_local_path_is_confined_to_memory_local(tmp_path):
    from memory_store import local_path

    root = project(tmp_path)
    resolved = local_path(root, "PROFILE.md")
    assert resolved.parent == (root / "memory" / "local").resolve()
    assert resolved.is_relative_to((root / "memory" / "local").resolve())


def test_local_path_refuses_when_memory_local_is_a_junction(tmp_path):
    from memory_store import ensure_local, local_path

    root = project(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "memory" / "local").parent.mkdir(parents=True, exist_ok=True)
    if not _make_junction(outside, root / "memory" / "local"):
        pytest.skip("junction creation is not permitted on this host")

    with pytest.raises(ValueError):
        local_path(root, "PROFILE.md")
    with pytest.raises(ValueError):
        ensure_local(root)
    assert list(outside.iterdir()) == [], "nothing may be written through the junction"


def test_ensure_local_refuses_when_memory_is_a_link(tmp_path):
    from memory_store import ensure_local

    root = tmp_path / "project"
    (root / "scripts").mkdir(parents=True)
    outside = tmp_path / "outside"
    (outside / "templates").mkdir(parents=True)
    for name in TEMPLATES:
        (outside / "templates" / name).write_text("x", encoding="utf-8")

    linked = root / "memory"
    if not (_make_junction(outside, linked) or _make_link(outside, linked)):
        pytest.skip("link creation is not permitted on this host")

    with pytest.raises(ValueError):
        ensure_local(root)


def test_ensure_local_uses_a_fixed_whitelist(tmp_path):
    from memory_store import ensure_local

    root = project(tmp_path)
    (root / "memory" / "templates" / "unexpected.txt").write_text("x", encoding="utf-8")

    result = ensure_local(root)
    assert "unexpected.txt" not in result["created"]
    assert not (root / "memory" / "local" / "unexpected.txt").exists()
    assert sorted(result["created"]) == sorted(TEMPLATES)


def test_ensure_local_is_safe_under_concurrent_initialisation(tmp_path):
    from memory_store import ensure_local

    root = project(tmp_path)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: ensure_local(root), range(8)))

    local = root / "memory" / "local"
    assert sorted(p.name for p in local.iterdir()) == sorted(TEMPLATES)
    created_total = sum(len(r["created"]) for r in results)
    assert created_total == len(TEMPLATES), "each file must be created exactly once"
    assert (local / "PROFILE.md").read_text(encoding="utf-8") == "template PROFILE.md\n"


def test_ensure_local_never_overwrites_learner_content(tmp_path):
    from memory_store import ensure_local

    root = project(tmp_path)
    ensure_local(root)
    (root / "memory" / "local" / "PROFILE.md").write_text("mine\n", encoding="utf-8")

    ensure_local(root)
    assert (root / "memory" / "local" / "PROFILE.md").read_text(encoding="utf-8") == "mine\n"


# --------------------------------------------------------------------------
# maintenance — validate the whole plan before deleting anything
# --------------------------------------------------------------------------

def fake_install(root: Path) -> None:
    (root / ".venv" / "Lib").mkdir(parents=True)
    (root / ".venv" / "Lib" / "x.py").write_text("x", encoding="utf-8")
    (root / "data" / "programming" / "demo").mkdir(parents=True)
    (root / "data" / "programming" / "demo" / "study.sqlite3").write_text("db", encoding="utf-8")
    (root / "memory" / "local").mkdir(parents=True)
    (root / "memory" / "local" / "PROFILE.md").write_text("mine\n", encoding="utf-8")
    (root / "scripts").mkdir(exist_ok=True)
    (root / "scripts" / "study.py").write_text("# source\n", encoding="utf-8")
    (root / "scripts" / "safe_paths.py").write_text("# guard\n", encoding="utf-8")
    (root / "SKILL.md").write_text("---\nname: learning-workflow\ndescription: fixture\n---\n", encoding="utf-8")


def test_plan_never_contains_protected_paths(tmp_path):
    from maintenance import plan_uninstall

    root = tmp_path / "project"
    root.mkdir()
    fake_install(root)

    plan = plan_uninstall(root)
    for entry in plan["remove"]:
        assert entry.split("/")[0] in {".venv", "venv", ".pytest_cache", ".mypy_cache", ".ruff_cache", "__pycache__"} or entry.endswith("__pycache__"), entry


def test_apply_refuses_the_whole_plan_when_one_entry_is_untrusted(tmp_path):
    from maintenance import apply_uninstall

    root = tmp_path / "project"
    root.mkdir()
    fake_install(root)

    # A junction named like a removable cache path must invalidate the plan.
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("keep", encoding="utf-8")
    if not _make_junction(outside, root / ".pytest_cache"):
        pytest.skip("junction creation is not permitted on this host")

    with pytest.raises(ValueError):
        apply_uninstall(root)

    assert (root / ".venv").exists(), "nothing may be deleted when the plan is refused"
    assert (root / "data" / "programming" / "demo" / "study.sqlite3").exists()
    assert (outside / "keep.txt").exists(), "the junction target must be untouched"


def test_apply_reports_failures_instead_of_swallowing_them(tmp_path, monkeypatch):
    from maintenance import apply_uninstall

    root = tmp_path / "project"
    root.mkdir()
    fake_install(root)
    (root / ".pytest_cache").mkdir()
    (root / ".pytest_cache" / "f").write_text("x", encoding="utf-8")

    real_rmtree = shutil.rmtree

    def flaky(path, *args, **kwargs):
        if Path(path).name == ".pytest_cache":
            raise OSError("locked by another process")
        return real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(shutil, "rmtree", flaky)
    result = apply_uninstall(root)

    assert [Path(entry["path"]).name for entry in result["failed"]] == [".pytest_cache"]
    assert "locked by another process" in result["failed"][0]["error"]
    assert not (root / ".venv").exists(), "other entries must still be processed"
    assert result["removed"]


def test_apply_refuses_when_the_interpreter_lives_inside_the_target(tmp_path, monkeypatch):
    """Removing a venv with that venv's own python leaves a half-deleted environment."""
    import maintenance

    root = tmp_path / "project"
    root.mkdir()
    fake_install(root)

    monkeypatch.setattr(maintenance.sys, "executable", str(root / ".venv" / "python.exe"))
    with pytest.raises(ValueError, match="interpreter"):
        maintenance.apply_uninstall(root)

    assert (root / ".venv").exists(), "nothing may be deleted when the run itself would break"
    assert (root / "data" / "programming" / "demo" / "study.sqlite3").exists()


def test_cache_scan_does_not_cross_a_junction_into_learning_data(tmp_path):
    from maintenance import plan_uninstall

    root = tmp_path / "project"
    root.mkdir()
    fake_install(root)
    (root / "scripts").mkdir(exist_ok=True)

    target = root / "data" / "programming" / "demo"
    link = root / "scripts" / "__pycache__"
    if not _make_junction(target, link):
        pytest.skip("junction creation is not permitted on this host")

    plan = plan_uninstall(root)
    assert not any("scripts/__pycache__" in entry for entry in plan["remove"])
    assert any("__pycache__" not in entry for entry in plan["remove"]) or plan["remove"]
