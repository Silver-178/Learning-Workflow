"""Read-only structural validation for a lesson blueprint.

A blueprint describes a lesson the learner has not seen yet. Validation never
writes state, never creates a database and never reveals or requests an answer:
it only answers "is this shape acceptable".
"""
from __future__ import annotations

TASK_FIELDS = (
    "id", "family", "goal", "minutes", "operation_points",
    "explanation_points", "independent_tasks", "input", "output", "validation",
)
TEXT_FIELDS = ("id", "family", "goal", "input", "output", "validation")
COUNT_FIELDS = ("minutes", "operation_points", "explanation_points", "independent_tasks")
POINTS_TOTAL = 100

# Bounds that keep validation cheap and the stored blueprint reviewable.
MAX_TASKS = 60
MAX_TEXT = 2_000
MAX_UNIT = 120


def _validate_task(index: int, task) -> list[str]:
    prefix = f"tasks[{index}]"
    if not isinstance(task, dict):
        return [f"{prefix}: must be an object"]

    errors: list[str] = []
    for key in sorted(set(task) - set(TASK_FIELDS)):
        errors.append(f"{prefix}.{key}: unknown field")
    for key in TASK_FIELDS:
        if key not in task:
            errors.append(f"{prefix}.{key}: required field missing")

    for key in TEXT_FIELDS:
        if key in task and (not isinstance(task[key], str) or not task[key].strip()):
            errors.append(f"{prefix}.{key}: must be a non-empty string")
        elif isinstance(task.get(key), str) and len(task[key]) > MAX_TEXT:
            errors.append(f"{prefix}.{key}: longer than {MAX_TEXT} characters")

    for key in COUNT_FIELDS:
        if key not in task:
            continue
        value = task[key]
        if isinstance(value, bool) or not isinstance(value, int):
            errors.append(f"{prefix}.{key}: must be an integer")
            continue
        if key == "minutes" and value <= 0:
            errors.append(f"{prefix}.minutes: must be a positive integer")
        if key != "minutes" and value < 0:
            errors.append(f"{prefix}.{key}: must not be negative")

    operation = task.get("operation_points")
    explanation = task.get("explanation_points")
    if isinstance(operation, int) and isinstance(explanation, int) and not isinstance(operation, bool) and not isinstance(explanation, bool):
        if operation >= 0 and explanation >= 0 and operation + explanation != POINTS_TOTAL:
            errors.append(
                f"{prefix}: operation_points + explanation_points must total {POINTS_TOTAL} "
                f"(got {operation + explanation})"
            )
    return errors


def validate(document) -> dict:
    """Return {"ok": bool, "errors": [str]}. Never raises for bad input."""
    if not isinstance(document, dict):
        return {"ok": False, "errors": ["blueprint: must be a JSON object"]}

    errors: list[str] = []
    for key in sorted(set(document) - {"unit", "tasks"}):
        errors.append(f"{key}: unknown field")

    unit = document.get("unit")
    if not isinstance(unit, str) or not unit.strip():
        errors.append("unit: must be a non-empty string")
    elif len(unit) > MAX_UNIT:
        errors.append(f"unit: longer than {MAX_UNIT} characters")

    tasks = document.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        errors.append("tasks: must be a non-empty list")
    elif len(tasks) > MAX_TASKS:
        errors.append(f"tasks: more than {MAX_TASKS} tasks")
    else:
        seen: set[str] = set()
        for index, task in enumerate(tasks):
            errors.extend(_validate_task(index, task))
            if isinstance(task, dict) and isinstance(task.get("id"), str):
                if task["id"] in seen:
                    errors.append(f"tasks[{index}].id: duplicate id {task['id']!r}")
                seen.add(task["id"])

    return {"ok": not errors, "errors": errors}
