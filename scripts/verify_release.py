"""Scan a release artifact without relying on Git.

Three checks live in this project and they are not interchangeable:

* the test suite exercises runtime behaviour;
* the audit tools scan the Git working tree;
* this script scans a *built artifact* — an extracted directory or a ZIP — and
  needs no repository, no ``.git`` and no network.

Release mode requires a manifest with a sha256 per file: a name-only manifest
cannot prove that the bytes are the ones that were reviewed.

Scope limit: this is an artifact hygiene check, not an antivirus engine and not
a sandbox. It inspects names, sizes, types and hashes; it does not execute or
emulate anything.

Usage:
    python scripts/verify_release.py <artifact> --manifest release-manifest.json
    python scripts/verify_release.py <artifact> --explore
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from safe_paths import ScopeError, is_link, project_root  # noqa: E402

REQUIRED_FILES = (
    "SKILL.md",
    "AGENTS.md",
    "README.md",
    "LICENSES/THIRD_PARTY_NOTICES.md",
    "LICENSES/EXERCISM-MIT-LICENSE.txt",
    "LICENSES/EDUCATION-AGENT-SKILLS-CC-BY-SA-4.0.txt",
    "requirements.lock",
    "requirements-dev.lock",
)
FORBIDDEN_TOP = {"data", "quarantine", "audit", ".git", ".venv", "venv", "__pycache__",
                 ".pytest_cache", ".release-audit", ".specify", ".opencode"}
FORBIDDEN_SUFFIXES = {".sqlite3", ".sqlite", ".db", ".env", ".key", ".pem", ".p12", ".pfx"}
TEXT_SUFFIXES = {".md", ".py", ".json", ".ps1", ".sh", ".txt", ".lock"}

DEFAULT_LIMITS = {
    "max_files": 5000,
    "max_file_bytes": 64 * 1024 * 1024,
    "max_total_bytes": 512 * 1024 * 1024,
}

PATTERNS = {
    "absolute_windows_path": re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/](?!\\)"),
    "posix_home_path": re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+"),
    "email_address": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "api_key_shape": re.compile(r"sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}"),
}
PATTERN_ALLOW = {"tests/test_safe_paths.py"}
EMBEDDED_MANIFEST = "release-manifest.json"


def _violation(kind: str, detail: str, path: str = "") -> dict:
    return {"kind": kind, "path": path, "detail": detail}


def _normalised(name: str) -> str:
    raw = name.replace("\\", "/")
    while raw.startswith("./"):
        raw = raw[2:]
    return raw


def _entry_problem(name: str) -> str | None:
    raw = name.replace("\\", "/")
    if raw.startswith("/") or raw.startswith("\\"):
        return "absolute path in archive entry"
    if re.match(r"^[A-Za-z]:", raw):
        return "drive letter in archive entry"
    parts = Path(raw).parts
    if any(part == ".." for part in parts):
        return "path traversal in archive entry"
    if not parts or raw.endswith("/"):
        return None
    return None


def scan_zip(path: Path, limits: dict) -> tuple[list[dict], list[dict]]:
    """Validate archive metadata before anything is read or extracted."""
    problems: list[dict] = []
    entries: list[dict] = []
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        if len(infos) > limits["max_files"]:
            problems.append(_violation("limit_files", f"more than {limits['max_files']} entries"))
        seen: dict[str, str] = {}
        folded: dict[str, str] = {}
        total = 0
        for info in infos:
            name = info.filename
            if info.is_dir():
                continue
            problem = _entry_problem(name)
            if problem:
                problems.append(_violation("archive_entry", problem, name))
                continue
            key = _normalised(name)
            if key in seen:
                problems.append(_violation("duplicate_entry", "same entry appears twice", name))
                continue
            seen[key] = name
            low = key.lower()
            if low in folded and folded[low] != key:
                problems.append(_violation("case_collision", "entries differ only by case", name))
            folded.setdefault(low, key)

            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                problems.append(_violation("link", "symlink entry in archive", name))
                continue
            if mode not in (0, 0o100000):
                problems.append(_violation("file_type", "not a regular file entry", name))
                continue

            total += info.file_size
            if info.file_size > limits["max_file_bytes"]:
                problems.append(_violation("limit_size", "single entry too large", name))
            entries.append({"name": key, "size": info.file_size})
        if total > limits["max_total_bytes"]:
            problems.append(_violation("limit_total", f"uncompressed total exceeds {limits['max_total_bytes']} bytes"))
    return problems, entries


def scan_directory(root: Path) -> tuple[list[dict], list[str]]:
    problems: list[dict] = []
    files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        current = Path(dirpath)
        for name in list(dirnames):
            candidate = current / name
            relative = candidate.relative_to(root).as_posix()
            if is_link(candidate):
                problems.append(_violation("link", "directory link in artifact", relative))
                dirnames.remove(name)
                continue
            if name in FORBIDDEN_TOP or relative == "memory/local":
                problems.append(_violation("forbidden_path", "runtime data or memory in artifact", relative))
                dirnames.remove(name)
        for name in filenames:
            candidate = current / name
            relative = candidate.relative_to(root).as_posix()
            if is_link(candidate):
                problems.append(_violation("link", "file link in artifact", relative))
                continue
            files.append(relative)
    return problems, sorted(files)


def structural_checks(files: list[str]) -> list[dict]:
    problems: list[dict] = []
    present = set(files)
    for required in REQUIRED_FILES:
        if required not in present:
            problems.append(_violation("missing_file", "required release file is absent", required))
    skill_entries = [name for name in files if name == "SKILL.md" or name.endswith("/SKILL.md")]
    if skill_entries != ["SKILL.md"]:
        problems.append(_violation("skill_entry", f"expected exactly one root SKILL.md, found {skill_entries}", "SKILL.md"))
    for name in files:
        parts = name.split("/")
        joined = "/".join(parts[:2]) if len(parts) > 1 else parts[0]
        if parts[0] in FORBIDDEN_TOP or joined in FORBIDDEN_TOP or name in FORBIDDEN_TOP:
            problems.append(_violation("forbidden_path", "runtime data or memory in artifact", name))
        if Path(name).suffix.lower() in FORBIDDEN_SUFFIXES:
            problems.append(_violation("forbidden_file", "database or secret file in artifact", name))
    return problems


def content_checks(root: Path, files: list[str]) -> list[dict]:
    problems: list[dict] = []
    for name in files:
        if Path(name).suffix.lower() not in TEXT_SUFFIXES or name in PATTERN_ALLOW:
            continue
        try:
            text = (root / name).read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            problems.append(_violation("unreadable_text", "expected UTF-8 text could not be decoded", name))
            continue
        except OSError as exc:
            problems.append(_violation("unreadable_file", f"file could not be read: {exc.__class__.__name__}", name))
            continue
        for label, pattern in PATTERNS.items():
            if pattern.search(text):
                problems.append(_violation(label, "personal or credential-shaped text", name))
    return problems


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(path: Path) -> tuple[dict[str, dict], list[dict]]:
    """Parse the canonical manifest: {path: {"sha256": ..., "size": ...}}.

    A bare {path: "sha256"} map is still read, but it is reported: the canonical
    contract carries the size as well, and release mode must not silently accept
    a shape the builder never produces.
    """
    problems: list[dict] = []
    data = json.loads(path.read_text(encoding="utf-8"))
    files = data.get("files")
    if isinstance(files, list):
        problems.append(_violation(
            "manifest_without_hashes",
            "release mode needs a sha256 per file; a name-only list cannot prove content",
            path.name,
        ))
        return {}, problems
    if not isinstance(files, dict) or not files:
        problems.append(_violation("manifest_invalid", "manifest lists no files", path.name))
        return {}, problems

    result: dict[str, dict] = {}
    legacy = False
    for name, entry in files.items():
        if isinstance(entry, dict):
            digest = entry.get("sha256")
            size = entry.get("size")
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest.lower()):
                problems.append(_violation("manifest_digest", "entry does not carry a sha256", name))
                continue
            if not isinstance(size, int) or size < 0:
                problems.append(_violation("manifest_size", "entry does not carry a size", name))
                continue
            result[_normalised(name)] = {"sha256": digest.lower(), "size": size}
        elif isinstance(entry, str) and re.fullmatch(r"[0-9a-f]{64}", entry.lower()):
            legacy = True
            result[_normalised(name)] = {"sha256": entry.lower(), "size": None}
        else:
            problems.append(_violation("manifest_digest", "entry does not carry a sha256", name))

    if legacy:
        problems.append(_violation(
            "manifest_legacy_shape",
            "a bare digest map is not the canonical manifest; rebuild with scripts/build_release.py",
            path.name,
        ))
    return result, problems


def manifest_checks(root: Path, files: list[str], expected: dict[str, dict]) -> list[dict]:
    problems: list[dict] = []
    # The archive carries a copy of this manifest. It cannot list itself, so it
    # is exempt from the whitelist comparison and checked by bytes instead.
    actual = {name for name in files if name != EMBEDDED_MANIFEST}
    for name in sorted(set(expected) - actual):
        problems.append(_violation("whitelist_missing", "listed in the manifest, absent from the artifact", name))
    for name in sorted(actual - set(expected)):
        problems.append(_violation("whitelist_extra", "present in the artifact, absent from the manifest", name))
    for name in sorted(actual & set(expected)):
        entry = expected[name]
        path = root / name
        if _sha256(path) != entry["sha256"]:
            problems.append(_violation("content_mismatch", "file content differs from the manifest digest", name))
            continue
        if entry["size"] is not None and path.stat().st_size != entry["size"]:
            problems.append(_violation("size_mismatch", "file size differs from the manifest", name))
    return problems


def _licence_state(files: list[str]) -> dict:
    present = all(name in set(files) for name in (
        "LICENSES/THIRD_PARTY_NOTICES.md",
        "LICENSES/EXERCISM-MIT-LICENSE.txt",
        "LICENSES/EDUCATION-AGENT-SKILLS-CC-BY-SA-4.0.txt",
    ))
    return {
        "presence": "PASS" if present else "FAIL",
        "validity": "NOT_VERIFIABLE",
        "validity_reason": "licence presence is checked here; whether the project may be distributed "
                           "depends on the rights holder and is not decidable by this scanner",
    }


def _report(target: Path, files: list[str], problems: list[dict], mode: str, manifest_state: str) -> dict:
    return {
        "schema": "learning-workflow/release-artifact-scan@2",
        "target": target.name,
        "mode": mode,
        "git_used": False,
        "files": len(files),
        "manifest": manifest_state,
        "licence": _licence_state(files),
        "violation_count": len(problems),
        "violations": problems,
        "verdict": "PASS" if not problems else "FAIL",
    }


def verify(target: Path, manifest: Path | None = None, *, mode: str = "release", limits: dict | None = None) -> dict:
    limits = {**DEFAULT_LIMITS, **(limits or {})}
    problems: list[dict] = []
    expected: dict[str, dict] = {}
    manifest_state = "not_provided"
    external_manifest_bytes = b""

    if manifest is not None:
        external_manifest_bytes = manifest.read_bytes()
        expected, manifest_problems = load_manifest(manifest)
        problems.extend(manifest_problems)
        manifest_state = "checked" if not manifest_problems else "invalid"
    if mode == "release" and not expected:
        problems.append(_violation(
            "manifest_required",
            "release mode refuses to pass without a manifest carrying a sha256 per file",
            manifest.name if manifest else "manifest.json",
        ))

    if target.is_file() and target.suffix.lower() == ".zip":
        zip_problems, _ = scan_zip(target, limits)
        problems.extend(zip_problems)
        if zip_problems:
            # Metadata failed: never extract.
            return _report(target, [], problems, mode, manifest_state)
        with tempfile.TemporaryDirectory() as temp:
            with zipfile.ZipFile(target) as archive:
                for info in archive.infolist():
                    if info.is_dir():
                        continue
                    destination = Path(temp) / _normalised(info.filename)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(archive.read(info))
            root = project_root(Path(temp))
            return _verify_tree(root, problems, expected, mode, manifest_state, external_manifest_bytes)
    elif target.is_dir():
        root = project_root(target)
        return _verify_tree(root, problems, expected, mode, manifest_state, external_manifest_bytes)
    raise SystemExit("artifact must be a directory or a .zip file")


def _verify_tree(root: Path, problems: list[dict], expected: dict[str, dict],
                 mode: str, manifest_state: str, external_manifest_bytes: bytes) -> dict:
    problems.extend(scan_directory(root)[0])
    _, files = scan_directory(root)
    problems.extend(structural_checks(files))
    problems.extend(content_checks(root, files))
    embedded = root / EMBEDDED_MANIFEST
    if embedded.is_file():
        if not expected:
            problems.append(_violation("embedded_manifest", "archive embeds a manifest but none was supplied", EMBEDDED_MANIFEST))
        elif embedded.read_bytes() != external_manifest_bytes:
            problems.append(_violation("embedded_manifest", "embedded manifest differs from the supplied one", EMBEDDED_MANIFEST))
    if expected:
        problems.extend(manifest_checks(root, files, expected))
        manifest_state = "checked" if not any(
            item["kind"].startswith(("whitelist", "content", "manifest")) for item in problems
        ) else "failed"
    return _report(root, files, problems, mode, manifest_state)


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan a release artifact without Git.")
    parser.add_argument("target")
    parser.add_argument("--manifest", default=None)
    parser.add_argument("--explore", action="store_true",
                        help="exploratory mode: a manifest is optional and hashes are not required")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    try:
        target = Path(args.target)
        if not target.is_absolute():
            target = (Path.cwd() / target).absolute()
        report = verify(
            target,
            Path(args.manifest) if args.manifest else None,
            mode="explore" if args.explore else "release",
        )
    except ScopeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"artifact={report['target']} mode={report['mode']} files={report['files']} "
              f"manifest={report['manifest']} violations={report['violation_count']} verdict={report['verdict']}")
        for item in report["violations"]:
            print(f"  ! {item['kind']}: {item['path']} ({item['detail']})")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
