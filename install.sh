#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

PYTHON_BIN="${PYTHON_BIN:-python3}"

# Single source of truth for the supported interpreter range.
# Keep this in sync with scripts/version_floor.py; do not duplicate the check.
"$PYTHON_BIN" -B scripts/version_floor.py

SKIP_TESTS=0
for arg in "$@"; do
  case "$arg" in
    --skip-tests|-SkipTests) SKIP_TESTS=1 ;;
  esac
done

if [ ! -x ".venv/bin/python" ]; then
  "$PYTHON_BIN" -m venv .venv
fi

.venv/bin/python -m pip install --disable-pip-version-check -r requirements.lock

if [ "$SKIP_TESTS" -eq 0 ]; then
  # The installer verifies itself, so test tooling is installed here too.
  .venv/bin/python -m pip install --disable-pip-version-check -r requirements-dev.lock

  export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
  export PYTHONDONTWRITEBYTECODE=1
  TMP_BASE="$(mktemp -d)"
  trap 'rm -rf "$TMP_BASE"' EXIT
  .venv/bin/python -B -m pytest -q tests --basetemp "$TMP_BASE" -p no:cacheprovider
fi

.venv/bin/python -m pip check
.venv/bin/python -B scripts/doctor.py

echo "Learning Workflow installation, dependency check and doctor completed successfully."
echo "Next: read README.md, then load the root SKILL.md in your learning client."
echo "Ask your agent to set up Learning Workflow; first-use preferences are optional and local."
