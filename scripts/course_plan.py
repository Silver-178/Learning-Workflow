"""Single authoritative course master plan, source governance, and pre-task alignment."""
from __future__ import annotations

import argparse
from datetime import date
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from coach_adapter import normalize_course_id
from onboarding import status as onboarding_status, schedule_status as onboarding_schedule_status
from safe_paths import bounded, project_root

SCHEMA_VERSION = 1
KINDS = ("professional", "programming")
MATERIAL_MODES = ("with_materials", "partial_materials", "no_materials")
SOURCE_TYPES = ("textbook", "university-course", "paper", "official-docs", "reference")
VERIFICATIONS = ("verified", "cross-checked", "inferred", "disputed")
CLAIM_STATUSES = ("verified", "inferred", "disputed")
CONFLICT_KINDS = ("material_conflict", "plan_contradiction", "scope_drift", "source_dispute")
CONFLICT_STATUSES = ("open", "resolved")
GAP_STATUSES = ("open", "supplemented", "resolved")
OUTPUT_TARGETS = ("obsidian", "word", "markdown", "plain_text")
PRIORITIES = ("core", "standard", "supplemental")
MATERIAL_KINDS = ("textbook", "slides", "handout", "pdf", "exam", "answer-key", "notes", "code", "other")
AUTHORITIES = ("primary", "secondary")
PLAN_FILENAME = "course_plan.json"
MAX_BYTES = 262_144

_ALLOWED_PLAN_KEYS = {
    "schema_version", "kind", "course", "revision",
    "material_mode", "goals", "materials", "external_sources",
    "knowledge_map", "knowledge_claims", "conflicts", "gaps", "output_target",
}
_REQUIRED_PLAN_KEYS = {"material_mode", "goals", "knowledge_map"}
_ALLOWED_GOAL_KEYS = {
    "objective", "learner_level", "time_budget", "exam_scope",
    "assessment_requirements", "target_date",
}
_PROTECTED_GOAL_KEYS = ("objective", "exam_scope", "target_date")
_REQUEST_KEYS = {
    "material_mode", "output_target", "practice",
    "lecture_output", "assessment_output", "minutes", "mode", "priority_concepts",
}


def _ident(value, label: str = "id") -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value):
        raise ValueError(f"invalid {label}")
    return value


def _text(value, label: str = "text", max_len: int = 2000) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > max_len:
        raise ValueError(f"invalid {label}")
    return value.strip()


def _keys(obj, required: set[str], optional: set[str] = frozenset(), label: str = "object") -> None:
    if not isinstance(obj, dict) or not (required <= set(obj)) or (set(obj) - required - optional):
        raise ValueError(f"unexpected or missing fields in {label}")


def _iso_date(value, label: str) -> str:
    text = _text(value, label, max_len=32)
    date.fromisoformat(text)
    return text


def _valid_url(value, label: str = "url") -> str:
    text = _text(value, label, max_len=1000)
    if not (text.startswith("http://") or text.startswith("https://")) or any(ch.isspace() for ch in text):
        raise ValueError(f"invalid {label}")
    return text


def plan_path(root: Path, kind: str, course: str) -> Path:
    """Return the bounded course master-plan path inside data/<kind>/<course>/."""
    if kind not in KINDS:
        raise ValueError("invalid course kind")
    course = normalize_course_id(course)
    base = Path(root).resolve(strict=True)
    return bounded(base, base / "data" / kind / course / PLAN_FILENAME)


def infer_output_target(text: str | None) -> str | None:
    """Map free-text format preferences to a supported platform target."""
    if not isinstance(text, str) or not text.strip():
        return None
    low = text.casefold()
    if "obsidian" in low:
        return "obsidian"
    if "word" in low or "docx" in low:
        return "word"
    if "plain_text" in low or "plain text" in low or "plaintext" in low or "纯文本" in low:
        return "plain_text"
    if "markdown" in low or ".md" in low:
        return "markdown"
    return None


