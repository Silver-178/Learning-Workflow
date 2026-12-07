"""P2.6/P2-R R04 — the artifact scan must work with no repository present."""
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def build_artifact(tmp_path: Path) -> Path:
    archive = tmp_path / "artifact.zip"
    subprocess.run(
        ["git", "archive", "--format=zip", "HEAD", "-o", str(archive)],
        cwd=ROOT, check=True, capture_output=True,
    )
    target = tmp_path / "artifact"
    target.mkdir()
    shutil.unpack_archive(str(archive), str(target))
    return target


@pytest.fixture()
def artifact(tmp_path):
    if not (ROOT / ".git").exists():
        pytest.skip("needs a git checkout to build the artifact fixture")
    return build_artifact(tmp_path)


def hash_manifest(artifact: Path, extra: str | None = None) -> Path:
    files = {
        p.relative_to(artifact).as_posix(): {
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "size": p.stat().st_size,
        }
        for p in artifact.rglob("*") if p.is_file()
    }
    if extra:
        files[extra] = {"sha256": "0" * 64, "size": 0}
    path = artifact.parent / "manifest.json"
    path.write_text(json.dumps({"files": files}, indent=1), encoding="utf-8")
    return path


def test_a_clean_artifact_passes_without_git(artifact):
    from verify_release import verify

    assert not (artifact / ".git").exists(), "the artifact must be scanned with no repository"
    report = verify(artifact, mode="explore")
    assert report["verdict"] == "PASS", report["violations"]
    assert report["git_used"] is False
    assert report["files"] > 80


def test_a_clean_artifact_passes_with_matching_digests(artifact):
    from verify_release import verify

    report = verify(artifact, hash_manifest(artifact))
    assert report["verdict"] == "PASS", report["violations"]
    assert report["manifest"] == "checked"


def test_runtime_data_in_the_artifact_is_refused(artifact):
    from verify_release import verify

    (artifact / "data" / "programming" / "demo").mkdir(parents=True)
    (artifact / "data" / "programming" / "demo" / "study.sqlite3").write_text("db", encoding="utf-8")

    report = verify(artifact, mode="explore")
    assert report["verdict"] == "FAIL"
    kinds = {item["kind"] for item in report["violations"]}
    assert "forbidden_path" in kinds
    assert any(item["path"] == "data" for item in report["violations"])


def test_a_second_skill_entry_is_refused(artifact):
    from verify_release import verify

    (artifact / "adapters" / "SKILL.md").write_text("---\nname: dup\n---\n", encoding="utf-8")

    report = verify(artifact, mode="explore")
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "skill_entry" for item in report["violations"])


def test_a_missing_licence_file_is_refused(artifact):
    from verify_release import verify

    (artifact / "LICENSES" / "THIRD_PARTY_NOTICES.md").unlink()

    report = verify(artifact, mode="explore")
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "missing_file" for item in report["violations"])


def test_a_hardcoded_home_path_is_refused(artifact):
    from verify_release import verify

    readme = artifact / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8") + "\nC:\\Users\\someone\\notes\n", encoding="utf-8")

    report = verify(artifact, mode="explore")
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "absolute_windows_path" for item in report["violations"])


def test_a_link_in_the_artifact_is_refused(artifact, tmp_path):
    from verify_release import verify

    target = tmp_path / "outside"
    target.mkdir()
    link = artifact / "linked"
    made = False
    try:
        import os
        os.symlink(target, link, target_is_directory=True)
        made = True
    except (OSError, NotImplementedError):
        result = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True, text=True,
        )
        made = result.returncode == 0
    if not made:
        pytest.skip("link creation is not permitted on this host")

    report = verify(artifact, mode="explore")
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "link" for item in report["violations"])


def test_a_traversing_zip_entry_is_refused(tmp_path):
    from verify_release import verify

    archive = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("../../escape.txt", "x")
        handle.writestr("package/SKILL.md", "x")

    report = verify(archive)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "archive_entry" for item in report["violations"])


def test_the_whitelist_catches_missing_and_extra_files(artifact):
    from verify_release import verify

    manifest = hash_manifest(artifact)
    assert verify(artifact, manifest)["verdict"] == "PASS"

    (artifact / "unexpected.txt").write_text("x", encoding="utf-8")
    report = verify(artifact, manifest)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "whitelist_extra" for item in report["violations"])


def test_a_missing_whitelisted_file_is_reported(artifact):
    from verify_release import verify

    report = verify(artifact, hash_manifest(artifact, extra="ghost.txt"))
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "whitelist_missing" for item in report["violations"])
