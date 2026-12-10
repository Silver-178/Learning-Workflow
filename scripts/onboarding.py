"""Confirmed learner defaults; no model calls, no changes to shared instructions."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from memory_store import ensure_local, local_path
from safe_paths import project_root, bounded
from coach_adapter import normalize_course_id

NAME = "LEARNING_PREFERENCES.json"
FIELDS = ("practice", "question_style", "materials", "lecture_output", "assessment_output")
PRACTICE = {"none", "on_request", "regular"}
MAX_TEXT = 2000
MAX_BYTES = 131072
MAX_MEMORY = 12000
KINDS = ("professional", "programming")


def empty():
    return {"schema_version": 1, "deferred": False,
            "preferences": {key: None for key in FIELDS}}


def validate_patch(patch):
    if not isinstance(patch, dict) or not patch or set(patch) - set(FIELDS):
        raise ValueError("expected a nonempty object containing known preference fields")
    for key, value in patch.items():
        if value is None:
            continue  # explicit clearing, not a fabricated answer
        if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT:
            raise ValueError(f"invalid preference: {key}")
        if key == "practice" and value not in PRACTICE:
            raise ValueError("practice must be none, on_request or regular")
    return {key: value.strip() if isinstance(value, str) else value
            for key, value in patch.items()}


def decode(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("preference JSON exceeds size limit")
    return json.loads(raw.decode("utf-8-sig"))


def course_path(root, kind, course):
    if kind not in KINDS:
        raise ValueError("invalid course kind")
    course = normalize_course_id(course)
    # Reuse the global memory guard; only one validated course file is opened.
    local = local_path(root, NAME).parent
    return bounded(Path(root).resolve(), local / "courses" / kind / (course + ".json"))


def target_path(root, kind=None, course=None):
    if kind is None and course is None:
        return local_path(root, NAME)
    if kind is None or course is None:
        raise ValueError("kind and course must be supplied together")
    return course_path(root, kind, course)


def load(root, kind=None, course=None):
    p = target_path(root, kind, course)
    scoped = kind is not None
    if not p.exists():
        return {**empty(), "memory": ""} if scoped else empty()
    with p.open("rb") as handle:
        state = decode(handle.read(MAX_BYTES + 1))
    if (not isinstance(state, dict)
            or set(state) != ({"schema_version", "deferred", "preferences", "memory"} if scoped else {"schema_version", "deferred", "preferences"})
            or type(state["schema_version"]) is not int or state["schema_version"] != 1
            or type(state["deferred"]) is not bool
            or not isinstance(state["preferences"], dict)
            or set(state["preferences"]) != set(FIELDS)):
        raise ValueError("invalid or unsupported learner preferences; do not overwrite")
    validate_patch(state["preferences"])
    if scoped:
        validate_memory(state["memory"])
    return state


def validate_memory(value):
    if not isinstance(value, str) or len(value) > MAX_MEMORY:
        raise ValueError("invalid course memory summary")
    return value


def status(root, kind=None, course=None):
    state = load(root, kind, course)
    prefs = state["preferences"]
    missing = [k for k in FIELDS if prefs[k] is None
               and not (prefs["practice"] == "none" and k in {"question_style", "assessment_output"})]
    phase = ("deferred" if state["deferred"] else "configured" if not missing
             else "new" if all(v is None for v in prefs.values()) else "incomplete")
    result = {**state, "status": phase, "missing": missing}
    if kind is not None:
        defaults = load(root)["preferences"]
        suggestions = {k: defaults[k] for k in FIELDS if k != "materials"}
        result.update({
            "kind": kind, "course": normalize_course_id(course),
            "suggested_defaults": suggestions,
            "effective_preferences": {k: prefs[k] if prefs[k] is not None
                                      else suggestions.get(k) for k in FIELDS},
        })
    return result


def persist(root, state, kind=None, course=None):
    # Initialise existing memory without overwriting it, then write atomically.
    ensure_local(root)
    target = target_path(root, kind, course)
    target.parent.mkdir(parents=True, exist_ok=True)
    target = target_path(root, kind, course)
    payload = (json.dumps(state, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(payload) > MAX_BYTES:
        raise ValueError("preference JSON exceeds size limit")
    fd, temporary = tempfile.mkstemp(prefix=".preferences-", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target_path(root, kind, course))
    finally:
        Path(temporary).unlink(missing_ok=True)


def save(root, patch, *, confirmed=False, kind=None, course=None):
    if confirmed is not True:
        raise ValueError("explicit learner confirmation required")
    values = validate_patch(patch)
    state = load(root, kind, course)
    # Validate global fallback before committing a course edit.
    if kind is not None:
        load(root)
    state["preferences"].update(values)
    state["deferred"] = False
    persist(root, state, kind, course)
    return status(root, kind, course)


def defer(root, *, confirmed=False, kind=None, course=None):
    if confirmed is not True:
        raise ValueError("explicit learner confirmation required")
    state = load(root, kind, course)
    if kind is not None:
        load(root)
    state["deferred"] = True
    persist(root, state, kind, course)
    return status(root, kind, course)


def remember(root, summary, *, confirmed=False, kind=None, course=None):
    if confirmed is not True:
        raise ValueError("explicit learner confirmation required")
    if kind is None or course is None:
        raise ValueError("course memory requires kind and course")
    summary = validate_memory(summary)
    state = load(root, kind, course)
    load(root)
    state["memory"] = summary
    persist(root, state, kind, course)
    return status(root, kind, course)


def main():
    parser = argparse.ArgumentParser(description="Read or update confirmed local learning defaults.")
    parser.add_argument("command", choices=("status", "save", "defer", "remember"))
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--kind", choices=KINDS)
    parser.add_argument("--course", help="stable course ID, same as study.py")
    parser.add_argument("--confirm", action="store_true",
                        help="learner explicitly confirmed the exact change")
    args = parser.parse_args()
    try:
        root = project_root(Path(args.root).absolute())
        scope = {"kind": args.kind, "course": args.course}
        target_path(root, **scope)
        if args.command == "status":
            result = status(root, **scope)
        elif args.command == "defer":
            result = defer(root, confirmed=args.confirm, **scope)
        else:
            if not args.confirm:
                raise ValueError("explicit learner confirmation required")
            value = decode(sys.stdin.buffer.read(MAX_BYTES + 1))
            if args.command == "remember":
                result = remember(root, value, confirmed=True, **scope)
            else:
                result = save(root, value, confirmed=True, **scope)
        # ASCII JSON is safe even on Windows legacy terminal encodings.
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0
    except (ValueError, OSError, UnicodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