def _validate_goals(goals) -> dict:
    _keys(goals, {"objective"}, _ALLOWED_GOAL_KEYS - {"objective"}, "goals")
    out = {"objective": _text(goals["objective"], "goals.objective", 2000)}
    for key in ("learner_level", "time_budget", "exam_scope", "assessment_requirements"):
        if key in goals and goals[key] is not None:
            out[key] = _text(goals[key], f"goals.{key}", 2000)
    if "target_date" in goals and goals["target_date"] is not None:
        out["target_date"] = _iso_date(goals["target_date"], "goals.target_date")
    return out


def _validate_materials(root: Path, kind: str, course: str, items) -> tuple[list[dict], set[str]]:
    if not isinstance(items, list):
        raise ValueError("materials must be a list")
    base = Path(root).resolve(strict=True)
    mat_root = (base / "data" / kind / course / "materials").resolve()
    seen: set[str] = set()
    normalized: list[dict] = []
    for item in items:
        _keys(item, {"id", "title", "kind"}, {"path", "authority", "notes"}, "material")
        mid = _ident(item["id"], "material.id")
        if mid in seen:
            raise ValueError(f"duplicate material id: {mid}")
        seen.add(mid)
        mkind = item["kind"]
        if mkind not in MATERIAL_KINDS:
            raise ValueError(f"invalid material kind: {mkind}")
        authority = item.get("authority", "primary")
        if authority not in AUTHORITIES:
            raise ValueError(f"invalid material authority: {authority}")
        entry = {
            "id": mid,
            "title": _text(item["title"], "material.title", 300),
            "kind": mkind,
            "authority": authority,
        }
        if "path" in item and item["path"] is not None:
            rel_text = _text(item["path"], "material.path", 500)
            target = bounded(base, base / rel_text)
            if target != mat_root and mat_root not in target.parents:
                raise ValueError("material path must stay inside course materials/")
            entry["path"] = target.relative_to(base).as_posix()
        if "notes" in item and item["notes"] is not None:
            entry["notes"] = _text(item["notes"], "material.notes", 2000)
        normalized.append(entry)
    return normalized, seen


def _validate_external_sources(items) -> tuple[list[dict], set[str]]:
    if not isinstance(items, list):
        raise ValueError("external_sources must be a list")
    seen: set[str] = set()
    normalized: list[dict] = []
    for item in items:
        _keys(
            item,
            {"id", "title", "source_type", "verification", "cross_checked", "summary"},
            {"url", "locator", "retrieved_at", "covers_concepts"},
            "external_source",
        )
        sid = _ident(item["id"], "external_source.id")
        if sid in seen:
            raise ValueError(f"duplicate external_source id: {sid}")
        seen.add(sid)
        stype = item["source_type"]
        if stype not in SOURCE_TYPES:
            raise ValueError(f"invalid external source_type: {stype}")
        ver = item["verification"]
        if ver not in VERIFICATIONS:
            raise ValueError(f"invalid verification status: {ver}")
        if type(item["cross_checked"]) is not bool:
            raise ValueError("cross_checked must be a boolean")
        has_url = "url" in item and item["url"] is not None
        has_locator = "locator" in item and item["locator"] is not None
        if not has_url and not has_locator:
            raise ValueError("external source requires url or locator")
        entry = {
            "id": sid,
            "title": _text(item["title"], "external_source.title", 300),
            "source_type": stype,
            "verification": ver,
            "cross_checked": item["cross_checked"],
            "summary": _text(item["summary"], "external_source.summary", 2000),
        }
        if has_url:
            entry["url"] = _valid_url(item["url"], "external_source.url")
        if has_locator:
            entry["locator"] = _text(item["locator"], "external_source.locator", 500)
        if "retrieved_at" in item and item["retrieved_at"] is not None:
            entry["retrieved_at"] = _iso_date(item["retrieved_at"], "external_source.retrieved_at")
        if "covers_concepts" in item and item["covers_concepts"] is not None:
            cov = item["covers_concepts"]
            if not isinstance(cov, list):
                raise ValueError("covers_concepts must be a list")
            entry["covers_concepts"] = [_ident(c, "covers_concepts") for c in cov]
        normalized.append(entry)
    return normalized, seen


