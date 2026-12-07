"""Generic interrupted-session resume.

A course declares its own historical anchor in
``data/<kind>/<course>/context.json``. Nothing here knows about a particular
course: the file supplies the archive, the anchor and the curriculum, and every
claim is verified by hash before it is used.

The returned payload is historical evidence only. It never rewrites the current
mastery record, and a newer attempt count can never move the anchor.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from urllib.request import pathname2url

from coach_adapter import bounded, normalize_course_id

SCHEMA = 1
ANCHOR_FIELDS = ("unit", "phase", "version", "gate")


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def config_path(root: Path, kind: str, course: str) -> Path:
    return root / "data" / kind / normalize_course_id(course) / "context.json"


def load_config(root: Path, kind: str, course: str):
    """Return the course's context config, or None when the course never imported one."""
    path = config_path(root, kind, course)
    if not path.is_file():
        return None
    config = _read_json(bounded(root, path))
    if not isinstance(config, dict):
        raise ValueError("invalid context config")
    if config.get("schema") != SCHEMA:
        raise ValueError("unsupported context schema")
    if config.get("kind") != kind:
        raise ValueError("context belongs to a different workflow")
    if normalize_course_id(str(config.get("course", ""))) != normalize_course_id(course):
        raise ValueError("context belongs to a different course")
    return config


def validate_context(root: Path, config: dict, as_of: str, *, new_attempts: int = 0) -> dict:
    """Verify the whole historical chain. Any mismatch raises ValueError."""
    rel = config.get("archive")
    if not isinstance(rel, str) or not rel:
        raise ValueError("invalid archive reference")
    archive = bounded(root, root / rel)
    if not archive.is_dir():
        raise ValueError("invalid archive: not a directory")
    if archive == root:
        raise ValueError("invalid archive: project root is not an archive")
    # The archive must belong to this course. An in-project path is not enough:
    # one course must not be able to read another course's history.
    course_dir = (root / "data" / config.get("kind") / normalize_course_id(str(config.get("course")))).resolve()
    if archive != course_dir and course_dir not in archive.parents:
        raise ValueError("archive is outside the course directory")

    manifest_path = bounded(root, archive / "manifest.json")
    if not manifest_path.is_file():
        raise ValueError("invalid archive: manifest missing")
    if sha(manifest_path.read_bytes()) != config.get("manifest_sha256"):
        raise ValueError("archive manifest hash mismatch")

    manifest = _read_json(manifest_path)
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise ValueError("invalid archive: empty manifest")
    for name, expected in sorted(files.items()):
        # Entries are resolved against the archive, not the project: a manifest
        # must never be able to point at another part of the project.
        target = bounded(archive, archive / name)
        if not target.is_file():
            raise ValueError(f"archive file missing: {name}")
        if sha(target.read_bytes()) != expected:
            raise ValueError(f"archive tampered: {name}")
    if "state.json" not in files:
        raise ValueError("archive manifest does not cover state.json")

    state = _read_json(bounded(archive, archive / "state.json"))
    for field in ("kind", "course"):
        if not isinstance(state.get(field), str) or not state[field].strip():
            raise ValueError(f"archive identity is missing {field}")
    if state["kind"] != config.get("kind"):
        raise ValueError("archive identity does not match the course kind")
    if normalize_course_id(state["course"]) != normalize_course_id(config.get("course")):
        raise ValueError("archive identity does not match the course")
    anchor = config.get("anchor") or {}
    for field in ANCHOR_FIELDS:
        if not isinstance(anchor.get(field), str) or not anchor[field].strip():
            raise ValueError(f"anchor field is missing: {field}")
        if state.get(field) != anchor[field]:
            raise ValueError(f"anchor mismatch on {field}")

    curriculum_ref = config.get("curriculum") or {}
    curriculum_path = bounded(root, root / str(curriculum_ref.get("path", "")))
    if not curriculum_path.is_file():
        raise ValueError("curriculum missing")
    if sha(curriculum_path.read_bytes()) != curriculum_ref.get("sha256"):
        raise ValueError("curriculum hash mismatch")
    curriculum = _read_json(curriculum_path)
    if curriculum.get("version") != curriculum_ref.get("version"):
        raise ValueError("curriculum version mismatch")
    if len(curriculum.get("lessons") or []) != curriculum_ref.get("planned_lessons"):
        raise ValueError("curriculum lesson count mismatch")

    action = "resume_published_unit" if anchor.get("gate") == "open" else "reconcile_imported_materials"
    return {
        "action": action,
        "unit": anchor.get("unit"),
        "phase": anchor.get("phase"),
        "version": anchor.get("version"),
        "gate": anchor.get("gate"),
        "as_of": as_of,
        "new_attempts": int(new_attempts),
        "historical_evidence_only": True,
        "rewinds_mastery": False,
        "raw_resumes": False,
        "archive": rel,
        "curriculum": {
            "version": curriculum_ref.get("version"),
            "planned_lessons": curriculum_ref.get("planned_lessons"),
        },
    }


def context(root: Path, kind: str, course: str, as_of: str, *, new_attempts: int = 0):
    """Return the verified historical context, or None when the course has no imported history."""
    root = Path(root).resolve(strict=True)
    config = load_config(root, kind, course)
    if config is None:
        return None
    return validate_context(root, config, as_of, new_attempts=new_attempts)


def existing_attempt_count(root: Path, kind: str, course: str) -> int:
    """Count real attempts without creating or modifying the course database.

    A damaged or incomplete database raises: reporting "zero attempts" would
    silently present an unreadable history as an empty one.
    """
    database = Path(root).resolve() / "data" / kind / normalize_course_id(course) / "study.sqlite3"
    if not database.is_file():
        return 0
    try:
        uri = "file:" + pathname2url(str(database)) + "?mode=ro"
        connection = sqlite3.connect(uri, uri=True, timeout=5)
        try:
            return int(connection.execute("SELECT COUNT(*) FROM attempts").fetchone()[0])
        finally:
            connection.close()
    except sqlite3.Error as exc:
        raise ValueError(f"cannot read the attempt history: {exc}") from exc
