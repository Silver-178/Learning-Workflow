"""P2.5 — locked dependencies, real coach invocation, and tracked-file hygiene."""
import json
import re
import subprocess
import sys
from importlib import metadata
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

LOCK_FILES = ("requirements.lock", "requirements-dev.lock")


def locked_pins(rel: str) -> dict:
    pins = {}
    for line in (ROOT / rel).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, version = line.split("==")
        pins[name.strip()] = version.strip()
    return pins


def test_lock_files_are_fully_pinned_without_ranges():
    for rel in LOCK_FILES:
        text = (ROOT / rel).read_text(encoding="utf-8")
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            assert "==" in line, f"{rel}: {line!r} is not an exact pin"
            assert not re.search(r"[<>=!~*]", line.split("==")[0]), f"{rel}: {line!r} has a range"


def test_locked_versions_match_the_installed_metadata():
    mismatches = []
    for rel in LOCK_FILES:
        for name, version in locked_pins(rel).items():
            try:
                installed = metadata.version(name)
            except metadata.PackageNotFoundError:
                mismatches.append(f"{name}: locked {version}, not installed")
                continue
            if installed != version:
                mismatches.append(f"{name}: locked {version}, installed {installed}")
    assert not mismatches, mismatches


def test_pip_check_reports_no_broken_requirements():
    result = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        capture_output=True, text=True, timeout=180,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_coach_adapter_does_not_write_to_the_user_home(tmp_path, monkeypatch):
    """Real invocation of the vendored runtime, with the home directory redirected."""
    home = tmp_path / "fakehome"
    home.mkdir()
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("HOME", str(home))

    root = tmp_path / "project"
    materials = root / "data" / "professional" / "demo" / "materials"
    materials.mkdir(parents=True)
    (materials / "chapter.md").write_text("# Chapter one\n\nPhotosynthesis converts light.\n", encoding="utf-8")

    from coach_adapter import run

    code = run(root, "demo", "setup", [])

    assert code in (0, None), f"coach setup returned {code}"
    leaked = sorted(p.as_posix() for p in home.rglob("*"))
    assert leaked == [], f"coach wrote into the user home: {leaked}"
    cache = root / "data" / "coach-cache" / "demo"
    assert cache.is_dir(), "the cache must stay inside the project"
    assert (cache / "study_state.json").is_file()


def test_no_runtime_artifacts_or_memory_are_tracked():
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, timeout=120,
    ).stdout.splitlines()
    forbidden = [p for p in tracked if p.startswith(("data/", "memory/local/", "quarantine/", "audit/"))
                 or p.endswith((".sqlite3", ".db", ".env"))]
    assert forbidden == [], forbidden


def test_personal_info_does_not_appear_in_shipped_text():
    skip = {".git", ".venv", "upstream", "resources", "__pycache__", ".release-audit",
            "specs", ".specify", ".opencode"}
    # Adversarial fixtures are allowed to contain the strings they must reject.
    allow = {"tests/test_safe_paths.py"}
    patterns = {
        "absolute_path": re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/](?!\\)"),
        "home": re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+"),
        "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    }
    hits = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".md", ".py", ".json", ".ps1", ".sh", ".txt"}:
            continue
        relative = path.relative_to(ROOT)
        if set(relative.parts) & skip or relative.as_posix() in allow:
            continue
        text = path.read_text(encoding="utf-8-sig", errors="ignore")
        for name, pattern in patterns.items():
            if pattern.search(text):
                hits.append(f"{relative.as_posix()}: {name}")
    assert hits == [], hits