def _validate_knowledge_map(items, valid_sources: set[str]) -> tuple[list[dict], set[str]]:
    if not isinstance(items, list) or not items:
        raise ValueError("knowledge_map must be a non-empty list")
    unit_ids: set[str] = set()
    orders: set[int] = set()
    mapped_concepts: set[str] = set()
    normalized: list[dict] = []

    for item in items:
        _keys(
            item,
            {"unit", "title", "order", "concepts"},
            {"prerequisites", "priority", "in_exam_scope", "source_refs", "estimated_minutes"},
            "knowledge_map unit",
        )
        uid = _ident(item["unit"], "unit")
        if uid in unit_ids:
            raise ValueError(f"duplicate unit id: {uid}")
        unit_ids.add(uid)
        order = item["order"]
        if type(order) is not int or order < 1:
            raise ValueError("unit order must be a positive integer")
        if order in orders:
            raise ValueError(f"duplicate unit order: {order}")
        orders.add(order)

        concepts = item["concepts"]
        if not isinstance(concepts, list) or not concepts:
            raise ValueError("unit concepts must be a non-empty list")
        unit_concepts: list[str] = []
        for raw_cid in concepts:
            cid = _ident(raw_cid, "concept id")
            if cid in mapped_concepts:
                raise ValueError(f"duplicate concept across knowledge_map: {cid}")
            mapped_concepts.add(cid)
            unit_concepts.append(cid)

        prereqs = item.get("prerequisites", [])
        if not isinstance(prereqs, list) or len(set(prereqs)) != len(prereqs):
            raise ValueError("unit prerequisites must be a list without duplicates")
        prereq_ids = [_ident(p, "unit prerequisite") for p in prereqs]

        priority = item.get("priority", "standard")
        if priority not in PRIORITIES:
            raise ValueError(f"invalid unit priority: {priority}")

        in_exam_scope = item.get("in_exam_scope", True)
        if type(in_exam_scope) is not bool:
            raise ValueError("in_exam_scope must be a boolean")

        source_refs = item.get("source_refs", [])
        if not isinstance(source_refs, list):
            raise ValueError("source_refs must be a list")
        clean_refs = [_ident(s, "source_ref") for s in source_refs]
        unknown_refs = [s for s in clean_refs if s not in valid_sources]
        if unknown_refs:
            raise ValueError(f"unknown source_refs in unit {uid}: {', '.join(unknown_refs)}")

        entry = {
            "unit": uid,
            "title": _text(item["title"], "unit.title", 300),
            "order": order,
            "prerequisites": prereq_ids,
            "concepts": unit_concepts,
            "priority": priority,
            "in_exam_scope": in_exam_scope,
            "source_refs": clean_refs,
        }
        if "estimated_minutes" in item and item["estimated_minutes"] is not None:
            mins = item["estimated_minutes"]
            if type(mins) is not int or mins <= 0:
                raise ValueError("estimated_minutes must be a positive integer")
            entry["estimated_minutes"] = mins
        normalized.append(entry)

    # Verify prerequisite references exist and form a DAG (no cycles).
    adj: dict[str, list[str]] = {}
    for entry in normalized:
        for pre in entry["prerequisites"]:
            if pre not in unit_ids:
                raise ValueError(f"unknown unit prerequisite: {pre}")
        adj[entry["unit"]] = entry["prerequisites"]

    visiting: set[str] = set()
    visited: set[str] = set()

    def _dfs(node: str) -> None:
        if node in visited:
            return
        if node in visiting:
            raise ValueError(f"prerequisite cycle detected at unit {node}")
        visiting.add(node)
        for nxt in adj[node]:
            _dfs(nxt)
        visiting.remove(node)
        visited.add(node)

    for uid in unit_ids:
        _dfs(uid)

    normalized.sort(key=lambda u: (u["order"], u["unit"]))
    return normalized, mapped_concepts


