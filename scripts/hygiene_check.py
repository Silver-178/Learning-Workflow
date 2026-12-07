"""Generic repository hygiene scan that is safe to ship and safe to fail.

This is the public entry point used by CI. It contains no private marker, no
personal path and no audit history: anything specific to one machine or one
learner belongs in the (non-distributed) audit workspace, not here.

Exit codes: 0 clean, 1 findings, 2 usage error.

Usage:
    python scripts/hygiene_check.py [root] [--json]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from safe_paths import ScopeError, is_link, scope_root  # noqa: E402

SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache",
             ".ruff_cache", ".release-audit", ".specify", ".opencode", "data",
             "quarantine", "audit", "dist", "node_modules"}
TEXT_SUFFIXES = {".md", ".py", ".json", ".yml", ".yaml", ".ps1", ".sh", ".txt", ".lock", ".toml"}
FORBIDDEN_SUFFIXES = {".sqlite3", ".sqlite", ".db", ".env", ".key", ".pem", ".p12", ".pfx"}
FORBIDDEN_TOP = {"data", "quarantine", "audit"}

PATTERNS = {
    "absolute_windows_path": re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/](?!\\)"),
    "posix_home_path": re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+"),
    "email_address": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "api_key_shape": re.compile(r"sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}"),
}
# Files that document the strings they must reject.
ALLOW = {"tests/test_safe_paths.py", "tests/test_p2r_release.py", "tests/test_hygiene_check.py"}


def _violation(kind: str, path: str, detail: str) -> dict:
    return {"kind": kind, "path": path, "detail": detail}


def scan(root: Path) -> dict:
    base = scope_root(root, markers=())
    findings: list[dict] = []
    scanned = 0
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        current = Path(dirpath)
        for name in list(dirnames):
            candidate = current / name
            relative = candidate.relative_to(base).as_posix()
            if is_link(candidate):
                findings.append(_violation("link", relative, "directory link in the tree"))
                dirnames.remove(name)
                continue
            if name in SKIP_DIRS or relative == "memory/local":
                # Runtime state is not this scanner's business: the artifact
                # verifier decides what may ship. Skipping keeps a used
                # installation clean instead of failing a re-install.
                dirnames.remove(name)
        for name in filenames:
            candidate = current / name
            relative = candidate.relative_to(base).as_posix()
            if is_link(candidate):
                findings.append(_violation("link", relative, "file link in the tree"))
                continue
            if candidate.suffix.lower() in FORBIDDEN_SUFFIXES:
                findings.append(_violation("forbidden_file", relative, "database or secret file"))
            if candidate.suffix.lower() not in TEXT_SUFFIXES or relative in ALLOW:
                continue
            scanned += 1
            try:
                text = candidate.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError:
                findings.append(_violation("unreadable_text", relative, "expected UTF-8 text could not be decoded"))
                continue
            except OSError as exc:
                findings.append(_violation("unreadable_file", relative, f"could not be read: {exc.__class__.__name__}"))
                continue
            for kind, pattern in PATTERNS.items():
                if pattern.search(text):
                    findings.append(_violation(kind, relative, "personal or credential-shaped text"))
    return {
        "schema": "learning-workflow/hygiene@1",
        "root": base.name,
        "files_scanned": scanned,
        "finding_count": len(findings),
        "findings": findings,
        "verdict": "PASS" if not findings else "FAIL",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan a tree for personal or credential-shaped content.")
    parser.add_argument("root", nargs="?", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    target = Path(args.root)
    if not target.is_absolute():
        target = (Path.cwd() / target).absolute()
    try:
        report = scan(target)
    except ScopeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"files={report['files_scanned']} findings={report['finding_count']} verdict={report['verdict']}")
        for item in report["findings"]:
            print(f"  ! {item['kind']}: {item['path']} ({item['detail']})")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
