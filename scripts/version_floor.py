"""Single source of truth for the supported Python range.

Installers and the environment doctor import this module instead of each
carrying their own copy of the check, so the floor can never drift from the
locked dependency requirements again (`numpy==2.5.5` needs >=3.12).
"""
from __future__ import annotations

import sys

MIN = (3, 12)
MAX_EXCLUSIVE = (3, 14)
REQUIRED = "Python 3.12 or 3.13"


def check(version_info=None) -> str:
    """Return the detected version string, or raise ValueError when unsupported."""
    if version_info is None:
        version_info = sys.version_info
    parts = tuple(int(part) for part in tuple(version_info)[:3])
    if not (MIN <= parts[:2] < MAX_EXCLUSIVE):
        raise ValueError(f"{REQUIRED} required; found {'.'.join(str(p) for p in parts)}")
    return ".".join(str(p) for p in parts)


def main() -> int:
    try:
        found = check()
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(found)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
