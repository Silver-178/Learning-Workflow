"""V0.2.0 end-to-end integration tests across all three material modes and documentation contracts."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 14, tzinfo=timezone.utc)

    def __call__(self):
        return self.t

    def advance(self, **kw):
        self.t += timedelta(**kw)


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "workspace"
    (root / "scripts").mkdir(parents=True)
    for source in sorted((ROOT / "scripts").glob("*.py")):
        shutil.copyfile(source, root / "scripts" / source.name)
    (root / "SKILL.md").write_text("---\nname: learning-workflow\ndescription: fixture\n---\n", encoding="utf-8")
    shutil.copytree(ROOT / "memory" / "templates", root / "memory" / "templates")
    return root


def test_e2e_no_materials_autonomous_study_loop(workspace):
    from course_plan import align, save_plan
    from onboarding import save as save_onboarding
    from output_quality import check_output
    from study import Study
    from onboarding import save_schedule

    # 1. Onboarding in no-materials mode
    save_onboarding(workspace, {
        "practice": "regular",
        "question_style": "short fill and derivations",
        "materials": "no_materials; authoritative external docs + cross-checked courses",
        "lecture_output": "Obsidian Markdown",
        "assessment_output": "Markdown",
    }, confirmed=True, kind="professional", course="linear-algebra")

    # 2. Build authoritative Course Master Plan
    save_plan(workspace, "professional", "linear-algebra", {
        "material_mode": "no_materials",
        "output_target": "obsidian",
        "goals": {
            "objective": "Master vector spaces and eigenvalues",
            "learner_level": "first-year undergrad",
            "time_budget": "4 hours/week",
            "exam_scope": "Basis, dimension, eigenvalues",
            "target_date": "2027-02-01",
        },
        "materials": [],
        "external_sources": [
            {
                "id": "mit_1806",
                "title": "MIT 18.06 Linear Algebra",
                "source_type": "university-course",
                "url": "https://ocw.mit.edu/courses/18-06-linear-algebra-spring-2010/",
                "cross_checked": True,
                "verification": "cross-checked",
                "retrieved_at": "2026-12-14",
                "covers_concepts": ["basis", "eigen"],
                "summary": "Strang MIT 18.06 syllabus covering basis, dimension, and eigenvalues.",
            }
        ],
        "knowledge_map": [
            {"unit": "U1", "title": "Basis and Dimension", "order": 1, "prerequisites": [],
             "concepts": ["basis"], "priority": "core", "in_exam_scope": True, "source_refs": ["mit_1806"]},
            {"unit": "U2", "title": "Eigenvalues", "order": 2, "prerequisites": ["U1"],
             "concepts": ["eigen"], "priority": "core", "in_exam_scope": True, "source_refs": ["mit_1806"]},
        ],
        "knowledge_claims": [
            {"id": "cl1", "concept": "basis", "statement": "A basis is a linearly independent spanning set.",
             "epistemic_status": "verified", "source_refs": ["mit_1806"]},
        ],
    })

    # 3. Pre-task alignment
    pre = align(workspace, "professional", "linear-algebra")
    assert pre["aligned"] is True
    assert pre["effective"]["output_target"] == "obsidian"

    # 4. Full study.py teaching, freeze, submit, grade, remedy, variant, delayed, FSRS loop
    save_schedule(workspace, "professional", "linear-algebra", "day", confirmed=True)
    clock = Clock()
    st = Study(workspace, "professional", "linear-algebra", clock)
    try:
        st.concept({"id": "basis", "title": "Basis and Dimension", "prerequisites": []})
        st.concept({"id": "eigen", "title": "Eigenvalues", "prerequisites": ["basis"]})

        st.freeze({
            "id": "q1", "concept": "basis", "prompt": "What two properties define a basis?",
            "source": {
                "kind": "external", "reference": "MIT 18.06 Lecture 9",
                "url": "https://ocw.mit.edu/courses/18-06-linear-algebra-spring-2010/",
                "source_type": "university-course", "verification": "cross-checked", "source_id": "mit_1806",
            },
            "type": "fill", "role": "basic", "answers": ["linearly independent and spanning"], "recall": True,
        })
        st.submit({"id": "a1", "question": "q1", "answer": "only orthogonal", "assistance": "solo", "confirmed": True})
        assert st.grade("a1")["grade"]["passed"] is False
        st.remedy("a1", {"diagnosis": "confused orthogonality with basis definition", "plan": "review span + independence", "tags": ["concept"]})

        clock.advance(seconds=5)
        st.freeze({
            "id": "v1", "concept": "basis", "prompt": "Why does a spanning set need independence to be a basis?",
            "source": {
                "kind": "external", "reference": "MIT 18.06 Lecture 9",
                "url": "https://ocw.mit.edu/courses/18-06-linear-algebra-spring-2010/",
                "source_type": "university-course", "verification": "cross-checked", "source_id": "mit_1806",
            },
            "type": "fill", "role": "variant", "variant_of": "q1",
            "answers": ["linearly independent and spanning"], "recall": True,
        })
        st.submit({"id": "a2", "question": "v1", "answer": "linearly independent and spanning", "assistance": "solo", "confirmed": True})
        assert st.grade("a2")["grade"]["passed"] is True

        clock.advance(days=1, minutes=5)
        st.freeze({
            "id": "d1", "concept": "basis", "prompt": "State both conditions for a vector set to form a basis.",
            "source": {
                "kind": "external", "reference": "MIT 18.06 Lecture 9",
                "url": "https://ocw.mit.edu/courses/18-06-linear-algebra-spring-2010/",
                "source_type": "university-course", "verification": "cross-checked", "source_id": "mit_1806",
            },
            "type": "fill", "role": "delayed", "variant_of": "q1",
            "answers": ["linearly independent and spanning"], "recall": True, "review_item": "q1",
        })
        st.submit({"id": "a3", "question": "d1", "answer": "linearly independent and spanning", "assistance": "solo", "confirmed": True})
        assert st.grade("a3")["grade"]["passed"] is True
        assert st.report()["mistakes"][0]["status"] == "closed"
        assert st.report()["review_items"]["q1"]["reviews"]
    finally:
        st.close()

    # 5. Write Obsidian handout and verify via real file read-back
    out_dir = workspace / "data" / "professional" / "linear-algebra" / "outputs"
    out_dir.mkdir(parents=True)
    handout = out_dir / "unit1_basis.md"
    handout.write_text(
        "# Basis and Dimension\n\n> [!important] 重点\n> A basis is a linearly independent spanning set.\n\n"
        "来源：MIT 18.06 (https://ocw.mit.edu/courses/18-06-linear-algebra-spring-2010/)\n",
        encoding="utf-8",
    )
    qc = check_output(workspace, {
        "file": "data/professional/linear-algebra/outputs/unit1_basis.md",
        "concepts": ["basis"],
    }, kind="professional", course="linear-algebra")
    assert qc["ok"] is True, qc["errors"]
    assert qc["platform"] == "obsidian"


def test_e2e_partial_and_with_materials_and_isolation(workspace):
    from course_plan import align, save_plan
    from output_quality import check_output
    from study import Study

    # Partial materials in programming workflow
    mat_dir = workspace / "data" / "programming" / "py-async" / "materials"
    mat_dir.mkdir(parents=True)
    (mat_dir / "notes.md").write_text("# Asyncio Intro\n", encoding="utf-8")

    save_plan(workspace, "programming", "py-async", {
        "material_mode": "partial_materials",
        "output_target": "markdown",
        "goals": {"objective": "Learn Python asyncio", "exam_scope": "Tasks and event loop"},
        "materials": [{"id": "notes", "title": "Class Notes", "kind": "notes", "path": "data/programming/py-async/materials/notes.md"}],
        "external_sources": [{
            "id": "pydocs", "title": "Python asyncio docs", "source_type": "official-docs",
            "url": "https://docs.python.org/3/library/asyncio.html", "cross_checked": True,
            "verification": "verified", "covers_concepts": ["tasks"], "summary": "Official asyncio documentation.",
        }],
        "knowledge_map": [{
            "unit": "U1", "title": "Tasks", "order": 1, "prerequisites": [],
            "concepts": ["tasks"], "priority": "core", "in_exam_scope": True, "source_refs": ["notes", "pydocs"],
        }],
        "gaps": [{"id": "g1", "concept": "tasks", "description": "Notes omit TaskGroup", "status": "supplemented", "filled_by": ["pydocs"]}],
    })
    assert align(workspace, "programming", "py-async")["aligned"] is True

    # Isolation: another course sees no master plan
    other_align = align(workspace, "programming", "other-course")
    assert other_align["has_master_plan"] is False

    # Existing course without master plan still runs Study.plan() unchanged
    st = Study(workspace, "programming", "other-course", Clock())
    try:
        st.concept({"id": "c1", "title": "Variables"})
        p = st.plan({"minutes": 30})
        assert p["tasks"][0]["concept"] == "c1"
    finally:
        st.close()

    # Markdown output check passes with source
    md_out = workspace / "data" / "programming" / "py-async" / "outputs" / "tasks.md"
    md_out.parent.mkdir(parents=True)
    md_out.write_text("# Asyncio Tasks\n\nUse `asyncio.create_task()`.\n\nSource: https://docs.python.org/3/library/asyncio.html\n", encoding="utf-8")
    assert check_output(workspace, {"file": "data/programming/py-async/outputs/tasks.md", "concepts": ["tasks"]}, kind="programming", course="py-async")["ok"] is True


def test_v020_shared_specs_and_docs_present():
    assert (ROOT / "shared" / "autonomous-study.md").is_file()
    assert (ROOT / "shared" / "output-standards.md").is_file()
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert "shared/autonomous-study.md" in skill
    assert "shared/output-standards.md" in skill
    assert "align" in skill
    assert "check-output" in skill