def _validate_claims(items, mapped_concepts: set[str], valid_sources: set[str]) -> list[dict]:
    if not isinstance(items, list):
        raise ValueError("knowledge_claims must be a list")
    seen: set[str] = set()
    normalized: list[dict] = []
    for item in items:
        _keys(item, {"id", "concept", "statement", "epistemic_status"}, {"source_refs", "note"}, "knowledge_claim")
        cid = _ident(item["id"], "claim.id")
        if cid in seen:
            raise ValueError(f"duplicate claim id: {cid}")
        seen.add(cid)
        concept = _ident(item["concept"], "claim.concept")
        if concept not in mapped_concepts:
            raise ValueError(f"claim concept not in knowledge_map: {concept}")
        status_val = item["epistemic_status"]
        if status_val not in CLAIM_STATUSES:
            raise ValueError(f"invalid epistemic_status: {status_val}")
        refs = item.get("source_refs", [])
        if not isinstance(refs, list):
            raise ValueError("claim source_refs must be a list")
        clean_refs = [_ident(r, "claim.source_ref") for r in refs]
        unknown = [r for r in clean_refs if r not in valid_sources]
        if unknown:
            raise ValueError(f"unknown claim source_refs: {', '.join(unknown)}")
        if status_val == "verified" and not clean_refs:
            raise ValueError("verified knowledge claim requires at least one source_ref")
        entry = {
            "id": cid,
            "concept": concept,
            "statement": _text(item["statement"], "claim.statement", 2000),
            "epistemic_status": status_val,
            "source_refs": clean_refs,
        }
        if "note" in item and item["note"] is not None:
            entry["note"] = _text(item["note"], "claim.note", 1000)
        normalized.append(entry)
    return normalized


def _validate_conflicts(items) -> list[dict]:
    if not isinstance(items, list):
        raise ValueError("conflicts must be a list")
    seen: set[str] = set()
    normalized: list[dict] = []
    for item in items:
        _keys(item, {"id", "kind", "sources", "description", "status"}, {"resolution"}, "conflict")
        cid = _ident(item["id"], "conflict.id")
        if cid in seen:
            raise ValueError(f"duplicate conflict id: {cid}")
        seen.add(cid)
        ckind = item["kind"]
        if ckind not in CONFLICT_KINDS:
            raise ValueError(f"invalid conflict kind: {ckind}")
        sources = item["sources"]
        if not isinstance(sources, list) or not sources:
            raise ValueError("conflict sources must be a non-empty list")
        cstatus = item["status"]
        if cstatus not in CONFLICT_STATUSES:
            raise ValueError(f"invalid conflict status: {cstatus}")
        entry = {
            "id": cid,
            "kind": ckind,
            "sources": [_text(s, "conflict.source", 300) for s in sources],
            "description": _text(item["description"], "conflict.description", 2000),
            "status": cstatus,
        }
        if cstatus == "resolved":
            if "resolution" not in item or item["resolution"] is None:
                raise ValueError("resolved conflict requires resolution")
            entry["resolution"] = _text(item["resolution"], "conflict.resolution", 2000)
        elif "resolution" in item and item["resolution"] is not None:
            entry["resolution"] = _text(item["resolution"], "conflict.resolution", 2000)
        normalized.append(entry)
    return normalized


def _validate_gaps(items, external_ids: set[str]) -> list[dict]:
    if not isinstance(items, list):
        raise ValueError("gaps must be a list")
    seen: set[str] = set()
    normalized: list[dict] = []
    for item in items:
        _keys(item, {"id", "concept", "description", "status"}, {"filled_by"}, "gap")
        gid = _ident(item["id"], "gap.id")
        if gid in seen:
            raise ValueError(f"duplicate gap id: {gid}")
        seen.add(gid)
        gstatus = item["status"]
        if gstatus not in GAP_STATUSES:
            raise ValueError(f"invalid gap status: {gstatus}")
        filled_by = item.get("filled_by", [])
        if not isinstance(filled_by, list):
            raise ValueError("gap filled_by must be a list")
        clean_filled = [_ident(s, "gap.filled_by") for s in filled_by]
        unknown = [s for s in clean_filled if s not in external_ids]
        if unknown:
            raise ValueError(f"unknown external source in gap.filled_by: {', '.join(unknown)}")
        if gstatus in {"supplemented", "resolved"} and not clean_filled:
            raise ValueError("supplemented or resolved gap requires filled_by external source IDs")
        normalized.append({
            "id": gid,
            "concept": _text(item["concept"], "gap.concept", 200),
            "description": _text(item["description"], "gap.description", 2000),
            "status": gstatus,
            "filled_by": clean_filled,
        })
    return normalized


