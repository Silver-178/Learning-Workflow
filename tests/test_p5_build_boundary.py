"""P5.2 — the release build must refuse to produce a formal artifact it cannot justify."""
import json
import os
import subprocess
import sys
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
}


def tree(tmp_path, extra=None):
    root = tmp_path / "src"
    for name, body in {**FIXTURE, **(extra or {})}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return root


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)


def init_repo(root, dirty=False):
    git(root, "init", "-q")
    git(root, "config", "user.email", "fixture" + "@" + "example.invalid")
    git(root, "config", "user.name", "fixture")
    git(root, "add", "-A")
    git(root, "-c", "commit.gpgsign=false", "commit", "-q", "-m", "init")
    if dirty:
        (root / "README.md").write_text("# readme, edited\n", encoding="utf-8")


# --------------------------------------------------------------------------
# --authorised is a construction gate, not a legal one
# --------------------------------------------------------------------------

def test_authorised_refuses_without_a_licence_file(tmp_path):
    from build_release import BuildError, build

    root = tree(tmp_path)
    init_repo(root)
    with pytest.raises(BuildError, match="LICENSE"):
        build(root, tmp_path / "out", "v1.0.0", authorised=True)


def test_authorised_succeeds_once_a_licence_exists(tmp_path):
    from build_release import build

    root = tree(tmp_path, {"LICENSE": "MIT License\n\nPermission is hereby granted...\n"})
    init_repo(root)
    result = build(root, tmp_path / "out", "v1.0.0", authorised=True)
    manifest = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
    assert manifest["release_status"] == "DISTRIBUTABLE"
    assert manifest["licence_status"] == "CONFIRMED"


def test_authorised_refuses_a_dirty_worktree(tmp_path):
    from build_release import BuildError, build

    root = tree(tmp_path, {"LICENSE": "MIT License\n"})
    init_repo(root, dirty=True)
    with pytest.raises(BuildError, match="dirty"):
        build(root, tmp_path / "out", "v1.0.0", authorised=True)


def test_a_preview_build_still_records_that_the_tree_was_dirty(tmp_path):
    from build_release import build

    root = tree(tmp_path)
    init_repo(root, dirty=True)
    result = build(root, tmp_path / "out", "v1.0.0")
    manifest = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
    assert manifest["release_status"] == "PREVIEW_NOT_DISTRIBUTABLE"
    assert manifest["source_dirty"] is True


def test_authorised_refuses_a_non_git_source(tmp_path):
    from build_release import BuildError, build

    root = tree(tmp_path, {"LICENSE": "MIT License\n"})
    with pytest.raises(BuildError, match="git commit"):
        build(root, tmp_path / "out", "v1.0.0", authorised=True)


# --------------------------------------------------------------------------
# version and output path safety
# --------------------------------------------------------------------------

@pytest.mark.parametrize("version", ["../escape", "1.0", "v1.0.0/../../x", "", "v1.0.0 beta"])
def test_unsafe_version_strings_are_refused(tmp_path, version):
    from build_release import BuildError, build

    root = tree(tmp_path)
    with pytest.raises(BuildError):
        build(root, tmp_path / "out", version)


@pytest.mark.parametrize("relative", ["../outside", "data/build", "memory/build", ".release-audit/build"])
def test_output_paths_must_not_escape_or_enter_protected_trees(tmp_path, relative):
    from build_release import BuildError, build

    root = tree(tmp_path)
    with pytest.raises(BuildError):
        build(root, root / relative, "v1.0.0")


def test_output_may_not_be_the_project_root(tmp_path):
    from build_release import BuildError, build

    root = tree(tmp_path)
    with pytest.raises(BuildError, match="project root"):
        build(root, root, "v1.0.0")


# --------------------------------------------------------------------------
# identity file
# --------------------------------------------------------------------------

def test_the_identity_marker_is_checked_for_links_before_it_is_read(tmp_path):
    from build_release import BuildError, build

    root = tree(tmp_path)
    (root / "SKILL.md").unlink()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "SKILL.md").write_text("---\nname: learning-workflow\n---\n", encoding="utf-8")

    made = False
    if sys.platform == "win32":
        result = subprocess.run(["cmd", "/c", "mklink", "/J", str(root / "SKILL.md"), str(outside)],
                                capture_output=True)
        made = result.returncode == 0 and (root / "SKILL.md").exists()
    if not made:
        try:
            os.symlink(outside / "SKILL.md", root / "SKILL.md")
            made = True
        except (OSError, NotImplementedError):
            made = False
    if not made:
        pytest.skip("link creation is not permitted on this host")

    with pytest.raises((BuildError, ValueError)):
        build(root, tmp_path / "out", "v1.0.0")


def test_a_root_without_the_skill_entry_is_refused(tmp_path):
    from build_release import build

    root = tree(tmp_path)
    (root / "SKILL.md").unlink()
    with pytest.raises(ValueError):
        build(root, tmp_path / "out", "v1.0.0")
