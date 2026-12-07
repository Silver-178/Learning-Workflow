"""P0-only bounded document access. Not a learning-state writer or a security sandbox."""
from pathlib import Path
import argparse
import json
import re
import sys

from safe_paths import bounded

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "upstream" / "exam-cram-coach" / "skills" / "universal-exam-cram-coach"
ALLOWED = {"setup", "ask", "chapter", "page", "figure"}

def normalize_course_id(course):
    if not isinstance(course, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", course):
        raise ValueError("invalid course ID")
    if course.upper().split(".")[0] in {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}:
        raise ValueError("reserved course ID")
    return course.lower()

def paths(root, course):
    course = normalize_course_id(course)
    return (bounded(root, root/"data"/"professional"/course/"materials"),
            bounded(root, root/"data"/"coach-cache"/course))


def workspace_pointer(root, course):
    """Where the vendored coach keeps its "last workspace" pointer.

    Always inside the project: the vendored CLI default is the user's home
    directory, which this package must never write to.
    """
    course = normalize_course_id(course)
    base = Path(root).resolve()/"data"/"coach-cache"/course
    return bounded(Path(root).resolve(), base)/"last_workspace"

def run(root, course, command, args):
    if command not in ALLOWED:
        raise ValueError("command not allowed")
    materials, cache = paths(root, course)
    if not materials.is_dir():
        raise ValueError("course materials missing")
    for base in (materials, cache):
        if base.exists():
            for entry in base.rglob("*"):
                bounded(root, entry)
    if command == "setup":
        if args or cache.exists():
            raise ValueError("setup only for new course cache")
        cache.mkdir(parents=True)
        argv = [str(materials), "--profile", "small"]
    else:
        if not (cache/"study_state.json").is_file():
            raise ValueError("initialize cache first")
        state = json.loads((cache/"study_state.json").read_text(encoding="utf-8"))
        if Path(state["materials"]).resolve() != materials:
            raise ValueError("cache material root mismatch")
        if command == "ask" and len(args) == 1:
            argv = ["--", args[0]]
        elif command == "chapter" and len(args) in (1, 2):
            argv = [str(int(args[0]))] + (["--part", str(int(args[1]))] if len(args)==2 else [])
        elif command in {"page", "figure"} and len(args)==2:
            source = bounded(materials, materials/args[0])
            if not source.is_file() or int(args[1]) < 1:
                raise ValueError("invalid source or page")
            argv = [source.relative_to(materials).as_posix(), str(int(args[1]))]
        else:
            raise ValueError("invalid command arguments")
    # Explicit workspace, process-local pointer; no writes to user home.
    sys.path.insert(0, str(UPSTREAM))
    from coach import cli
    cli.POINTER = str(workspace_pointer(root, course))
    cli._SHOWN.clear()
    return cli.main(["-w", str(cache), command, *argv])

def main():
    p = argparse.ArgumentParser()
    p.add_argument("course")
    p.add_argument("command", choices=sorted(ALLOWED))
    p.add_argument("args", nargs="*")
    a = p.parse_args()
    return run(ROOT, a.course, a.command, a.args)

if __name__ == "__main__":
    raise SystemExit(main())