def validate_plan(root: Path, kind: str, course: str, payload: dict) -> dict:
    """Validate and normalize a course master plan payload without writing state."""
    if kind not in KINDS:
        raise ValueError("invalid course kind")
    course = normalize_course_id(course)
    _keys(payload, _REQUIRED_PLAN_KEYS, _ALLOWED_PLAN_KEYS - _REQUIRED_PLAN_KEYS, "course_plan")

    if "schema_version" in payload and (type(payload["schema_version"]) is not int or payload["schema_version"] != SCHEMA_VERSION):
        raise ValueError("unsupported course_plan schema_version")
    if "kind" in payload and payload["kind"] != kind:
        raise ValueError("course_plan kind mismatch")
    if "course" in payload and normalize_course_id(str(payload["course"])) != course:
        raise ValueError("course_plan course mismatch")
    if "revision" in payload and (type(payload["revision"]) is not int or payload["revision"] < 1):
        raise ValueError("invalid course_plan revision")

    mode = payload["material_mode"]
    if mode not in MATERIAL_MODES:
        raise ValueError(f"invalid material_mode: {mode}")

    goals = _validate_goals(payload["goals"])
    materials, mat_ids = _validate_materials(root, kind, course, payload.get("materials", []))
    ext_sources, ext_ids = _validate_external_sources(payload.get("external_sources", []))
    valid_sources = mat_ids | ext_ids

    kmap, mapped_concepts = _validate_knowledge_map(payload["knowledge_map"], valid_sources)
    claims = _validate_claims(payload.get("knowledge_claims", []), mapped_concepts, valid_sources)
    conflicts = _validate_conflicts(payload.get("conflicts", []))
    gaps = _validate_gaps(payload.get("gaps", []), ext_ids)

    if mode == "with_materials" and not materials:
        raise ValueError("with_materials mode requires at least one declared material")
    if mode == "partial_materials":
        if not materials:
            raise ValueError("partial_materials mode requires at least one declared local material")
        if not ext_sources and not gaps:
            raise ValueError("partial_materials mode requires external_sources or knowledge gaps")
    if mode == "no_materials":
        if materials:
            raise ValueError("no_materials mode must have empty materials list")
        if not ext_sources:
            raise ValueError("no_materials mode requires at least one curated external_source")

    output_target = payload.get("output_target")
    if output_target is not None and output_target not in OUTPUT_TARGETS:
        raise ValueError(f"invalid output_target: {output_target}")

    result = {
        "schema_version": SCHEMA_VERSION,
        "kind": kind,
        "course": course,
        "revision": payload.get("revision", 1),
        "material_mode": mode,
        "goals": goals,
        "materials": materials,
        "external_sources": ext_sources,
        "knowledge_map": kmap,
        "knowledge_claims": claims,
        "conflicts": conflicts,
        "gaps": gaps,
    }
    if output_target is not None:
        result["output_target"] = output_target
    return result


def load_plan(root: Path, kind: str, course: str) -> dict | None:
    """Load and validate an existing course_plan.json, or return None if absent."""
    target = plan_path(root, kind, course)
    if not target.exists():
        return None
    raw = target.read_bytes()
    if len(raw) > MAX_BYTES:
        raise ValueError("course_plan.json exceeds size limit")
    data = json.loads(raw.decode("utf-8-sig"))
    return validate_plan(root, kind, course, data)


def _body_without_revision(plan: dict) -> dict:
    return {k: v for k, v in plan.items() if k != "revision"}


