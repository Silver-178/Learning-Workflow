"""P4.3 — the shipped examples must actually run and must not touch the repository."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = [
    ROOT / "examples" / "professional-course" / "run.py",
    ROOT / "examples" / "programming-course" / "run.py",
]


def snapshot() -> set[str]:
    return {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*")
            if p.is_file() and not (set(p.relative_to(ROOT).parts) &
                                    {".git", ".venv", "__pycache__", ".release-audit", "dist"})}


@pytest.mark.parametrize("script", EXAMPLES, ids=lambda p: p.parent.name)
def test_example_runs_and_reports_success(script):
    assert script.is_file(), f"missing example {script}"
    before = snapshot()
    result = subprocess.run([sys.executable, "-B", str(script)],
                            capture_output=True, text=True, cwd=ROOT, timeout=180)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "OK" in result.stdout
    after = snapshot()
    assert before == after, f"{script.parent.name} wrote into the repository"


def test_examples_carry_no_personal_data_or_absolute_paths():
    import re

    pattern = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/](?!\\)")
    for script in EXAMPLES:
        text = script.read_text(encoding="utf-8")
        assert not pattern.search(text), f"{script} contains an absolute path"
        assert "Computational" not in text
        assert "@" not in text, f"{script} contains an email-shaped string"


def test_examples_use_temporary_workspaces():
    for script in EXAMPLES:
        text = script.read_text(encoding="utf-8")
        assert "TemporaryDirectory" in text, f"{script} must not write into the repository"


def test_the_examples_index_lists_both():
    index = (ROOT / "examples" / "README.md").read_text(encoding="utf-8")
    assert "professional-course" in index
    assert "programming-course" in index
    assert "not evidence" in index.lower() or "not** evidence" in index.lower()
