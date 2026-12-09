"""P2-R R04/R05/R06 — a release may only pass with per-file digests."""
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

REQUIRED = {
    "SKILL.md": "---\nname: learning-workflow\ndescription: fixture\n---\n",
    "AGENTS.md": "# contract\n",
    "README.md": "# readme\n",
    "LICENSES/THIRD_PARTY_NOTICES.md": "# notices\n",
    "LICENSES/EXERCISM-MIT-LICENSE.txt": "MIT\n",
    "LICENSES/EDUCATION-AGENT-SKILLS-CC-BY-SA-4.0.txt": "CC BY-SA 4.0\n",
    "requirements.lock": "fsrs==6.3.4\n",
    "requirements-dev.lock": "pytest==9.2.0\n",
    "scripts/safe_paths.py": "# guard\n",
    "references/professional-study.md": "# professional\n",
}


def make_artifact(base: Path) -> Path:
    artifact = base / "artifact"
    for name, body in REQUIRED.items():
        path = artifact / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return artifact


def manifest_for(artifact: Path, extra: dict | None = None, drop: str | None = None) -> Path:
    files = {}
    for path in sorted(artifact.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(artifact).as_posix()
        if rel == drop:
            continue
        files[rel] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "size": path.stat().st_size}
    if extra:
        files.update(extra)
    out = artifact.parent / "manifest.json"
    out.write_text(json.dumps({"files": files}, indent=1), encoding="utf-8")
    return out


def test_release_mode_refuses_without_a_manifest(tmp_path):
    from verify_release import verify

    artifact = make_artifact(tmp_path)
    report = verify(artifact)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "manifest_required" for item in report["violations"])


def test_a_name_only_manifest_is_not_enough(tmp_path):
    from verify_release import verify

    artifact = make_artifact(tmp_path)
    manifest = tmp_path / "names.json"
    manifest.write_text(json.dumps({"files": sorted(
        p.relative_to(artifact).as_posix() for p in artifact.rglob("*") if p.is_file()
    )}), encoding="utf-8")

    report = verify(artifact, manifest)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "manifest_without_hashes" for item in report["violations"])


def test_matching_digests_pass(tmp_path):
    from verify_release import verify

    artifact = make_artifact(tmp_path)
    report = verify(artifact, manifest_for(artifact))
    assert report["verdict"] == "PASS", report["violations"]
    assert report["manifest"] == "checked"
    assert report["licence"]["presence"] == "PASS"
    assert report["licence"]["validity"] == "NOT_VERIFIABLE"


def test_a_modified_file_with_the_same_name_fails(tmp_path):
    from verify_release import verify

    artifact = make_artifact(tmp_path)
    manifest = manifest_for(artifact)
    (artifact / "README.md").write_text("# readme changed\n", encoding="utf-8")

    report = verify(artifact, manifest)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "content_mismatch" and item["path"] == "README.md"
               for item in report["violations"])


def test_adding_a_file_fails_the_whitelist(tmp_path):
    from verify_release import verify

    artifact = make_artifact(tmp_path)
    manifest = manifest_for(artifact)
    (artifact / "extra.txt").write_text("x", encoding="utf-8")

    report = verify(artifact, manifest)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "whitelist_extra" for item in report["violations"])


def test_removing_a_file_fails_the_whitelist(tmp_path):
    from verify_release import verify

    artifact = make_artifact(tmp_path)
    manifest = manifest_for(artifact)
    (artifact / "AGENTS.md").unlink()

    report = verify(artifact, manifest)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "whitelist_missing" for item in report["violations"])


def test_unreadable_text_is_reported_not_skipped(tmp_path):
    from verify_release import verify

    artifact = make_artifact(tmp_path)
    manifest = manifest_for(artifact)
    (artifact / "AGENTS.md").write_bytes(b"\xff\xfe\x00bad utf-8")

    report = verify(artifact, manifest)
    assert report["verdict"] == "FAIL"
    kinds = {item["kind"] for item in report["violations"]}
    assert "unreadable_text" in kinds or "content_mismatch" in kinds


# --------------------------------------------------------------------------
# ZIP metadata
# --------------------------------------------------------------------------

def _zip_with(tmp_path: Path, entries: list[tuple[str, bytes]], **kwargs) -> Path:
    path = tmp_path / "artifact.zip"
    with zipfile.ZipFile(path, "w", **kwargs) as archive:
        for name, body in entries:
            archive.writestr(name, body)
    return path


def test_a_duplicate_zip_entry_is_refused(tmp_path):
    from verify_release import verify

    with pytest.warns(UserWarning, match="Duplicate name"):
        path = _zip_with(tmp_path, [("SKILL.md", b"a"), ("SKILL.md", b"b")])
    report = verify(path)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "duplicate_entry" for item in report["violations"])


def test_a_case_colliding_entry_is_refused(tmp_path):
    from verify_release import verify

    path = _zip_with(tmp_path, [("README.md", b"a"), ("readme.md", b"b")])
    report = verify(path)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "case_collision" for item in report["violations"])


def test_an_absolute_or_drive_entry_is_refused(tmp_path):
    from verify_release import verify

    for name in ("/etc/passwd", "C" + ":/Windows/win.ini", "..\\..\\escape.txt"):
        path = _zip_with(tmp_path / name.replace("/", "_").replace("\\", "_") if False else tmp_path,
                         [(name, b"x")])
        report = verify(path)
        assert report["verdict"] == "FAIL", name
        assert any(item["kind"] == "archive_entry" for item in report["violations"]), name
        path.unlink()


def test_a_symlink_entry_is_refused(tmp_path):
    from verify_release import verify

    path = tmp_path / "links.zip"
    with zipfile.ZipFile(path, "w") as archive:
        info = zipfile.ZipInfo("evil_link")
        info.external_attr = (0o120777 << 16)
        archive.writestr(info, "target")

    report = verify(path)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "link" for item in report["violations"])


def test_metadata_is_checked_before_any_entry_is_read(tmp_path, monkeypatch):
    from verify_release import verify

    path = _zip_with(tmp_path, [("../escape.txt", b"x")])

    def explode(*args, **kwargs):
        raise AssertionError("archive content was read before metadata validation")

    monkeypatch.setattr(zipfile.ZipFile, "read", explode)
    monkeypatch.setattr(zipfile.ZipFile, "extractall", explode)

    report = verify(path)
    assert report["verdict"] == "FAIL"


def test_entry_count_limit_is_enforced(tmp_path):
    from verify_release import verify

    entries = [(f"f{i}.txt", b"x") for i in range(5)]
    path = _zip_with(tmp_path, entries)
    report = verify(path, limits={"max_files": 3})
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "limit_files" for item in report["violations"])


def test_single_entry_size_limit_is_enforced(tmp_path):
    from verify_release import verify

    path = _zip_with(tmp_path, [("big.bin", b"x" * 4096)])
    report = verify(path, limits={"max_file_bytes": 1024})
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "limit_size" for item in report["violations"])


def test_total_uncompressed_limit_is_enforced(tmp_path):
    from verify_release import verify

    path = _zip_with(tmp_path, [("a.bin", b"x" * 2048), ("b.bin", b"y" * 2048)])
    report = verify(path, limits={"max_total_bytes": 1024})
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "limit_total" for item in report["violations"])
