"""Security and routing checks for the tag-triggered release workflow."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"
TEXT = WORKFLOW.read_text(encoding="utf-8")


def test_release_waits_for_a_successful_push_ci_run_and_exact_tag():
    assert 'workflows: ["CI"]' in TEXT
    assert "types: [completed]" in TEXT
    assert "workflow_run.conclusion == 'success'" in TEXT
    assert "workflow_run.event == 'push'" in TEXT
    assert "startsWith(github.event.workflow_run.head_branch, 'v')" in TEXT
    assert 'git describe --tags --exact-match "$SOURCE_SHA"' in TEXT
    assert "if: steps.tag.outputs.release_tag != ''" in TEXT


def test_release_job_has_only_scoped_write_permission():
    assert "permissions:\n  contents: read" in TEXT
    assert "    permissions:\n      contents: write" in TEXT
    assert "GH_TOKEN: ${{ github.token }}" in TEXT
    assert "secrets." not in TEXT


def test_release_workflow_uses_only_pinned_official_actions():
    uses = [line.split("uses:", 1)[1].strip() for line in TEXT.splitlines() if "uses:" in line]
    assert uses
    allowed = {"actions/checkout", "actions/setup-python"}
    for reference in uses:
        name, _, ref = reference.partition("@")
        ref = ref.split()[0]
        assert name in allowed
        assert re.fullmatch(r"[0-9a-f]{40}", ref)
    assert TEXT.count("persist-credentials: false") == 1


def test_release_workflow_builds_and_verifies_authorised_tag_artifacts():
    assert 'scripts/build_release.py --version "$RELEASE_TAG"' in TEXT
    assert "--authorised" in TEXT
    assert "scripts/verify_release.py" in TEXT
    assert "scripts/selftest_artifact.py" in TEXT
    assert "scripts/publish_release.py" in TEXT


def test_publish_script_migrates_the_existing_v010_draft():
    script = (ROOT / "scripts" / "publish_release.py").read_text(encoding="utf-8")
    assert 'LEGACY_V010_DRAFT_TAG = "v0.1.0-beta.1"' in script
    assert 'git_output(root, "rev-parse", "HEAD")' in script
    assert 'manifest["source_commit"] != head' in script
    assert '"PATCH",' in script
    assert '"draft": False' in script
    assert '"prerelease": "-" in tag' in script


def test_v010_release_notes_are_present():
    sys.path.insert(0, str(ROOT / "scripts"))
    from publish_release import release_notes

    notes = release_notes(ROOT, "v0.1.0")
    assert "first usable release" in notes.lower()
    assert "not a beta" in notes


def test_v015_release_notes_are_present():
    sys.path.insert(0, str(ROOT / 'scripts'))
    from publish_release import release_notes
    notes = release_notes(ROOT, 'v0.1.5')
    assert 'independent course onboarding' in notes
    assert 'Existing course databases' in notes
    assert 'local-only' in notes


def test_v020_release_notes_are_present():
    sys.path.insert(0, str(ROOT / 'scripts'))
    from publish_release import release_notes
    notes = release_notes(ROOT, 'v0.2.0')
    assert 'no-materials' in notes.lower()
    assert 'course master plan' in notes.lower()
    assert 'output quality' in notes.lower()


def test_v021_release_notes_are_present():
    sys.path.insert(0, str(ROOT / 'scripts'))
    from publish_release import release_notes
    notes = release_notes(ROOT, 'v0.2.1')
    assert 'Day / Lesson choice' in notes
    assert 'Lesson review queue' in notes
    assert 'Day and Lesson review histories remain isolated' in notes
