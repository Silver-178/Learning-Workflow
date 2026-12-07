"""Predictable uninstall.

The plan is validated in full before anything is deleted. Only the local
environment and byte-code caches are ever removable; learning data, learner
memory, tracked source and audit evidence are not removable by construction.

A link anywhere in the removable set refuses the whole plan: removing through a
link would either delete the link's target or hide what is really being touched.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from safe_paths import bounded, is_link, project_root

ENV_DIRS = (".venv", "venv")
CACHE_DIRS = (".pytest_cache", ".mypy_cache", ".ruff_cache")
REMOVABLE_TOP = frozenset(ENV_DIRS + CACHE_DIRS)
NEVER_REMOVE = ("data", "memory", "scripts", "shared", "tests", "adapters",
                "references", "upstream", "resources", "specs", "LICENSES",
                ".release-audit", ".git")
PROTECTED_TOP = frozenset(name.strip(".") for name in NEVER_REMOVE) | {"git"}
# Cache scanning may clean byte-code caches anywhere, except inside the trees
# that hold learner data or audit evidence.
CACHE_SCAN_EXCLUDE = frozenset({"data", "memory", "release-audit", "git"})


def _is_removable_entry(relative: str) -> bool:
    first = relative.split("/")[0]
    return first in REMOVABLE_TOP or relative.endswith("__pycache__")


def _pycache_dirs(root: Path) -> list[Path]:
    """Byte-code caches outside the environment and outside protected content."""
    found = []
    for path in root.rglob("__pycache__"):
        if not path.is_dir() or is_link(path):
            continue
        relative = path.relative_to(root)
        first = relative.parts[0].strip(".")
        if first in REMOVABLE_TOP or first in CACHE_SCAN_EXCLUDE:
            continue
        found.append(path)
    return sorted(found)


def plan_uninstall(root: Path) -> dict:
    """Describe what an uninstall would remove, keep, and refuse."""
    base = project_root(root)
    remove: list[str] = []
    refused: list[dict] = []

    for name in REMOVABLE_TOP:
        candidate = base / name
        if not candidate.exists() and not candidate.is_symlink():
            continue
        if is_link(candidate):
            refused.append({"path": name, "reason": "link or reparse point"})
            continue
        remove.append(name)

    for path in _pycache_dirs(base):
        remove.append(path.relative_to(base).as_posix())

    return {
        "root": str(base),
        "remove": sorted(set(remove)),
        "keep": list(NEVER_REMOVE) + ["all tracked source files"],
        "refused": refused,
    }


def apply_uninstall(root: Path) -> dict:
    """Validate the whole plan, then delete. Failures are reported, never swallowed."""
    plan = plan_uninstall(root)
    if plan["refused"]:
        detail = "; ".join(f"{entry['path']}: {entry['reason']}" for entry in plan["refused"])
        raise ValueError(f"uninstall plan refused, nothing was deleted: {detail}")

    base = Path(plan["root"])
    running = Path(sys.executable).resolve()
    removed: list[str] = []
    failed: list[dict] = []
    for relative in plan["remove"]:
        if not _is_removable_entry(relative):
            raise ValueError(f"refusing to remove a protected path: {relative}")
        target = bounded(base, base / relative)
        if target == base:
            raise ValueError("refusing to remove the project root")
        if target == running or target in running.parents:
            raise ValueError(
                f"refusing to remove {relative}: this interpreter is running from inside it, "
                "which leaves a half-deleted environment; re-run the uninstall with a system Python"
            )
        try:
            shutil.rmtree(target)
        except OSError as exc:
            failed.append({"path": relative, "error": str(exc)})
            continue
        removed.append(relative)

    return {
        "root": plan["root"],
        "removed": removed,
        "failed": failed,
        "skipped": [entry["path"] for entry in plan["refused"]],
        "keep": plan["keep"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Plan or apply a safe uninstall.")
    parser.add_argument("action", choices=["plan", "apply"])
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = parser.parse_args()

    if args.action == "plan":
        plan = plan_uninstall(Path(args.root))
        print("remove:")
        for entry in plan["remove"]:
            print(f"  - {entry}")
        if plan["refused"]:
            print("refused:")
            for entry in plan["refused"]:
                print(f"  ! {entry['path']}: {entry['reason']}")
        print("keep:")
        for entry in plan["keep"]:
            print(f"  + {entry}")
        return 0

    result = apply_uninstall(Path(args.root))
    print(f"removed={len(result['removed'])} failed={len(result['failed'])}")
    for entry in result["removed"]:
        print(f"  - {entry}")
    for entry in result["failed"]:
        print(f"  ! {entry['path']}: {entry['error']}")
    return 2 if result["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
