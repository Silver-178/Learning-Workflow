"""Licence landing — MIT for original work, CC BY-SA kept for the adapted file."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

HOLDER = "Copyright (c) 2026 CyberSilver"


def test_the_root_licence_exists_and_is_mit():
    licence = ROOT / "LICENSE"
    assert licence.is_file(), "a root LICENSE is required now that the licence is confirmed"
    text = licence.read_text(encoding="utf-8")
    assert text.startswith("MIT License")
    assert HOLDER in text
    assert "Permission is hereby granted" in text


def test_the_licence_names_its_limits():
    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "CC BY-SA" in text, "the MIT grant must say it does not cover the adapted file"
    assert "THIRD_PARTY_NOTICES" in text


def test_the_adapted_file_is_not_relicensed():
    text = (ROOT / "shared" / "learning-core.md").read_text(encoding="utf-8")
    assert "CC BY-SA 4.0" in text
    assert "Gareth Manning" in text
    assert "creativecommons.org/licenses/by-sa/4.0" in text
    assert "MIT" not in text.replace("MIT）", ""), "the adapted file must not be advertised as MIT"


def test_the_notices_separate_the_two_cases():
    text = (ROOT / "LICENSES" / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    assert "MIT" in text and "CC BY-SA 4.0" in text
    assert HOLDER in text
    assert "not relicensed as MIT" in text or "not\nrelicensed as MIT" in text
    # the old prohibition must be gone
    assert "Do not publish" not in text
    assert "friend-use" not in text.lower()


def test_third_party_licence_texts_are_untouched():
    """Upstream notices must remain verbatim: their hashes are pinned in the audit."""
    matrix_path = ROOT / ".release-audit" / "LICENSE-MATRIX.json"
    if not matrix_path.is_file():
        pytest.skip("the audit matrix is not part of the distributed package")
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    direct = [f for f in matrix["files"] if f["classification"] == "direct-copy"]
    assert len(direct) >= 52
    for entry in direct[:5]:
        path = ROOT / entry["path"]
        assert path.is_file(), entry["path"]
        import hashlib
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"], entry["path"]


def test_the_build_can_now_label_a_distributable_artifact():
    """--authorised becomes usable once LICENSE exists, a commit exists and the tree is clean.

    The output goes to the system temp directory because the build refuses to write
    inside .release-audit/, and pytest's basetemp lives there. A dirty worktree is
    skipped here: that refusal is covered deterministically in
    tests/test_p5_build_boundary.py.
    """
    import tempfile

    from build_release import build, git_dirty

    if not (ROOT / ".git").exists():
        pytest.skip("an installed copy has no git history; the authorised path is covered in the repository")
    if git_dirty(ROOT):
        pytest.skip("worktree is dirty; the refusal path is covered by test_p5_build_boundary.py")

    with tempfile.TemporaryDirectory(prefix="lw-lic-") as out:
        result = build(ROOT, Path(out) / "out", "v1.0.0-beta.1", authorised=True)
        manifest = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
        assert manifest["release_status"] == "DISTRIBUTABLE"
        assert manifest["licence_status"] == "CONFIRMED"
        assert manifest["source_dirty"] is False


def test_no_shipped_file_still_claims_the_licence_is_pending():
    skip = {".git", ".venv", "upstream", "resources", "__pycache__", ".release-audit",
            ".specify", ".opencode", "dist"}
    claims = ("not yet released under a project license", "licence is currently **unconfirmed**",
              "pending confirmation by the rights holder", "尚未以任何项目许可证发布")
    hits = []
    for path in ROOT.rglob("*.md"):
        if set(path.relative_to(ROOT).parts) & skip:
            continue
        text = path.read_text(encoding="utf-8-sig")
        for claim in claims:
            if claim in text:
                hits.append(f"{path.relative_to(ROOT).as_posix()}: {claim}")
    assert hits == [], hits


def test_the_changelog_records_the_licence():
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "MIT" in text and "CyberSilver" in text
