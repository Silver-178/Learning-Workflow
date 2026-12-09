"""P5 F02 — the builder and the independent verifier must share one manifest contract.

The defect this file prevents: build_release.py wrote ``{path: {sha256, size}}``
while verify_release.py only understood ``{path: sha256}``. Each had its own
tests and each passed, because no test ever fed one tool's output to the other.
"""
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

FIXTURE = {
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


def source_tree(tmp_path: Path) -> Path:
    root = tmp_path / "src"
    for name, body in FIXTURE.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return root


# --------------------------------------------------------------------------
# The regression test: one tool's output consumed by the other tool.
# --------------------------------------------------------------------------

def test_a_real_build_passes_the_independent_verifier(tmp_path):
    from build_release import build
    from verify_release import verify

    root = source_tree(tmp_path)
    result = build(root, tmp_path / "out", "v1.0.0-beta.1")

    report = verify(Path(result["archive"]), Path(result["manifest"]))
    assert report["verdict"] == "PASS", report["violations"]
    assert report["manifest"] == "checked"
    assert report["files"] == len(FIXTURE) + 1, "archive entries include the embedded manifest"


def test_the_embedded_manifest_matches_the_external_one(tmp_path):
    from build_release import build

    root = source_tree(tmp_path)
    result = build(root, tmp_path / "out", "v1.0.0-beta.1")
    with zipfile.ZipFile(result["archive"]) as handle:
        embedded = handle.read("release-manifest.json")
    assert embedded == Path(result["manifest"]).read_bytes()


def test_a_size_mismatch_is_detected_even_when_the_digest_matches(tmp_path):
    from build_release import build
    from verify_release import verify

    root = source_tree(tmp_path)
    result = build(root, tmp_path / "out", "v1.0.0-beta.1")
    manifest = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
    manifest["files"]["README.md"]["size"] = manifest["files"]["README.md"]["size"] + 1
    tampered = tmp_path / "manifest.json"
    tampered.write_text(json.dumps(manifest), encoding="utf-8")

    report = verify(Path(result["archive"]), tampered)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] in {"content_mismatch", "size_mismatch"} for item in report["violations"])


def test_a_bare_digest_map_is_rejected_in_release_mode(tmp_path):
    from build_release import build
    from verify_release import verify

    root = source_tree(tmp_path)
    result = build(root, tmp_path / "out", "v1.0.0-beta.1")
    canonical = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
    legacy = {"files": {name: entry["sha256"] for name, entry in canonical["files"].items()}}
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps(legacy), encoding="utf-8")

    report = verify(Path(result["archive"]), path)
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "manifest_legacy_shape" for item in report["violations"])


def test_a_rewritten_entry_with_the_same_name_fails(tmp_path):
    from build_release import build
    from verify_release import verify

    root = source_tree(tmp_path)
    result = build(root, tmp_path / "out", "v1.0.0-beta.1")

    rewritten = tmp_path / "rewritten.zip"
    with zipfile.ZipFile(result["archive"]) as src, zipfile.ZipFile(rewritten, "w") as dst:
        for info in src.infolist():
            body = src.read(info.filename)
            if info.filename == "README.md":
                body = b"# readme, tampered\n"
            dst.writestr(info, body)

    report = verify(rewritten, Path(result["manifest"]))
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "content_mismatch" and item["path"] == "README.md"
               for item in report["violations"])


def test_an_extra_entry_fails(tmp_path):
    from build_release import build
    from verify_release import verify

    root = source_tree(tmp_path)
    result = build(root, tmp_path / "out", "v1.0.0-beta.1")

    extra = tmp_path / "extra.zip"
    with zipfile.ZipFile(result["archive"]) as src, zipfile.ZipFile(extra, "w") as dst:
        for info in src.infolist():
            dst.writestr(info, src.read(info.filename))
        dst.writestr("planted.txt", "x")

    report = verify(extra, Path(result["manifest"]))
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "whitelist_extra" for item in report["violations"])


def test_a_duplicate_entry_inside_the_zip_fails(tmp_path):
    from build_release import build
    from verify_release import verify

    root = source_tree(tmp_path)
    result = build(root, tmp_path / "out", "v1.0.0-beta.1")

    duplicate = tmp_path / "duplicate.zip"
    with zipfile.ZipFile(result["archive"]) as src, zipfile.ZipFile(duplicate, "w") as dst:
        for info in src.infolist():
            dst.writestr(info, src.read(info.filename))
        with pytest.warns(UserWarning, match="Duplicate name"):
            dst.writestr("README.md", "# second copy\n")

    report = verify(duplicate, Path(result["manifest"]))
    assert report["verdict"] == "FAIL"
    assert any(item["kind"] == "duplicate_entry" for item in report["violations"])


def test_the_cli_path_produces_the_same_verdict(tmp_path):
    """The command-line entry points must agree with the in-process calls."""
    from build_release import build

    root = source_tree(tmp_path)
    result = build(root, tmp_path / "out", "v1.0.0-beta.1")

    done = subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts" / "verify_release.py"),
         result["archive"], "--manifest", result["manifest"]],
        capture_output=True, text=True,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "verdict=PASS" in done.stdout
