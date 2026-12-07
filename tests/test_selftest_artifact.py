"""P6/F06 — the tamper self-test must tamper with the archive, not the working tree."""
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

FIXTURE = {
    "SKILL.md": "---\nname: learning-workflow\ndescription: fixture\n---\n",
    "AGENTS.md": "# contract\n",
    "README.md": "# readme with enough body to mutate safely\n",
    "LICENSES/THIRD_PARTY_NOTICES.md": "# notices\n",
    "LICENSES/EXERCISM-MIT-LICENSE.txt": "MIT\n",
    "LICENSES/EDUCATION-AGENT-SKILLS-CC-BY-SA-4.0.txt": "CC BY-SA 4.0\n",
    "requirements.lock": "fsrs==6.3.4\n",
    "requirements-dev.lock": "pytest==9.2.0\n",
    "scripts/safe_paths.py": "# guard\n",
}


def built(tmp_path):
    from build_release import build

    root = tmp_path / "src"
    for name, body in FIXTURE.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return build(root, tmp_path / "out", "v1.0.0-beta.1")


def test_the_self_test_passes_on_a_honest_build(tmp_path):
    from selftest_artifact import run

    result = built(tmp_path)
    report = run(Path(result["archive"]), Path(result["manifest"]))
    assert report["verdict"] == "PASS", report["checks"]
    assert all(check["ok"] for check in report["checks"])


def test_the_self_test_actually_changes_archive_bytes(tmp_path):
    """The defect: the old CI step edited the worktree, leaving the zip intact."""
    import hashlib

    from selftest_artifact import tamper

    result = built(tmp_path)
    archive = Path(result["archive"])
    tampered = tamper(archive, "README.md")
    try:
        with zipfile.ZipFile(archive) as a, zipfile.ZipFile(tampered) as b:
            assert a.read("README.md") != b.read("README.md"), "the entry content must differ"
            assert b.read("AGENTS.md") == a.read("AGENTS.md"), "other entries must be untouched"
            assert len(b.read("README.md")) == len(a.read("README.md")), "same length: only the digest changes"
        assert hashlib.sha256(archive.read_bytes()).hexdigest() != hashlib.sha256(tampered.read_bytes()).hexdigest()
    finally:
        tampered.unlink(missing_ok=True)


def test_both_verifiers_reject_the_same_tampered_archive(tmp_path):
    from build_release import check
    from selftest_artifact import tamper
    from verify_release import verify

    result = built(tmp_path)
    archive, manifest = Path(result["archive"]), Path(result["manifest"])
    tampered = tamper(archive, "README.md")
    try:
        assert check(tampered, manifest)["verdict"] == "FAIL"
        report = verify(tampered, manifest)
        assert report["verdict"] == "FAIL"
        assert any(item["kind"] == "content_mismatch" for item in report["violations"])
    finally:
        tampered.unlink(missing_ok=True)


def test_the_failure_is_not_a_duplicate_or_a_broken_zip(tmp_path):
    from selftest_artifact import tamper, run

    result = built(tmp_path)
    report = run(Path(result["archive"]), Path(result["manifest"]))
    kinds = set(report["tampered_violations"])
    assert "content_mismatch" in kinds
    assert "duplicate_entry" not in kinds
    assert "archive_entry" not in kinds


def test_the_cli_exits_zero_on_an_honest_build(tmp_path):
    result = built(tmp_path)
    done = subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts" / "selftest_artifact.py"),
         result["archive"], result["manifest"], "--json"],
        capture_output=True, text=True,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    payload = json.loads(done.stdout)
    assert payload["verdict"] == "PASS"


def test_a_swapped_manifest_is_caught_by_the_self_test(tmp_path):
    """A clean archive with the wrong manifest must not pass the clean half."""
    from selftest_artifact import run

    result = built(tmp_path)
    manifest = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
    manifest["files"]["README.md"]["sha256"] = "0" * 64
    other = tmp_path / "wrong.json"
    other.write_text(json.dumps(manifest), encoding="utf-8")

    report = run(Path(result["archive"]), other)
    assert report["verdict"] == "FAIL", "an inaccurate manifest must fail the clean check"


def test_the_ci_step_uses_the_self_test_script():
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "selftest_artifact.py" in text
    # the old, wrong approach modified the worktree instead of the archive
    assert "printf '\\n# tampered\\n' >> requirements.lock" not in text
