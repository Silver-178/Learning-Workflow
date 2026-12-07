"""P2-R R01 — the project root must be identified, and its ancestors proven unlinked."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def make_project(base: Path) -> Path:
    project = base / "project"
    (project / "scripts").mkdir(parents=True)
    (project / "scripts" / "safe_paths.py").write_text("# marker\n", encoding="utf-8")
    (project / "SKILL.md").write_text(
        "---\nname: learning-workflow\ndescription: test fixture\n---\n", encoding="utf-8"
    )
    return project


def make_junction(target: Path, link: Path) -> bool:
    if os.name != "nt":
        return False
    result = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True, text=True,
    )
    return result.returncode == 0 and link.exists()


def test_a_bare_scripts_directory_is_not_a_project(tmp_path):
    """A folder that merely contains scripts/ must not pass identity check."""
    from safe_paths import ScopeError, project_root

    fake = tmp_path / "fake"
    (fake / "scripts").mkdir(parents=True)
    with pytest.raises(ScopeError):
        project_root(fake)


def test_a_project_without_the_skill_entry_is_refused(tmp_path):
    from safe_paths import ScopeError, project_root

    project = make_project(tmp_path)
    (project / "SKILL.md").unlink()
    with pytest.raises(ScopeError):
        project_root(project)


def test_a_skill_file_with_another_name_is_refused(tmp_path):
    from safe_paths import ScopeError, project_root

    project = make_project(tmp_path)
    (project / "SKILL.md").write_text("---\nname: something-else\n---\n", encoding="utf-8")
    with pytest.raises(ScopeError):
        project_root(project)


def test_a_project_without_the_guard_module_is_refused(tmp_path):
    from safe_paths import ScopeError, project_root

    project = make_project(tmp_path)
    (project / "scripts" / "safe_paths.py").unlink()
    with pytest.raises(ScopeError):
        project_root(project)


def test_a_real_project_is_accepted(tmp_path):
    from safe_paths import project_root

    project = make_project(tmp_path)
    assert project_root(project) == project.resolve()


def test_the_repository_itself_is_accepted():
    from safe_paths import project_root

    assert project_root(ROOT) == ROOT.resolve()


def test_an_ancestor_link_is_refused(tmp_path):
    """A clean root reached through a junction is still a redirected root."""
    from safe_paths import ScopeError, project_root

    real = tmp_path / "real"
    project = make_project(real)
    linked = tmp_path / "linked"
    if not make_junction(real, linked):
        pytest.skip("junction creation is not permitted on this host")

    with pytest.raises(ScopeError):
        project_root(linked / "project")
    # the direct path still works
    assert project_root(project) == project.resolve()


def test_audit_tools_use_the_identity_check():
    tools = ROOT / ".release-audit" / "tools"
    if not tools.is_dir():
        pytest.skip("audit tooling is not part of the distributed package")
    for name in ("audit_privacy.py", "audit_license_matrix.py"):
        text = (tools / name).read_text(encoding="utf-8")
        assert "project_root" in text, f"{name} must bind to an identified project root"


def test_no_absolute_paths_are_hardcoded_in_shipped_source():
    import re

    pattern = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/](?!\\)")
    offenders = []
    for path in list((ROOT / "scripts").rglob("*.py")) + list((ROOT / "shared").rglob("*")):
        if not path.is_file() or path.suffix not in {".py", ".md", ".json"}:
            continue
        if pattern.search(path.read_text(encoding="utf-8-sig")):
            offenders.append(path.relative_to(ROOT).as_posix())
    assert offenders == []


def test_scope_limits_are_documented_not_claimed_away():
    """The guard must not be described as constraining arbitrary shell execution."""
    text = (ROOT / "scripts" / "safe_paths.py").read_text(encoding="utf-8").lower()
    assert "sandbox" not in text or "not a" in text
    findings = ROOT / ".release-audit" / "P2R-SECURITY-FINDINGS.json"
    if not findings.is_file():
        pytest.skip("the audit record is not part of the distributed package")
    assert findings.is_file(), "scope limits must be recorded for review"
