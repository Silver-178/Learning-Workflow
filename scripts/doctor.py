"""Environment doctor: verifies the interpreter, the package layout and the runtime deps."""
from pathlib import Path
import importlib
import json
import sys

from version_floor import check

ROOT = Path(__file__).resolve().parents[1]
required = [
    ROOT / "SKILL.md",
    ROOT / "AGENTS.md",
    ROOT / "docs" / "onboarding.md",
    ROOT / "scripts" / "onboarding.py",
    ROOT / "scripts" / "course_plan.py",
    ROOT / "scripts" / "output_quality.py",
    ROOT / "requirements.lock",
    ROOT / "requirements-dev.lock",
    ROOT / "references" / "professional-study.md",
    ROOT / "references" / "programming-study.md",
    ROOT / "shared" / "autonomous-study.md",
    ROOT / "shared" / "output-standards.md",
    ROOT / "upstream" / "exam-cram-coach" / "skills" / "universal-exam-cram-coach" / "coach.py",
    ROOT / "memory" / "templates" / "PROFILE.md",
    ROOT / "memory" / "templates" / "ENVIRONMENT.json",
]
missing = [str(p.relative_to(ROOT)) for p in required if not p.is_file()]

try:
    python_version = check()
except ValueError as exc:
    print(f"ERROR: {exc}")
    raise SystemExit(2)

# Runtime modules are fatal when absent: the workflow cannot run without them.
RUNTIME_MODULES = ["fsrs", "numpy", "pandas", "pypdfium2"]
# Test tooling is reported but never fails the doctor; a runtime-only install is valid.
DEV_MODULES = ["pytest"]

failed = []
for name in RUNTIME_MODULES:
    try:
        importlib.import_module(name)
    except Exception as exc:
        failed.append(f"{name}: {type(exc).__name__}: {exc}")

dev_missing = []
for name in DEV_MODULES:
    try:
        importlib.import_module(name)
    except Exception as exc:
        dev_missing.append(f"{name}: {type(exc).__name__}")

result = {
    "package": "Learning Workflow",
    "python": python_version,
    "root": str(ROOT),
    "missing_files": missing,
    "failed_imports": failed,
    "dev_missing": dev_missing,
    "status": "PASS" if not missing and not failed else "FAIL",
}
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if result["status"] == "PASS" else 2)
