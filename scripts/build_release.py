"""Build a reproducible release artifact from an explicitly approved source tree.

The build is deterministic: the manifest carries no timestamps, entries are
sorted, and every zip entry gets a fixed timestamp, so two builds from the same
commit produce byte-identical output.

Licence status gates the label. Until the rights holder confirms a licence the
build is stamped PREVIEW_NOT_DISTRIBUTABLE, and `--authorised` is the only way
to change that label.

Usage:
    python scripts/build_release.py --version v1.0.0-beta.1 [--out dist] [--authorised]
    python scripts/build_release.py --check <zip> --manifest <manifest.json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from safe_paths import is_link, project_root  # noqa: E402

EXCLUDED_TOP = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache",
                ".ruff_cache", "data", "quarantine", "audit", ".release-audit",
                ".specify", ".opencode", "dist", "node_modules"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".sqlite3", ".db", ".log"}
RESERVED_NAMES = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
                  *(f"lpt{i}" for i in range(1, 10))}
MAX_PATH = 1024
MAX_NAME = 255
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)
COMPRESS_LEVEL = 9
SAFE_VERSION = re.compile(r"^v?\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?$")
PROTECTED_OUTPUT = ("data", "memory", ".release-audit", ".git")


class BuildError(ValueError):
    """The tree cannot be built into a release artifact."""


def validate_version(version: str) -> str:
    if not isinstance(version, str) or not SAFE_VERSION.fullmatch(version):
        raise BuildError(f"unsafe version string: {version!r}")
    return version


def validate_out(root: Path, out: Path) -> Path:
    if any(part == ".." for part in Path(out).parts):
        raise BuildError(f"output path escapes: {out}")
    resolved = Path(out).resolve()
    if resolved == root:
        raise BuildError("output must not be the project root")
    for name in PROTECTED_OUTPUT:
        protected = (root / name).resolve()
        if resolved == protected or protected in resolved.parents:
            raise BuildError(f"output must not be inside {name}/: {out}")
    return resolved


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_head(root: Path) -> str | None:
    if not (root / ".git").exists():
        return None
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root,
                            capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def git_dirty(root: Path) -> bool:
    if not (root / ".git").exists():
        return False
    result = subprocess.run(["git", "status", "--porcelain"], cwd=root,
                            capture_output=True, text=True)
    return bool(result.stdout.strip())


def collect(root: Path) -> list[str]:
    """Relative POSIX paths of the files that belong in the artifact."""
    if (root / ".git").exists():
        result = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True)
        if result.returncode != 0:
            raise BuildError("git ls-files failed; pass a clean checkout")
        names = [n for n in result.stdout.decode("utf-8").split("\0") if n]
    else:
        names = []
        for path in sorted(root.rglob("*")):
            relative = path.relative_to(root).as_posix()
            if is_link(path):
                raise BuildError(f"link in the source tree: {relative}")
            if path.is_file():
                names.append(relative)

    selected = []
    for name in names:
        parts = name.split("/")
        if parts[0] in EXCLUDED_TOP:
            continue
        if any(part in EXCLUDED_TOP for part in parts[:-1]):
            continue
        if name.startswith("memory/local/"):
            continue
        if Path(name).suffix.lower() in EXCLUDED_SUFFIXES:
            continue
        selected.append(name)
    return sorted(selected)


def validate_names(files: list[str]) -> list[str]:
    """Reject names that cannot survive a Windows or macOS extraction."""
    problems: list[str] = []
    seen_lower: dict[str, str] = {}
    files_set = set(files)
    for name in files:
        parts = name.split("/")
        if len(name) > MAX_PATH:
            problems.append(f"path too long ({len(name)}): {name}")
        for part in parts:
            if len(part) > MAX_NAME:
                problems.append(f"component too long: {name}")
            stem = part.split(".")[0].lower()
            if stem in RESERVED_NAMES:
                problems.append(f"reserved device name: {name}")
            if part != part.strip() or part.endswith("."):
                problems.append(f"trailing space or dot: {name}")
            if any(ch in part for ch in '<>:"|?*'):
                problems.append(f"illegal character in name: {name}")
        low = name.lower()
        if low in seen_lower and seen_lower[low] != name:
            problems.append(f"case collision: {name} vs {seen_lower[low]}")
        seen_lower.setdefault(low, name)
        # a file that is also used as a directory prefix
        for index in range(1, len(parts)):
            prefix = "/".join(parts[:index])
            if prefix in files_set:
                problems.append(f"file and directory share the name: {prefix}")
    return sorted(set(problems))


def build(root: Path, out: Path, version: str, *, authorised: bool = False) -> dict:
    root = project_root(root)
    version = validate_version(version)
    out = validate_out(root, out)

    if authorised:
        licence = root / "LICENSE"
        if not licence.is_file():
            raise BuildError("--authorised requires a root LICENSE file; none exists")
        if not licence.read_text(encoding="utf-8-sig", errors="replace").strip():
            raise BuildError("--authorised requires a non-empty LICENSE file")
        if git_head(root) is None:
            raise BuildError("--authorised requires a git commit as the source of record")
        if git_dirty(root):
            raise BuildError("--authorised refuses a dirty worktree; commit or stash first")
    marker = root / "SKILL.md"
    if is_link(marker):
        raise BuildError("the identity marker is a link; refusing to build")

    files = collect(root)
    problems = validate_names(files)
    if problems:
        raise BuildError("refusing to build: " + "; ".join(problems))

    payload: dict[str, dict] = {}
    blobs: dict[str, bytes] = {}
    for name in files:
        path = root / name
        if is_link(path):
            raise BuildError(f"link in the source tree: {name}")
        data = path.read_bytes()
        blobs[name] = data
        payload[name] = {"sha256": sha256_bytes(data), "size": len(data)}

    manifest = {
        "schema": "learning-workflow/release-manifest@1",
        "version": version,
        "source_commit": git_head(root),
        "source_dirty": git_dirty(root),
        "release_status": "DISTRIBUTABLE" if authorised else "PREVIEW_NOT_DISTRIBUTABLE",
        "licence_status": "CONFIRMED" if authorised else "AWAITING_RIGHTS_HOLDER",
        "file_count": len(files),
        "files": payload,
    }
    manifest_bytes = (json.dumps(manifest, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")

    out.mkdir(parents=True, exist_ok=True)
    stem = f"learning-workflow-{version}"
    archive = out / f"{stem}.zip"
    manifest_path = out / f"{stem}.manifest.json"

    # A stable byte stream: sorted entries, fixed timestamps, fixed compression.
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=COMPRESS_LEVEL) as handle:
        for name in files:
            info = zipfile.ZipInfo(name, date_time=ZIP_EPOCH)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o644 << 16
            handle.writestr(info, blobs[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=COMPRESS_LEVEL)
        info = zipfile.ZipInfo("release-manifest.json", date_time=ZIP_EPOCH)
        info.compress_type = zipfile.ZIP_DEFLATED
        info.create_system = 3
        info.external_attr = 0o644 << 16
        handle.writestr(info, manifest_bytes, compress_type=zipfile.ZIP_DEFLATED, compresslevel=COMPRESS_LEVEL)

    manifest_path.write_bytes(manifest_bytes)
    archive_digest = sha256_file(archive)
    (out / f"{stem}.zip.sha256").write_text(f"{archive_digest}  {archive.name}\n", encoding="utf-8")
    return {
        "archive": archive.as_posix(),
        "archive_sha256": archive_digest,
        "manifest": manifest_path.as_posix(),
        "manifest_sha256": sha256_bytes(manifest_bytes),
        "file_count": len(files),
        "release_status": manifest["release_status"],
        "source_commit": manifest["source_commit"],
        "source_dirty": manifest["source_dirty"],
    }


def check(archive: Path, manifest: Path) -> dict:
    data = json.loads(manifest.read_text(encoding="utf-8"))
    expected = {name: entry["sha256"] for name, entry in data["files"].items()}
    problems: list[str] = []
    with zipfile.ZipFile(archive) as handle:
        names = [info.filename for info in handle.infolist() if not info.is_dir()]
        for name in sorted(set(expected) - set(names)):
            problems.append(f"missing from archive: {name}")
        for name in sorted(set(names) - set(expected)):
            if name == "release-manifest.json":
                continue
            problems.append(f"not in manifest: {name}")
        for name in sorted(set(names) & set(expected)):
            if sha256_bytes(handle.read(name)) != expected[name]:
                problems.append(f"digest mismatch: {name}")
        embedded = "release-manifest.json" in names
        if embedded and handle.read("release-manifest.json") != manifest.read_bytes():
            problems.append("embedded manifest differs from the manifest file")
    return {
        "archive": archive.name,
        "archive_sha256": sha256_file(archive),
        "expected_files": len(expected),
        "problems": problems,
        "verdict": "PASS" if not problems else "FAIL",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build or check a release artifact.")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--out", default=None)
    parser.add_argument("--version", default="v1.0.0-beta.1")
    parser.add_argument("--authorised", action="store_true",
                        help="only pass this once the rights holder has confirmed a licence")
    parser.add_argument("--check", default=None)
    parser.add_argument("--manifest", default=None)
    args = parser.parse_args()

    root = Path(args.root)
    try:
        if args.check:
            if not args.manifest:
                print("ERROR: --check needs --manifest", file=sys.stderr)
                return 2
            result = check(Path(args.check), Path(args.manifest))
            for problem in result["problems"]:
                print(f"  ! {problem}")
            print(f"verdict={result['verdict']} files={result['expected_files']} sha256={result['archive_sha256']}")
            return 0 if result["verdict"] == "PASS" else 1

        out = Path(args.out) if args.out else root / "dist"
        result = build(root, out, args.version, authorised=args.authorised)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (BuildError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
