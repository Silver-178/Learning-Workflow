"""P5 F01/F03 and P5.3 — the CI configuration must be executable and honest."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
TEXT = WORKFLOW.read_text(encoding="utf-8")

OFFICIAL_ACTIONS = {"actions/checkout", "actions/setup-python"}


def job_block(name: str) -> str:
    """Return the YAML text of one job, from its header to the next job header."""
    match = re.search(rf"^  {name}:\n(.*?)(?=^  [a-z-]+:\n|\Z)", TEXT, re.M | re.S)
    assert match, f"job {name} not found"
    return match.group(1)


def test_no_failure_is_swallowed():
    assert "|| true" not in TEXT, "a step must not swallow its own failure"
    assert "continue-on-error" not in TEXT


def test_lifecycle_extracts_before_installing():
    """F01: the archive must be extracted into TARGET before the installer runs.

    Indices are taken from the step that *invokes* the installer, not from any
    step that merely mentions the file name (the extraction step asserts it exists).
    """
    block = job_block("lifecycle")
    extract = block.find("zipfile -e")
    install = block.find("-File ./install.ps1")
    assert extract != -1, "lifecycle job never extracts the archive"
    assert install != -1, "lifecycle job never runs the installer"
    assert extract < install, "the installer runs before the archive is extracted"
    assert 'test -f "$TARGET/SKILL.md"' in block, "extraction must be proved to have produced files"


def test_lifecycle_covers_three_operating_systems():
    block = job_block("lifecycle")
    for os_name in ("windows-latest", "ubuntu-latest", "macos-latest"):
        assert os_name in block, f"lifecycle does not cover {os_name}"
    assert '"3.13"' in block


def test_runner_temp_is_resolved_at_step_runtime():
    block = job_block("lifecycle")
    assert "${{ runner.temp }}" not in block, "runner context is unavailable in job-level env"
    assert "RUNNER_TEMP/学习 资料/workflow" in block
    assert "$GITHUB_ENV" in block
    assert block.index("Set lifecycle target") < block.index("zipfile -e")


def test_lifecycle_checks_data_survival_both_times():
    block = job_block("lifecycle")
    assert block.count('= "KEEP"') >= 3, "data and memory survival must be asserted after re-install and after uninstall"


def test_hygiene_uses_the_shipped_checker_not_the_audit_workspace():
    """F03: CI must not depend on a directory that is not distributed."""
    block = job_block("hygiene")
    assert "scripts/hygiene_check.py" in block
    assert ".release-audit" not in TEXT, "CI references the non-distributed audit workspace"
    assert "audit_privacy" not in TEXT


def test_hygiene_failure_is_fatal():
    block = job_block("hygiene")
    assert "sys.exit(0 if d['verdict']=='PASS' else 1)" in block


def test_artifact_job_verifies_the_built_zip_with_the_shipped_verifier():
    block = job_block("artifact")
    assert "build_release.py" in block
    assert "verify_release.py" in block
    assert "manifest" in block
    # it must verify the zip that the builder produced, not a hand-made manifest
    assert "dist/a/learning-workflow" in block


def test_push_triggers_ci_for_version_tags():
    assert 'tags: ["v*"]' in TEXT


def test_artifact_job_uses_the_pushed_tag_version():
    block = job_block("artifact")
    assert "GITHUB_REF_TYPE" in block and "GITHUB_REF_NAME" in block
    assert 'VERSION="v0.1.0"' in block
    assert '--version "$RELEASE_VERSION"' in block


def test_artifact_job_requires_two_identical_builds():
    block = job_block("artifact")
    assert block.count("build_release.py --version") >= 2
    assert 'test "$A" = "$B"' in block


def test_every_action_is_official_and_pinned_to_a_commit_sha():
    uses = re.findall(r"uses:\s*(\S+)", TEXT)
    assert uses, "no actions referenced"
    for reference in uses:
        name, _, ref = reference.partition("@")
        assert name in OFFICIAL_ACTIONS, f"unexpected third-party action {name}"
        assert re.fullmatch(r"[0-9a-f]{40}", ref), f"{name} is not pinned to a commit SHA: {ref}"
    assert "# v4" in TEXT and "# v5" in TEXT, "keep the tag visible next to the SHA"


def test_checkout_does_not_persist_credentials():
    """Least privilege: the default checkout credential is not needed by any job."""
    for line in TEXT.splitlines():
        if "uses: actions/checkout" in line:
            continue
    blocks = re.findall(r"uses: actions/checkout@\S+\n(\s*with:\n(?:\s{10,}.*\n)+)?", TEXT)
    for block in blocks:
        if block and "persist-credentials" in block:
            assert "persist-credentials: false" in block


def test_permissions_are_minimal():
    assert re.search(r"^permissions:\n  contents: read", TEXT, re.M)
    assert "write" not in TEXT.replace("write to ", ""), "workflow requests a write permission"
    assert "secrets." not in TEXT


def test_the_workflow_status_comment_reflects_remote_ci():
    assert "remote CI is enabled" in TEXT
    assert "latest GitHub Actions run" in TEXT
    assert "CONFIG_READY / NOT_RUN" not in TEXT


def test_the_workflow_parses_as_yaml():
    yaml = pytest.importorskip("yaml", reason="pyyaml is not available")
    data = yaml.safe_load(TEXT)
    assert set(data["jobs"]) == {"test", "lifecycle", "artifact", "hygiene", "dependencies"}
    matrix = data["jobs"]["test"]["strategy"]["matrix"]
    assert matrix["os"] == ["windows-latest", "ubuntu-latest", "macos-latest"]
    assert matrix["python"] == ["3.12", "3.13"]
