"""One auditable path-scope guard.

Every filesystem entry point in this project resolves paths through this module
instead of hand-rolling ``is_relative_to`` checks. The rule is simple: a scope
root must be an absolute, existing directory that is not a filesystem root, not
the user's home or one of its ancestors, not a link, and (for project roots) it
must carry the expected marker.

INC-001 context: a diagnostic command used ``pathlib.Path('\\.')``, which on
Windows is a rooted-but-relative path that resolves to the current drive root.
The guard refuses that input before any directory enumeration happens.
"""
from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

DEFAULT_MARKERS: tuple[str, ...] = ("scripts",)
PROJECT_SKILL_NAME = "learning-workflow"
PROJECT_GUARD_MODULE = ("scripts", "safe_paths.py")
_WINDOWS = os.name == "nt"
_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
# macOS exposes these stable BSD paths through system-managed symlink aliases.
# Only the exact aliases and exact canonical targets are trusted; arbitrary
# symlinked ancestors remain refused.
_MACOS_SYSTEM_ALIASES = {
    Path("/tmp"): Path("/private/tmp"),
    Path("/var"): Path("/private/var"),
}




class ScopeError(ValueError):
    """Raised when a path must not be used as a scope root."""


def is_link(path: Path) -> bool:
    """True for a symlink or a Windows reparse point (junction included)."""
    try:
        info = Path(path).lstat()
    except OSError:
        return False
    if stat.S_ISLNK(info.st_mode):
        return True
    return bool(getattr(info, "st_file_attributes", 0) & _REPARSE_POINT)


def _is_trusted_macos_system_alias(path: Path) -> bool:
    """Recognise only Apple's stable /tmp and /var aliases to /private."""
    if sys.platform != "darwin":
        return False
    expected = _MACOS_SYSTEM_ALIASES.get(path)
    if expected is None:
        return False
    try:
        return path.is_symlink() and path.resolve(strict=True) == expected
    except OSError:
        return False


def _assert_unlinked_ancestry(path: Path) -> None:
    """Refuse a root reached through an untrusted link.

    This runs on the *unresolved* path: resolve() would follow a junction and
    hide exactly the redirection we are trying to catch. macOS's exact,
    system-managed /tmp and /var aliases are accepted only when their targets
    match the canonical /private paths above.
    """
    for candidate in [path, *path.parents]:
        if candidate == candidate.parent:
            break
        if is_link(candidate) and not _is_trusted_macos_system_alias(candidate):
            raise ScopeError(f"scope root is reached through a link: {candidate}")


def _text(raw) -> str:
    if isinstance(raw, Path):
        return str(raw).strip()
    if isinstance(raw, str):
        return raw.strip()
    raise ScopeError("scope root must be a path or a string")


def scope_root(raw, *, markers: tuple[str, ...] = DEFAULT_MARKERS) -> Path:
    """Validate and return an absolute scope root. Raises ScopeError on refusal."""
    text = _text(raw)
    if not text:
        raise ScopeError("empty scope root refused")

    path = Path(text)
    if _WINDOWS and path.anchor.startswith("\\\\"):
        raise ScopeError(f"UNC scope root refused: {text!r}")
    if not path.is_absolute():
        raise ScopeError(f"relative scope root refused: {text!r}")
    if is_link(path):
        raise ScopeError(f"scope root is a link: {text!r}")
    _assert_unlinked_ancestry(path)

    try:
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise ScopeError(f"scope root is not reachable: {text!r} ({exc.__class__.__name__})") from exc

    if not resolved.is_dir():
        raise ScopeError(f"scope root is not a directory: {text!r}")

    anchor = Path(resolved.anchor)
    if resolved == anchor or len(resolved.parts) <= len(anchor.parts):
        raise ScopeError(f"filesystem root refused: {text!r}")

    home = Path.home().resolve()
    if resolved == home:
        raise ScopeError("user home refused as a scope root")
    if resolved in home.parents:
        raise ScopeError("an ancestor of the user home refused as a scope root")

    for marker in markers:
        if not (resolved / marker).exists():
            raise ScopeError(f"scope root is missing the {marker!r} marker: {text!r}")
    return resolved


def project_root(raw, *, name: str = PROJECT_SKILL_NAME) -> Path:
    """Validate a root as *this* project, not merely a directory with a scripts folder.

    Identity is the SKILL.md entry name plus the presence of the guard module, so
    a random folder that happens to contain ``scripts/`` cannot be scanned as if
    it were this project.
    """
    base = scope_root(raw)
    skill = base / "SKILL.md"
    if not skill.is_file():
        raise ScopeError("scope root has no SKILL.md entry point")
    head = skill.read_text(encoding="utf-8-sig", errors="replace")[:600]
    if f"name: {name}" not in head:
        raise ScopeError(f"scope root is not the {name!r} project")
    guard = base / Path(*PROJECT_GUARD_MODULE)
    if not guard.is_file():
        raise ScopeError("scope root is missing the path guard module")
    return base


def resolve_root_argument(raw, *, validate=project_root) -> Path:
    """Turn an explicit command-line argument into a validated absolute root.

    A relative argument is resolved against the process working directory, which
    is the caller's stated intent, and the result still goes through the identity
    check. This is the only place a relative path is accepted.
    """
    text = _text(raw)
    path = Path(text)
    if not path.is_absolute():
        path = (Path.cwd() / path).absolute()
    return validate(path)


def bounded(root: Path, path: Path, *, must_exist: bool = False) -> Path:
    """Resolve ``path`` inside ``root``, refusing escapes and links.

    A relative ``path`` is interpreted against ``root``, never against the
    process working directory.
    """
    root = Path(root).resolve(strict=True)
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    if _WINDOWS and candidate.anchor.startswith("\\\\"):
        raise ValueError("UNC path refused")

    try:
        relative = candidate.relative_to(root)
    except ValueError:
        raise ValueError("outside project data") from None

    current = root
    for part in relative.parts:
        current = current / part
        if current.exists() or current.is_symlink():
            if is_link(current):
                raise ValueError("link or reparse point")

    resolved = candidate.resolve()
    if resolved != root and not resolved.is_relative_to(root):
        raise ValueError("outside project data")
    if must_exist and not resolved.exists():
        raise ValueError("path does not exist")
    return resolved


def walk_guarded(root: Path, *, skip=frozenset(), markers: tuple[str, ...] = ()):
    """Yield ``(relative_posix_path, absolute_path)`` for files, never following links."""
    base = scope_root(root, markers=markers)
    skip = frozenset(skip)
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        current = Path(dirpath)
        dirnames[:] = sorted(
            name for name in dirnames
            if name not in skip and not is_link(current / name)
        )
        for name in sorted(filenames):
            candidate = current / name
            if is_link(candidate):
                continue
            yield candidate.relative_to(base).as_posix(), candidate
