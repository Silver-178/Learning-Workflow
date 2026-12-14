"""V0.2.0 tests for single authoritative course master plan, no-materials mode, and 5-point alignment."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import shutil
import subprocess
import sys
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


def run_study(root: Path, *args: str, data=None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(root / "scripts" / "study.py"), *args],
        input=None if data is None else json.dumps(data, ensure_ascii=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=root,
        timeout=20,
    )


def _no_materials_plan(**overrides) -> dict:
    plan = {
        "material_mode": "no_materials",
        "output_target": "obsidian",
        "goals": {
            "objective": "Master thermodynamics fundamentals and cycle analysis",
            "learner_level": "undergraduate",
            "time_budget": "6 hours/week",
            "exam_scope": "First law, second law, entropy, Carnot and Rankine cycles",
            "assessment_requirements": "Derivations and numerical problem solving",
            "target_date": "2027-01-20",
        },
        "materials": [],
        "external_sources": [
            {
                "id": "mit_thermo",
                "title": "MIT OCW 2.005 Thermal-Fluids Engineering",
                "source_type": "university-course",
                "url": "https://ocw.mit.edu/courses/2-005/",
                "cross_checked": True,
                "verification": "cross-checked",
                "retrieved_at": "2026-12-14",
                "covers_concepts": ["first_law", "entropy"],
                "summary": "Core undergraduate thermodynamics syllabus covering closed/open first law and entropy.",
            },
            {
                "id": "nist_webbook",
                "title": "NIST Chemistry WebBook",
                "source_type": "reference",
                "url": "https://webbook.nist.gov/chemistry/",
                "cross_checked": True,
                "verification": "verified",
                "retrieved_at": "2026-12-14",
                "covers_concepts": ["first_law"],
                "summary": "Reference thermophysical property data.",
            },
        ],
        "knowledge_map": [
            {
                "unit": "U1",
                "title": "First Law and Energy Conservation",
                "order": 1,
                "prerequisites": [],
                "concepts": ["first_law"],
                "priority": "core",
                "in_exam_scope": True,
                "source_refs": ["mit_thermo", "nist_webbook"],
            },
            {
                "unit": "U2",
                "title": "Second Law and Entropy",
                "order": 2,
                "prerequisites": ["U1"],
                "concepts": ["entropy"],
                "priority": "core",
                "in_exam_scope": True,
                "source_refs": ["mit_thermo"],
            },
        ],
        "knowledge_claims": [
            {
                "id": "cl1",
                "concept": "first_law",
                "statement": "For a closed system, dU = delta Q - delta W under sign convention.",
                "epistemic_status": "verified",
                "source_refs": ["mit_thermo", "nist_webbook"],
            },
            {
                "id": "cl2",
                "concept": "entropy",
                "statement": "Sign convention for work varies between physics and engineering textbooks.",
                "epistemic_status": "disputed",
                "source_refs": ["mit_thermo"],
            },
        ],
        "conflicts": [],
        "gaps": [],
    }
    plan.update(overrides)
    return plan


def test_three_material_modes_validation(workspace):
    from course_plan import save_plan, validate_plan

    # 1. no_materials valid
    saved = save_plan(workspace, "professional", "thermo", _no_materials_plan())
    assert saved["revision"] == 1
    assert saved["material_mode"] == "no_materials"

    # no_materials rejects local materials or missing external_sources
    with pytest.raises(ValueError):
        validate_plan(workspace, "professional", "thermo", _no_materials_plan(
            materials=[{"id": "m1", "title": "Ch1", "kind": "pdf"}]
        ))
    with pytest.raises(ValueError):
        validate_plan(workspace, "professional", "thermo", _no_materials_plan(external_sources=[]))

    # external_source requires url or locator
    bad_ext = dict(_no_materials_plan()["external_sources"][0])
    bad_ext.pop("url")
    with pytest.raises(ValueError):
        validate_plan(workspace, "professional", "thermo", _no_materials_plan(external_sources=[bad_ext]))

    # 2. with_materials requires >= 1 local material and validates path within course materials
    mat_dir = workspace / "data" / "professional" / "bio" / "materials"
    mat_dir.mkdir(parents=True)
    (mat_dir / "ch1.pdf").write_bytes(b"%PDF-1.4")

    with_mat = {
        "material_mode": "with_materials",
        "goals": {"objective": "Learn cell biology", "exam_scope": "Ch1"},
        "materials": [
            {"id": "ch1", "title": "Chapter 1", "kind": "pdf",
             "path": "data/professional/bio/materials/ch1.pdf", "authority": "primary"}
        ],
        "knowledge_map": [
            {"unit": "U1", "title": "Membrane", "order": 1, "prerequisites": [],
             "concepts": ["membrane"], "priority": "core", "in_exam_scope": True, "source_refs": ["ch1"]}
        ],
    }
    res = save_plan(workspace, "professional", "bio", with_mat)
    assert res["material_mode"] == "with_materials"

    with pytest.raises(ValueError):
        validate_plan(workspace, "professional", "bio", {**with_mat, "materials": []})

    # Path escaping course materials must be refused
    with pytest.raises(ValueError):
        validate_plan(workspace, "professional", "bio", {
            **with_mat,
            "materials": [{"id": "ch1", "title": "Escape", "kind": "pdf", "path": "SKILL.md"}],
        })

    # 3. partial_materials requires >=1 local material AND (>=1 external_sources OR >=1 open/supplemented gap)
    with pytest.raises(ValueError):
        validate_plan(workspace, "professional", "bio", {
            **with_mat, "material_mode": "partial_materials", "external_sources": [], "gaps": []
        })

    partial = {
        **with_mat,
        "material_mode": "partial_materials",
        "external_sources": [
            {"id": "ext1", "title": "NCBI Bookshelf", "source_type": "official-docs",
             "url": "https://www.ncbi.nlm.nih.gov/books/", "cross_checked": True,
             "verification": "verified", "summary": "Supplement on ion channels."}
        ],
        "gaps": [
            {"id": "g1", "concept": "membrane", "description": "Missing active transport slides",
             "status": "supplemented", "filled_by": ["ext1"]}
        ],
    }
    assert validate_plan(workspace, "professional", "bio", partial)["material_mode"] == "partial_materials"


def test_epistemic_claims_require_sources_for_verified(workspace):
    from course_plan import validate_plan

    plan = _no_materials_plan(knowledge_claims=[
        {"id": "cl1", "concept": "first_law", "statement": "Model memory claim",
         "epistemic_status": "verified", "source_refs": []}
    ])
    with pytest.raises(ValueError, match="source"):
        validate_plan(workspace, "professional", "thermo", plan)

    # Inferred claim without source_refs is allowed (distinct from verified)
    inferred_ok = _no_materials_plan(knowledge_claims=[
        {"id": "cl1", "concept": "first_law", "statement": "Reasonable bridge inference",
         "epistemic_status": "inferred", "source_refs": []}
    ])
    assert validate_plan(workspace, "professional", "thermo", inferred_ok)["knowledge_claims"][0]["epistemic_status"] == "inferred"


def test_knowledge_map_detects_cycles_duplicates_and_bad_refs(workspace):
    from course_plan import validate_plan

    # Cycle U1 -> U2 -> U1
    cyclic = _no_materials_plan()
    cyclic["knowledge_map"][0]["prerequisites"] = ["U2"]
    with pytest.raises(ValueError, match="cycle"):
        validate_plan(workspace, "professional", "thermo", cyclic)

    # Duplicate concept across units
    dup_concept = _no_materials_plan()
    dup_concept["knowledge_map"][1]["concepts"] = ["first_law"]
    with pytest.raises(ValueError, match="concept"):
        validate_plan(workspace, "professional", "thermo", dup_concept)

    # Unknown prerequisite unit
    bad_pre = _no_materials_plan()
    bad_pre["knowledge_map"][1]["prerequisites"] = ["U99"]
    with pytest.raises(ValueError, match="prerequisite"):
        validate_plan(workspace, "professional", "thermo", bad_pre)


def test_scope_change_guard_and_idempotency(workspace):
    from course_plan import save_plan

    p1 = save_plan(workspace, "professional", "thermo", _no_materials_plan())
    assert p1["revision"] == 1

    # Identical save is idempotent without bumping revision
    p1_again = save_plan(workspace, "professional", "thermo", _no_materials_plan())
    assert p1_again["revision"] == 1

    # Changing protected goal / exam_scope / material_mode without allow_scope_change fails
    changed_scope = _no_materials_plan()
    changed_scope["goals"]["exam_scope"] = "Only first law"
    with pytest.raises(ValueError, match="allow_scope_change|scope"):
        save_plan(workspace, "professional", "thermo", changed_scope)

    # Explicit confirmation succeeds and increments revision
    p2 = save_plan(workspace, "professional", "thermo", changed_scope, allow_scope_change=True)
    assert p2["revision"] == 2

    # Non-scope refinement (adding a gap/external source) succeeds without allow_scope_change
    refined = dict(changed_scope)
    refined["gaps"] = [{"id": "g1", "concept": "entropy", "description": "Need worked examples", "status": "open"}]
    p3 = save_plan(workspace, "professional", "thermo", refined)
    assert p3["revision"] == 3


def test_align_precedence_conflicts_and_read_only_guarantee(workspace):
    from course_plan import align, save_plan
    from onboarding import save as save_onboarding

    # Set global defaults
    save_onboarding(workspace, {
        "practice": "regular",
        "lecture_output": "Markdown",
        "assessment_output": "Markdown",
    }, confirmed=True)
    # Set course preferences overriding lecture_output
    save_onboarding(workspace, {
        "practice": "on_request",
        "lecture_output": "Word DOCX",
    }, confirmed=True, kind="professional", course="thermo")

    plan = _no_materials_plan(
        output_target="obsidian",
        conflicts=[{
            "id": "conf1",
            "kind": "material_conflict",
            "sources": ["mit_thermo", "nist_webbook"],
            "description": "Sign convention for work differs.",
            "status": "open",
        }],
        gaps=[{
            "id": "gap1",
            "concept": "entropy",
            "description": "Need Rankine cycle numerical problems.",
            "status": "open",
        }],
    )
    save_plan(workspace, "professional", "thermo", plan)

    # Create an undeclared file on disk in materials/ to test mode contradiction & drift detection
    mat_dir = workspace / "data" / "professional" / "thermo" / "materials"
    mat_dir.mkdir(parents=True)
    (mat_dir / "slides.pdf").write_bytes(b"%PDF")

    # Align must NOT create study.sqlite3
    res = align(workspace, "professional", "thermo", request_overrides={"output_target": "plain_text"})
    assert not (workspace / "data" / "professional" / "thermo" / "study.sqlite3").exists()

    # Check 5-tier precedence: request > course_config > master_plan > global_defaults > workflow_defaults
    assert res["effective"]["output_target"] == "plain_text"
    assert res["effective_sources"]["output_target"] == "request"
    assert res["effective"]["practice"] == "on_request"
    assert res["effective_sources"]["practice"] == "course_config"
    assert res["effective"]["assessment_output"] == "Markdown"
    assert res["effective_sources"]["assessment_output"] == "global_defaults"

    # Without request override, course_config ("Word DOCX") overrides master_plan ("obsidian")
    res2 = align(workspace, "professional", "thermo")
    assert res2["effective"]["output_target"] == "word"
    assert res2["effective_sources"]["output_target"] == "course_config"

    # Diagnostics catch open conflicts, open gaps, and mode contradiction
    assert res2["aligned"] is False
    assert len(res2["diagnostics"]["open_conflicts"]) == 1
    assert len(res2["diagnostics"]["open_gaps"]) == 1
    assert res2["diagnostics"]["material_drift"]["mode_contradiction"] is True
    assert "slides.pdf" in res2["diagnostics"]["material_drift"]["undeclared_on_disk"]


def test_study_external_source_and_knowledge_map_ordering(workspace):
    from course_plan import save_plan
    from study import Study

    plan = _no_materials_plan()
    # Make z_first come BEFORE a_second in knowledge_map order (reverse of alphabetical!)
    plan["external_sources"][0]["covers_concepts"] = ["z_first", "a_second", "m_extra"]
    plan["knowledge_map"] = [
        {"unit": "U1", "title": "Basics", "order": 1, "prerequisites": [],
         "concepts": ["z_first"], "priority": "core", "in_exam_scope": True, "source_refs": ["mit_thermo"]},
        {"unit": "U2", "title": "Advanced", "order": 2, "prerequisites": ["U1"],
         "concepts": ["a_second"], "priority": "standard", "in_exam_scope": False, "source_refs": ["mit_thermo"]},
        {"unit": "U3", "title": "Optional", "order": 3, "prerequisites": ["U1"],
         "concepts": ["m_extra"], "priority": "core", "in_exam_scope": True, "source_refs": ["mit_thermo"]},
    ]
    plan["knowledge_claims"] = []
    save_plan(workspace, "professional", "thermo", plan)

    st = Study(workspace, "professional", "thermo", Clock())
    try:
        st.concept({"id": "a_second", "title": "Second concept", "prerequisites": ["z_first"]}) if False else None
        st.concept({"id": "z_first", "title": "First concept", "prerequisites": []})
        st.concept({"id": "a_second", "title": "Second concept", "prerequisites": ["z_first"]})
        st.concept({"id": "m_extra", "title": "Extra core concept", "prerequisites": ["z_first"]})

        # External source validation in freeze
        with pytest.raises(ValueError):
            st.freeze({
                "id": "q_bad", "concept": "z_first", "prompt": "No provenance",
                "source": {"kind": "external", "reference": "MIT OCW", "verification": "verified"},
                "type": "fill", "role": "basic", "answers": ["x"],
            })
        with pytest.raises(ValueError):
            st.freeze({
                "id": "q_disp", "concept": "z_first", "prompt": "Disputed source",
                "source": {"kind": "external", "reference": "Blog", "url": "https://example.org", "verification": "disputed"},
                "type": "fill", "role": "basic", "answers": ["x"],
            })

        pub = st.freeze({
            "id": "q1", "concept": "z_first", "prompt": "State the closed-system first law.",
            "source": {
                "kind": "external",
                "reference": "MIT OCW 2.005",
                "url": "https://ocw.mit.edu/courses/2-005/",
                "source_type": "university-course",
                "verification": "cross-checked",
                "retrieved_at": "2026-12-14",
                "source_id": "mit_thermo",
            },
            "type": "fill", "role": "basic", "answers": ["dU = Q - W"], "recall": True,
        })
        assert pub["source"]["kind"] == "external"

        # Normal plan orders concepts by knowledge_map order (z_first -> a_second -> m_extra)
        normal = st.plan({"minutes": 60})
        explain_concepts = [t["concept"] for t in normal["tasks"] if t["action"] in {"explain", "independent-basic-practice"}]
        assert explain_concepts == ["z_first", "a_second", "m_extra"]

        # Exam mode without explicit priority_concepts prioritizes in-exam-scope core concepts (z_first, m_extra before a_second)
        exam = st.plan({"mode": "exam", "minutes": 60})
        exam_concepts = [t["concept"] for t in exam["tasks"] if t["action"] in {"explain", "independent-basic-practice"}]
        assert exam_concepts.index("m_extra") < exam_concepts.index("a_second")
    finally:
        st.close()


def test_study_cli_master_plan_and_align(workspace):
    res = run_study(workspace, "professional", "thermo", "master-plan", "--input", "-", data=_no_materials_plan())
    assert res.returncode == 0, res.stderr
    saved = json.loads(res.stdout)
    assert saved["revision"] == 1

    res_align = run_study(workspace, "professional", "thermo", "align")
    assert res_align.returncode == 0, res_align.stderr
    aligned = json.loads(res_align.stdout)
    assert aligned["has_master_plan"] is True
    assert aligned["effective"]["output_target"] == "obsidian"
