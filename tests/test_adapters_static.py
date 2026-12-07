"""P3.5 — adapter notes must be thin, accurate and honest about what is verified."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

CLIENTS = ("today", "codex", "opencode", "antigravity", "qoder")
REFERENCED = ("SKILL.md", "install.ps1", "install.sh", "scripts/doctor.py", "README.md")


def test_every_client_has_an_adapter():
    for name in CLIENTS:
        assert (ROOT / "adapters" / f"{name}.md").is_file(), name


def test_each_adapter_names_its_client_and_states_the_non_claim():
    for name in CLIENTS:
        text = (ROOT / "adapters" / f"{name}.md").read_text(encoding="utf-8")
        assert name in text.lower(), f"{name}.md does not name its client"
        assert "not claimed" in text.lower() or "not verified" in text.lower() or "not been verified" in text.lower()


def test_every_referenced_path_exists():
    for name in CLIENTS:
        text = (ROOT / "adapters" / f"{name}.md").read_text(encoding="utf-8")
        for candidate in REFERENCED:
            if candidate in text:
                assert (ROOT / candidate).exists(), f"{name}.md references missing {candidate}"


def test_adapters_stay_thin():
    for name in CLIENTS:
        text = (ROOT / "adapters" / f"{name}.md").read_text(encoding="utf-8")
        assert len(text) < 4000
        lowered = text.lower()
        for term in ("fsrs", "sqlite", "rubric"):
            assert term not in lowered, f"{name}.md duplicates teaching logic"


def test_the_index_lists_every_adapter():
    index = (ROOT / "adapters" / "README.md").read_text(encoding="utf-8")
    for name in CLIENTS:
        assert f"{name}.md" in index, name


def test_no_adapter_claims_automatic_installation():
    forbidden = ("installs automatically", "auto-installs", "automatically registers")
    for name in CLIENTS:
        text = (ROOT / "adapters" / f"{name}.md").read_text(encoding="utf-8").lower()
        for phrase in forbidden:
            assert phrase not in text, f"{name}.md overclaims: {phrase}"


def test_single_skill_entry_point():
    skip = {".git", ".release-audit", ".venv", "venv", "__pycache__", ".pytest_cache", ".specify", ".opencode"}
    found = sorted(
        p for p in ROOT.rglob("SKILL.md")
        if not (set(p.relative_to(ROOT).parts) & skip)
    )
    assert found == [ROOT / "SKILL.md"]
