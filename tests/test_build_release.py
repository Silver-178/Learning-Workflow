"""P4.5 — the release build must be deterministic, strict and licence-gated."""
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

FIXTURE_FILES = {
    "SKILL.md": "---\nname: learning-workflow\ndescription: fixture\n---\n",
    "AGENTS.md": "# contract\n",
    "README.md": "# readme\n",
    "LICENSES/THIRD_PARTY_NOTICES.md": "# notices\n",
    "LICENSES/EXERCISM-MIT-LICENSE.txt": "MIT\n",
    "LICENSES/EDUCATION-AGENT-SKILLS-CC-BY-SA-4.0.txt": "CC BY-SA 4.0\n",
    "requirements.lock": "fsrs==6.3.4\n",
    "requirements-dev.lock": "pytest==9.2.0\n",
    "scripts/safe_paths.py": "# guard\n",
    "scripts/study.py": "# study\n",
    "references/professional-study.md": "# professional\n",
}


def tree(tmp_path: Path, extra: dict | None = None) -> Path:
    root = tmp_path / "src"
    for name, body in {**FIXTURE_FILES, **(extra or {})}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return root


def test_build_is_byte_identical_when_repeated(tmp_path):
    from build_release import build

    root = tree(tmp_path)
    first = build(root, tmp_path / "out1", "v0.1.0")
    second = build(root, tmp_path / "out2", "v0.1.0")

    assert first["archive_sha256"] == second["archive_sha256"]
    assert first["manifest_sha256"] == second["manifest_sha256"]


def test_the_manifest_carries_a_digest_per_file(tmp_path):
    from build_release import build

    root = tree(tmp_path)
    result = build(root, tmp_path / "out", "v0.1.0")
    manifest = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))

    assert manifest["file_count"] == len(FIXTURE_FILES)
    for name, entry in manifest["files"].items():
        assert len(entry["sha256"]) == 64
        assert entry["size"] > 0
        actual = hashlib.sha256((root / name).read_bytes()).hexdigest()
        assert entry["sha256"] == actual


def test_the_sidecar_digest_matches_the_archive(tmp_path):
    from build_release import build, sha256_file

    root = tree(tmp_path)
    result = build(root, tmp_path / "out", "v0.1.0")
    sidecar = Path(result["archive"]).with_suffix(".zip.sha256")
    recorded = sidecar.read_text(encoding="utf-8").split()[0]
    assert recorded == sha256_file(Path(result["archive"]))


def test_excluded_content_never_enters_the_artifact(tmp_path):
    from build_release import build

    root = tree(tmp_path)
    for name in ("data/programming/demo/study.sqlite3", "memory/local/PROFILE.md",
                 ".release-audit/x.json", ".specify/y.json", "dist/old.zip"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")

    result = build(root, tmp_path / "out", "v0.1.0")
    with zipfile.ZipFile(result["archive"]) as handle:
        names = set(handle.namelist())
    for forbidden in ("data/", "memory/local/", ".release-audit/", ".specify/", "dist/"):
        assert not any(name.startswith(forbidden) for name in names), forbidden


def test_the_build_is_preview_only_until_authorised(tmp_path):
    from build_release import build

    root = tree(tmp_path)
    preview = build(root, tmp_path / "out", "v0.1.0")
    manifest = json.loads(Path(preview["manifest"]).read_text(encoding="utf-8"))
    assert manifest["release_status"] == "PREVIEW_NOT_DISTRIBUTABLE"
    assert manifest["licence_status"] == "AWAITING_RIGHTS_HOLDER"

    # P5.2: --authorised now requires a real LICENSE and a git commit, so a bare
    # fixture cannot claim distributable status. The full path is covered by
    # tests/test_p5_build_boundary.py.
    from build_release import BuildError
    with pytest.raises(BuildError, match="LICENSE"):
        build(root, tmp_path / "out2", "v0.1.0", authorised=True)


def test_windows_reserved_names_are_refused():
    from build_release import validate_names

    for name in ("docs/CON.md", "docs/prn.txt", "docs/AUX", "docs/COM1.md", "docs/lpt9.md"):
        assert any("reserved" in problem for problem in validate_names([name])), name


def test_trailing_dot_and_illegal_characters_are_refused():
    from build_release import validate_names

    assert any("trailing" in p for p in validate_names(["docs/trailing."]))
    assert any("trailing" in p for p in validate_names(["docs/trailing "]))
    for name in ("docs/bad|name.md", "docs/bad?.md", "docs/bad*.md", 'docs/bad"name.md'):
        assert any("illegal character" in p for p in validate_names([name])), name


def test_a_file_that_is_also_a_directory_prefix_is_refused():
    from build_release import validate_names

    problems = validate_names(["docs", "docs/guide.md"])
    assert any("file and directory" in problem for problem in problems)


def test_case_collisions_are_refused():
    from build_release import validate_names

    problems = validate_names(["docs/Guide.md", "docs/guide.md"])
    assert any("case collision" in problem for problem in problems)


def test_overlong_names_are_refused():
    from build_release import MAX_NAME, MAX_PATH, validate_names

    assert any("component too long" in p for p in validate_names(["a" * (MAX_NAME + 1) + ".md"]))
    deep = "/".join(["dir"] * (MAX_PATH // 4)) + "/x.md"
    assert any("path too long" in p for p in validate_names([deep]))


def test_a_link_in_the_tree_is_refused(tmp_path):
    from build_release import BuildError, build

    root = tree(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "x").write_text("x", encoding="utf-8")
    link = root / "linked_dir"
    made = False
    if sys.platform == "win32":
        result = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)],
                                capture_output=True)
        made = result.returncode == 0 and link.exists()
    if not made:
        try:
            import os
            os.symlink(outside, link, target_is_directory=True)
            made = True
        except (OSError, NotImplementedError):
            made = False
    if not made:
        pytest.skip("link creation is not permitted on this host")

    with pytest.raises(BuildError, match="link"):
        build(root, tmp_path / "out", "v0.1.0")


def test_the_built_archive_round_trips_through_the_checker(tmp_path):
    from build_release import build, check

    root = tree(tmp_path)
    result = build(root, tmp_path / "out", "v0.1.0")
    report = check(Path(result["archive"]), Path(result["manifest"]))
    assert report["verdict"] == "PASS", report["problems"]


def test_tampering_with_the_archive_is_detected(tmp_path):
    from build_release import build, check

    root = tree(tmp_path)
    result = build(root, tmp_path / "out", "v0.1.0")
    archive = Path(result["archive"])

    rewritten = tmp_path / "tampered.zip"
    with zipfile.ZipFile(archive) as source, zipfile.ZipFile(rewritten, "w") as target:
        for info in source.infolist():
            body = source.read(info.filename)
            if info.filename == "README.md":
                body = b"# readme changed\n"
            target.writestr(info, body)

    report = check(rewritten, Path(result["manifest"]))
    assert report["verdict"] == "FAIL"
    assert any("README.md" in problem for problem in report["problems"])


def test_the_build_refuses_a_root_that_is_not_this_project(tmp_path):
    from build_release import BuildError, build

    fake = tmp_path / "fake"
    (fake / "scripts").mkdir(parents=True)
    with pytest.raises(ValueError):
        build(fake, tmp_path / "out", "v0.1.0")


def test_cli_defaults_to_current_v021_version():
    source = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
    assert 'parser.add_argument("--version", default="v0.2.1")' in source
