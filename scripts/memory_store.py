"""Learner memory: read-only templates shipped with the package, local copies at runtime.

`memory/templates/` is part of the distribution and must stay blank.
`memory/local/` is created on first use and is git-ignored, so a learner's
memory can never become a tracked file.

Every write is confined to `memory/local/`. The guard rejects a link anywhere in
that chain, so pointing `memory/local` at another directory cannot redirect a
learner's memory outside the project.
"""
from __future__ import annotations

import os
from pathlib import Path

from safe_paths import bounded, is_link

# Fixed whitelist. Anything else that happens to sit in template_dir is ignored:
# the distribution defines which memory files exist, not the directory listing.
TEMPLATE_NAMES = ("PROFILE.md", "ENVIRONMENT.json", "EXPERIENCE.md", "README.md")
# Created only after learner confirmation; not a shipped template.
LOCAL_NAMES = (*TEMPLATE_NAMES, "LEARNING_PREFERENCES.json")


def templates_dir(root: Path) -> Path:
    return Path(root).resolve() / "memory" / "templates"


def local_dir(root: Path) -> Path:
    return Path(root).resolve() / "memory" / "local"


def _assert_no_link_chain(root: Path) -> Path:
    """Refuse if `memory` or `memory/local` is a link. Returns the resolved local dir."""
    base = Path(root).resolve(strict=True)
    memory = base / "memory"
    if is_link(memory):
        raise ValueError("memory/ is a link; refusing to write learner memory")
    if is_link(memory / "local"):
        raise ValueError("memory/local/ is a link; refusing to write learner memory")
    local = bounded(base, memory / "local")
    if local != (base / "memory" / "local").resolve():
        raise ValueError("memory/local/ resolves outside the project")
    return local


def local_path(root: Path, name: str) -> Path:
    """Resolve a learner memory file inside memory/local/, refusing anything else."""
    if not isinstance(name, str) or not name:
        raise ValueError("invalid memory file name")
    if name != Path(name).name or "/" in name or "\\" in name:
        raise ValueError("memory file name must not contain a path")
    if name not in LOCAL_NAMES:
        raise ValueError("unknown memory file")

    local = _assert_no_link_chain(root)
    target = local / name
    if is_link(target):
        raise ValueError("memory file is a link; refusing to write through it")
    if not target.resolve().is_relative_to(local):
        raise ValueError("memory path escapes memory/local/")
    return target


def ensure_local(root: Path) -> dict:
    """Create missing local memory files from templates. Never overwrites an existing file."""
    base = Path(root).resolve(strict=True)
    templates = base / "memory" / "templates"
    if is_link(templates):
        raise ValueError("memory/templates/ is a link; refusing to read templates")
    if not templates.is_dir():
        raise ValueError("memory templates missing")

    local = _assert_no_link_chain(base)
    local.mkdir(parents=True, exist_ok=True)
    # Re-check after creation: a racing writer could have swapped it for a link.
    _assert_no_link_chain(base)

    created, kept = [], []
    for name in TEMPLATE_NAMES:
        destination = local_path(base, name)
        payload = (templates / name).read_bytes()
        try:
            descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            kept.append(name)
            continue
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(payload)
        except BaseException:
            # Do not leave a half-written memory file behind.
            destination.unlink(missing_ok=True)
            raise
        created.append(name)
    return {"created": created, "kept": kept}


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Initialise local learner memory from templates.")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = parser.parse_args()
    result = ensure_local(Path(args.root))
    print(f"created={len(result['created'])} kept={len(result['kept'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
