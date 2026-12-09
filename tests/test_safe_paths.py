"""P2.0 — one path-scope guard, and the INC-001 input must be refused before any traversal."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

# The exact inputs that must never be treated as a scan root. `Path('\\.')` is the
# INC-001 input: on Windows it is a rooted-but-relative path that resolves to the
# current drive root. Drive literals are assembled at runtime so this fixture does
# not itself put an absolute path into the shipped tree.
_DRIVE_SLASH = "D" + ":/"
_DRIVE_BACKSLASH = "D" + ":\\"
_USERS = "C" + ":/Users"
DANGEROUS_ROOTS = [
    "\\.",          # INC-001
    "\\",
    "\\\\",
    ".",
    "..",
    "",
    _DRIVE_SLASH,
    _DRIVE_BACKSLASH,
    _USERS,
    str(Path.home()),
]


@pytest.mark.parametrize("raw", DANGEROUS_ROOTS)
def test_scope_root_refuses_dangerous_roots(raw):
    from safe_paths import ScopeError, scope_root

    with pytest.raises(ScopeError):
        scope_root(raw)


@pytest.mark.parametrize("raw", DANGEROUS_ROOTS)
def test_refusing_a_root_performs_no_traversal(raw, monkeypatch):
    """A refusal must happen before any directory enumeration."""
    from safe_paths import ScopeError, scope_root, walk_guarded

    def explode(*args, **kwargs):
        raise AssertionError("traversal happened before the scope check")

    monkeypatch.setattr(Path, "rglob", explode)
    monkeypatch.setattr(Path, "iterdir", explode)
    monkeypatch.setattr(os, "scandir", explode)

    with pytest.raises(ScopeError):
        scope_root(raw)
    with pytest.raises(ScopeError):
        list(walk_guarded(raw))


def test_scope_root_accepts_the_real_project_root():
    from safe_paths import scope_root

    assert scope_root(ROOT) == ROOT.resolve()
    assert scope_root(str(ROOT)) == ROOT.resolve()


def test_scope_root_accepts_only_the_canonical_macos_temp_alias(monkeypatch, tmp_path):
    import safe_paths
    from types import SimpleNamespace
    from safe_paths import ScopeError, scope_root

    # Do not mutate the process-wide sys module during this simulated Darwin test.
    monkeypatch.setattr(safe_paths, "sys", SimpleNamespace(platform="darwin"))
    canonical = tmp_path / "private" / "var"
    project = canonical / "project"
    (project / "scripts").mkdir(parents=True)
    alias = tmp_path / "var"
    try:
        alias.symlink_to(canonical, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")

    monkeypatch.setattr(safe_paths, "_MACOS_SYSTEM_ALIASES", {alias: canonical})
    assert scope_root(alias / "project") == project.resolve()

    outside = tmp_path / "outside"
    (outside / "project" / "scripts").mkdir(parents=True)
    untrusted = tmp_path / "untrusted"
    untrusted.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ScopeError, match="reached through a link"):
        scope_root(untrusted / "project")

    wrong_target = tmp_path / "wrong-target"
    (wrong_target / "project" / "scripts").mkdir(parents=True)
    wrong_alias = tmp_path / "wrong-var"
    wrong_alias.symlink_to(wrong_target, target_is_directory=True)
    monkeypatch.setattr(
        safe_paths, "_MACOS_SYSTEM_ALIASES",
        {alias: canonical, wrong_alias: canonical},
    )
    with pytest.raises(ScopeError, match="reached through a link"):
        scope_root(wrong_alias / "project")


def test_scope_root_requires_a_marker_by_default(tmp_path):
    from safe_paths import ScopeError, scope_root

    with pytest.raises(ScopeError):
        scope_root(tmp_path)

    (tmp_path / "scripts").mkdir()
    assert scope_root(tmp_path) == tmp_path.resolve()


def test_scope_root_refuses_a_missing_directory(tmp_path):
    from safe_paths import ScopeError, scope_root

    with pytest.raises(ScopeError):
        scope_root(tmp_path / "does-not-exist", markers=())


def test_bounded_refuses_traversal_and_outside_paths(tmp_path):
    from safe_paths import bounded

    root = tmp_path / "project"
    root.mkdir()

    with pytest.raises(ValueError):
        bounded(root, root / ".." / "elsewhere")
    with pytest.raises(ValueError):
        bounded(root, Path("C" + ":/Windows") if os.name == "nt" else Path("/etc"))


def test_bounded_is_independent_of_the_process_cwd(tmp_path, monkeypatch):
    from safe_paths import bounded

    root = tmp_path / "project"
    (root / "data").mkdir(parents=True)
    (root / "data" / "x.txt").write_text("x", encoding="utf-8")

    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    resolved = bounded(root, Path("data/x.txt"))
    assert resolved == (root / "data" / "x.txt").resolve()


def test_bounded_honours_must_exist(tmp_path):
    from safe_paths import bounded

    root = tmp_path / "project"
    root.mkdir()

    with pytest.raises(ValueError):
        bounded(root, root / "missing.txt", must_exist=True)
    assert bounded(root, root / "missing.txt") == (root / "missing.txt").resolve()


def _make_link(target: Path, link: Path) -> bool:
    try:
        os.symlink(target, link, target_is_directory=target.is_dir())
        return True
    except (OSError, NotImplementedError):
        return False


def test_bounded_refuses_a_symlinked_component(tmp_path):
    from safe_paths import bounded

    root = tmp_path / "project"
    (root / "data").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("s", encoding="utf-8")

    link = root / "data" / "link"
    if not _make_link(outside, link):
        pytest.skip("symlink creation is not permitted on this host")

    with pytest.raises(ValueError):
        bounded(root, link / "secret.txt")


def test_walk_guarded_does_not_descend_into_links(tmp_path):
    from safe_paths import walk_guarded

    root = tmp_path / "project"
    (root / "keep").mkdir(parents=True)
    (root / "keep" / "a.txt").write_text("a", encoding="utf-8")
    (root / "skipme").mkdir()
    (root / "skipme" / "b.txt").write_text("b", encoding="utf-8")

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "c.txt").write_text("c", encoding="utf-8")
    if _make_link(outside, root / "link"):
        names = {rel for rel, _ in walk_guarded(root)}
        assert not any(name.startswith("link") for name in names)

    names = {rel for rel, _ in walk_guarded(root, skip=frozenset({"skipme"}))}
    assert "keep/a.txt" in names
    assert not any(name.startswith("skipme") for name in names)


def _make_junction(target: Path, link: Path) -> bool:
    """Windows directory junction — needs no elevation, unlike a symlink."""
    if os.name != "nt":
        return False
    import subprocess

    result = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True,
    )
    return result.returncode == 0 and link.exists()


def test_is_link_detects_a_junction(tmp_path):
    from safe_paths import is_link

    target = tmp_path / "target"
    target.mkdir()
    junction = tmp_path / "junction"
    if not _make_junction(target, junction):
        pytest.skip("junction creation is not permitted on this host")

    assert is_link(junction) is True
    assert is_link(target) is False


def test_bounded_refuses_a_junction_component(tmp_path):
    from safe_paths import bounded

    root = tmp_path / "project"
    (root / "data").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("s", encoding="utf-8")

    junction = root / "data" / "jct"
    if not _make_junction(outside, junction):
        pytest.skip("junction creation is not permitted on this host")

    # The path itself still looks inside the project, which is exactly why a
    # lexical check is not enough.
    with pytest.raises(ValueError):
        bounded(root, junction / "secret.txt")


def test_walk_guarded_does_not_cross_a_junction(tmp_path):
    from safe_paths import walk_guarded

    root = tmp_path / "project"
    (root / "keep").mkdir(parents=True)
    (root / "keep" / "a.txt").write_text("a", encoding="utf-8")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("s", encoding="utf-8")
    if not _make_junction(outside, root / "jct"):
        pytest.skip("junction creation is not permitted on this host")

    names = {rel for rel, _ in walk_guarded(root)}
    assert not any(name.startswith("jct") for name in names)


def test_walk_guarded_refuses_a_link_at_the_root(tmp_path):
    from safe_paths import ScopeError, walk_guarded

    real = tmp_path / "real"
    real.mkdir()
    (real / "scripts").mkdir()
    link = tmp_path / "linked"
    if not _make_link(real, link):
        pytest.skip("symlink creation is not permitted on this host")

    with pytest.raises(ScopeError):
        list(walk_guarded(link))