def save_plan(root: Path, kind: str, course: str, payload: dict, *, allow_scope_change: bool = False) -> dict:
    """Validate and atomically persist the course master plan."""
    root = Path(root).resolve(strict=True)
    normalized = validate_plan(root, kind, course, payload)
    target = plan_path(root, kind, course)
    existing = load_plan(root, kind, course)

    if existing is not None:
        if _body_without_revision(existing) == _body_without_revision(normalized):
            return existing
        scope_changed = existing["material_mode"] != normalized["material_mode"]
        for gkey in _PROTECTED_GOAL_KEYS:
            if existing["goals"].get(gkey) != normalized["goals"].get(gkey):
                scope_changed = True
                break
        if scope_changed and not allow_scope_change:
            raise ValueError("scope or goal change requires explicit --allow-scope-change confirmation")
        normalized["revision"] = existing["revision"] + 1
    else:
        normalized["revision"] = 1

    target.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(normalized, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError("course_plan.json exceeds size limit")
    fd, temporary = tempfile.mkstemp(prefix=".course_plan-", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return normalized


def _scan_local_materials(root: Path, kind: str, course: str) -> list[str]:
    mat_dir = Path(root).resolve(strict=True) / "data" / kind / course / "materials"
    if not mat_dir.is_dir():
        return []
    bounded(root, mat_dir)
    files: list[str] = []
    for entry in sorted(mat_dir.rglob("*")):
        checked = bounded(root, entry)
        if checked.is_file():
            files.append(checked.relative_to(mat_dir).as_posix())
    return files


def _read_existing_study_report(root: Path, kind: str, course: str) -> dict | None:
    db = Path(root).resolve(strict=True) / "data" / kind / course / "study.sqlite3"
    if not db.is_file():
        return None
    from study import Study
    st = Study(root, kind, course, persist_schedule=False)
    try:
        return st.report()
    finally:
        st.close()


def _validate_request_overrides(overrides: dict | None) -> dict:
    if overrides is None:
        return {}
    if not isinstance(overrides, dict):
        raise ValueError("request_overrides must be an object")
    unknown = set(overrides) - _REQUEST_KEYS
    if unknown:
        raise ValueError(f"unexpected request_overrides fields: {', '.join(sorted(unknown))}")
    out = dict(overrides)
    if "material_mode" in out and out["material_mode"] is not None:
        if out["material_mode"] not in MATERIAL_MODES:
            raise ValueError("invalid material_mode override")
    if "output_target" in out and out["output_target"] is not None:
        if out["output_target"] not in OUTPUT_TARGETS:
            raise ValueError("invalid output_target override")
    return out


def _resolve_with_precedence(candidates: list[tuple[str, object]]) -> tuple[object, str]:
    for source_name, value in candidates:
        if value is not None:
            return value, source_name
    return None, "workflow_defaults"


def align(
    root: Path,
    kind: str,
    course: str,
    *,
    request_overrides: dict | None = None,
    study_report: dict | None = None,
) -> dict:
    """Read-only 5-point alignment across master plan, knowledge map, materials, study state, and preferences."""
    if kind not in KINDS:
        raise ValueError("invalid course kind")
    root = Path(root).resolve(strict=True)
    course = normalize_course_id(course)
    overrides = _validate_request_overrides(request_overrides)

    master_plan = load_plan(root, kind, course)
    local_files = _scan_local_materials(root, kind, course)
    ob_course = onboarding_status(root, kind=kind, course=course)
    ob_global = onboarding_status(root)
    ob_schedule = onboarding_schedule_status(root, kind, course)
    report = study_report if study_report is not None else _read_existing_study_report(root, kind, course)

    course_prefs = ob_course["preferences"]
    global_prefs = ob_global["preferences"]

    # 5-tier precedence: request > course_config > master_plan > global_defaults > workflow_defaults
    eff_output_target, src_output_target = _resolve_with_precedence([
        ("request", overrides.get("output_target") or infer_output_target(overrides.get("lecture_output"))),
        ("course_config", infer_output_target(course_prefs.get("lecture_output"))),
        ("master_plan", master_plan.get("output_target") if master_plan else None),
        ("global_defaults", infer_output_target(global_prefs.get("lecture_output"))),
        ("workflow_defaults", "markdown"),
    ])
    eff_practice, src_practice = _resolve_with_precedence([
        ("request", overrides.get("practice")),
        ("course_config", course_prefs.get("practice")),
        ("global_defaults", global_prefs.get("practice")),
        ("workflow_defaults", "on_request"),
    ])
    inferred_mode = "with_materials" if local_files else "no_materials"
    eff_mode, src_mode = _resolve_with_precedence([
        ("request", overrides.get("material_mode")),
        ("master_plan", master_plan["material_mode"] if master_plan else None),
        ("workflow_defaults", inferred_mode),
    ])
    eff_lecture, src_lecture = _resolve_with_precedence([
        ("request", overrides.get("lecture_output")),
        ("course_config", course_prefs.get("lecture_output")),
        ("master_plan", master_plan.get("output_target") if master_plan else None),
        ("global_defaults", global_prefs.get("lecture_output")),
        ("workflow_defaults", "markdown"),
    ])
    eff_assess, src_assess = _resolve_with_precedence([
        ("request", overrides.get("assessment_output")),
        ("course_config", course_prefs.get("assessment_output")),
        ("global_defaults", global_prefs.get("assessment_output")),
        ("workflow_defaults", "markdown"),
    ])

    unmapped_concepts: list[str] = []
    unregistered_concepts: list[str] = []
    prerequisite_mismatches: list[dict] = []
    open_conflicts: list[dict] = []
    open_gaps: list[dict] = []
    unverified_external: list[str] = []
    disputed_claims: list[dict] = []

    undeclared_on_disk = list(local_files)
    missing_on_disk: list[str] = []
    mode_contradiction = False

    ordered_concepts: list[str] = []
    if master_plan:
        unit_order_by_concept: dict[str, int] = {}
        for unit in sorted(master_plan["knowledge_map"], key=lambda u: (u["order"], u["unit"])):
            for cid in unit["concepts"]:
                ordered_concepts.append(cid)
                unit_order_by_concept[cid] = unit["order"]

        declared_rel_paths: set[str] = set()
        for mat in master_plan["materials"]:
            if "path" in mat:
                prefix = f"data/{kind}/{course}/materials/"
                if mat["path"].startswith(prefix):
                    rel = mat["path"][len(prefix):]
                    declared_rel_paths.add(rel)
                    if rel not in local_files:
                        missing_on_disk.append(rel)
        undeclared_on_disk = [f for f in local_files if f not in declared_rel_paths]
        if master_plan["material_mode"] == "no_materials" and local_files:
            mode_contradiction = True

        open_conflicts = [c for c in master_plan["conflicts"] if c["status"] == "open"]
        open_gaps = [g for g in master_plan["gaps"] if g["status"] == "open"]
        unverified_external = [
            s["id"] for s in master_plan["external_sources"]
            if not s["cross_checked"] or s["verification"] in {"inferred", "disputed"}
        ]
        disputed_claims = [c for c in master_plan["knowledge_claims"] if c["epistemic_status"] == "disputed"]

        if report:
            db_concepts = {c["id"]: c for c in report["concepts"]}
            mapped_set = set(ordered_concepts)
            unmapped_concepts = sorted(cid for cid in db_concepts if cid not in mapped_set)
            unregistered_concepts = [cid for cid in ordered_concepts if cid not in db_concepts]
            for cid, crow in db_concepts.items():
                c_order = unit_order_by_concept.get(cid)
                if c_order is None:
                    continue
                for pre in crow.get("prerequisites", []):
                    p_order = unit_order_by_concept.get(pre)
                    if p_order is not None and p_order > c_order:
                        prerequisite_mismatches.append({
                            "concept": cid,
                            "concept_order": c_order,
                            "prerequisite": pre,
                            "prerequisite_order": p_order,
                        })

    next_concepts_in_order: list[str] = []
    if report:
        mastery_map = {c["id"]: c["mastery"] for c in report["concepts"]}
        for cid in ordered_concepts:
            if mastery_map.get(cid, 0) < 3:
                next_concepts_in_order.append(cid)
        for c in report["concepts"]:
            if c["id"] not in ordered_concepts and c["mastery"] < 3:
                next_concepts_in_order.append(c["id"])
    else:
        next_concepts_in_order = list(ordered_concepts)

    starting_point = {
        "has_study_state": report is not None,
        "pending_grades": report["pending_grades"] if report else [],
        "due_reviews": report["due"] if report else [],
        "open_mistakes": [
            m for m in (report["mistakes"] if report else [])
            if not m["status"].endswith("closed")
        ],
        "next_concepts_in_order": next_concepts_in_order,
    }

    blockers: list[str] = []
    warnings: list[str] = []
    if mode_contradiction:
        blockers.append("material_mode is no_materials but local files exist in materials/")
    if missing_on_disk:
        blockers.append(f"declared course materials missing on disk: {', '.join(missing_on_disk)}")
    if open_conflicts:
        blockers.append(f"{len(open_conflicts)} open conflict(s) require resolution or explicit disclosure")
    if prerequisite_mismatches:
        blockers.append(f"{len(prerequisite_mismatches)} prerequisite order mismatch(es) with knowledge_map")

    if not master_plan:
        warnings.append("no course_plan.json found; using workflow/onboarding defaults")
    if open_gaps:
        warnings.append(f"{len(open_gaps)} open knowledge gap(s) remain")
    if unverified_external:
        warnings.append(f"external sources awaiting cross-check: {', '.join(unverified_external)}")
    if undeclared_on_disk and master_plan:
        warnings.append(f"undeclared files in materials/: {', '.join(undeclared_on_disk)}")
    if unmapped_concepts:
        warnings.append(f"concepts in study state not in knowledge_map: {', '.join(unmapped_concepts)}")
    if disputed_claims:
        warnings.append(f"{len(disputed_claims)} disputed knowledge claim(s) recorded")

    return {
        "kind": kind,
        "course": course,
        "has_master_plan": master_plan is not None,
        "revision": master_plan["revision"] if master_plan else None,
        "material_mode": eff_mode,
        "precedence_order": [
            "request",
            "course_config",
            "master_plan",
            "global_defaults",
            "workflow_defaults",
        ],
        "effective": {
            "schedule_mode": ob_schedule["mode"],
            "material_mode": eff_mode,
            "output_target": eff_output_target,
            "practice": eff_practice,
            "lecture_output": eff_lecture,
            "assessment_output": eff_assess,
        },
        "effective_sources": {
            "schedule_mode": ob_schedule["source"],
            "material_mode": src_mode,
            "output_target": src_output_target,
            "practice": src_practice,
            "lecture_output": src_lecture,
            "assessment_output": src_assess,
        },
        "master_plan_summary": {
            "goals": master_plan["goals"],
            "unit_count": len(master_plan["knowledge_map"]),
            "concept_count": len(ordered_concepts),
            "material_count": len(master_plan["materials"]),
            "external_source_count": len(master_plan["external_sources"]),
        } if master_plan else None,
        "local_materials": local_files,
        "onboarding_status": {
            "course_status": ob_course["status"],
            "global_status": ob_global["status"],
            "schedule": ob_schedule,
        },
        "starting_point": starting_point,
        "diagnostics": {
            "unmapped_concepts": unmapped_concepts,
            "unregistered_concepts": unregistered_concepts,
            "prerequisite_mismatches": prerequisite_mismatches,
            "material_drift": {
                "undeclared_on_disk": undeclared_on_disk,
                "missing_on_disk": missing_on_disk,
                "mode_contradiction": mode_contradiction,
            },
            "open_conflicts": open_conflicts,
            "open_gaps": open_gaps,
            "unverified_external_sources": unverified_external,
            "disputed_claims": disputed_claims,
        },
        "blockers": blockers,
        "warnings": warnings,
        "aligned": len(blockers) == 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage single authoritative course master plan and alignment.")
    parser.add_argument("kind", choices=KINDS)
    parser.add_argument("course")
    parser.add_argument("command", choices=("show", "save", "align"))
    parser.add_argument("--input", help="JSON file within project; '-' for stdin")
    parser.add_argument("--allow-scope-change", action="store_true",
                        help="Explicitly confirm changing protected goals, exam_scope, target_date, or material_mode")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = parser.parse_args()

    try:
        root = project_root(Path(args.root).absolute())
        payload = None
        if args.input:
            raw = sys.stdin.read() if args.input == "-" else bounded(root, root / args.input).read_text(encoding="utf-8-sig")
            payload = json.loads(raw)
        if args.command == "show":
            res = load_plan(root, args.kind, args.course)
            out = res if res is not None else {"exists": False, "kind": args.kind, "course": normalize_course_id(args.course)}
        elif args.command == "save":
            if payload is None:
                raise ValueError("save requires --input")
            out = save_plan(root, args.kind, args.course, payload, allow_scope_change=args.allow_scope_change)
        else:
            out = align(root, args.kind, args.course, request_overrides=payload)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, UnicodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
