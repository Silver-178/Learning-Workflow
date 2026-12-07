from pathlib import Path
import json
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from route import select

def shipped_files(name: str) -> list[Path]:
    """Files in the shipped tree only.

    `.release-audit/` is contractually excluded from the release, so a nested
    evidence copy must not be mistaken for a second entry point.
    """
    skip = {".git", ".release-audit", ".venv", "venv", "__pycache__", ".pytest_cache"}
    hits = [
        p for p in ROOT.rglob(name)
        if not (set(p.relative_to(ROOT).parts) & skip)
    ]
    return sorted(hits)


def test_today_root_skill_and_two_modes():
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert "name: learning-workflow" in skill
    assert (ROOT / "references/professional-study.md").is_file()
    assert (ROOT / "references/programming-study.md").is_file()
    assert shipped_files("SKILL.md") == [ROOT / "SKILL.md"]

def test_explicit_exclusive_routing():
    a = select("professional-study", "explain")
    b = select("programming-study", "assessment")
    assert a["workflow"] != b["workflow"]
    assert a["strategy"] == "direct-teaching"
    assert b["strategy"] == "no-assistance"
    assert select()["skill"] is None

def test_memory_starts_empty_and_installation_local():
    profile = (ROOT / "memory/templates/PROFILE.md").read_text(encoding="utf-8")
    env = json.loads((ROOT / "memory/templates/ENVIRONMENT.json").read_text(encoding="utf-8"))
    experience = (ROOT / "memory/templates/EXPERIENCE.md").read_text(encoding="utf-8")
    assert "intentionally empty" in profile
    assert env["initialized"] is False
    assert "No recipient-specific experience" in experience
    assert not (ROOT / "memory/local").exists() or (ROOT / "memory/local").is_dir()

def test_no_personal_legacy_data_shipped():
    """Personal data must never be *tracked*; a used installation may legally own it.

    The previous contract asserted that `data/` did not exist. That was true of a
    pristine package but false for every learner who had used it, and it made a
    re-install fail. The protection it was standing in for — "no personal record
    can enter the repository" — is asserted directly instead.
    """
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for required in ("/data/", "/quarantine/", "/audit/", "/memory/local/"):
        assert required in ignore, f".gitignore must keep {required} out of the repository"

    if (ROOT / ".git").exists() and shutil.which("git"):
        tracked = subprocess.run(
            ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True,
        ).stdout.splitlines()
        leaked = [p for p in tracked if p.startswith(("data/", "quarantine/", "audit/", "memory/local/"))]
        assert not leaked, f"personal data is tracked: {leaked}"

    docs = [
        ROOT / "README.md",
        ROOT / "AGENTS.md",
        ROOT / "shared/runtime-guide.md",
        ROOT / "shared/state-contract.md",
        ROOT / "references/programming-study.md",
    ]
    text = "\n".join(p.read_text(encoding="utf-8") for p in docs).lower()
    private_marker = "computational" + "-" + "bme"
    assert private_marker not in text
