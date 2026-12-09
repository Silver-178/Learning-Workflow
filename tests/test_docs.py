"""P4.2 — the product documentation must exist, cross-link, and make no false claims."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "README.md",
    "README.zh-CN.md",
    "docs/quickstart.md",
    "docs/architecture.md",
    "docs/platform-compatibility.md",
    "docs/troubleshooting.md",
    "docs/versioning.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    ".github/pull_request_template.md",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml",
    ".github/workflows/ci.yml",
    ".github/workflows/release.yml",
]


@pytest.mark.parametrize("rel", REQUIRED)
def test_required_document_exists(rel):
    path = ROOT / rel
    assert path.is_file(), f"missing {rel}"
    assert path.stat().st_size > 200, f"{rel} looks empty"


def test_markdown_links_resolve():
    missing = []
    for rel in REQUIRED:
        if not rel.endswith(".md"):
            continue
        text = (ROOT / rel).read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)#]+)\)", text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            resolved = (ROOT / rel).parent / target
            if not resolved.exists():
                missing.append(f"{rel} -> {target}")
    assert missing == [], missing


def test_no_fake_badges_or_invented_metrics():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    for suspicious in ("shields.io", "badge", "★", "stars", "10,000 users", "3x faster"):
        assert suspicious.lower() not in text.lower(), f"README contains {suspicious!r}"


def test_platform_status_is_separated_from_claims():
    text = (ROOT / "docs" / "platform-compatibility.md").read_text(encoding="utf-8").lower()
    assert "verified" in text and "not run" in text
    assert "remote ci status: pass" in text
    assert "12/12 jobs succeeded" in text
    readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()
    assert "unverified" in readme


def test_licence_status_is_stated_in_both_readmes():
    for rel in ("README.md", "README.zh-CN.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        lowered = text.lower()
        assert "mit" in lowered, f"{rel} does not state the MIT licence"
        assert "cc by-sa 4.0" in lowered, f"{rel} does not state the CC BY-SA file"
        assert "cybersilver" in lowered, f"{rel} does not name the copyright holder"


def test_the_chinese_readme_covers_the_same_headings():
    english = (ROOT / "README.md").read_text(encoding="utf-8")
    chinese = (ROOT / "README.zh-CN.md").read_text(encoding="utf-8")
    for required in ("SKILL.md", "install.ps1", "install.sh", "memory/templates", "LICENSES/"):
        assert required in english and required in chinese, required


def test_documents_contain_no_absolute_or_personal_paths():
    pattern = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/](?!\\)")
    for rel in REQUIRED:
        if not rel.endswith(".md"):
            continue
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert not pattern.search(text), f"{rel} contains an absolute path"


def test_ci_workflow_reflects_remote_ci_enabled():
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "remote CI is enabled" in text
    assert "CONFIG_READY / NOT_RUN" not in text
    assert "windows-latest" in text and "ubuntu-latest" in text and "macos-latest" in text
    assert '"3.12"' in text and '"3.13"' in text
    # POSIX venv paths must not be used unconditionally on Windows
    assert "Scripts/python.exe" in text


def test_community_files_avoid_private_material():
    for rel in ("CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "@" not in text.replace("@v", "").replace("@ ", "") or "email" in text.lower()
        assert "Computational" not in text
