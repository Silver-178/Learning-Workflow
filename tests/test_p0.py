from datetime import datetime, timezone
from pathlib import Path
import sys
import json
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from route import select, CONFIG
from coach_adapter import paths, bounded, run

def test_default_inactive():
    assert select()["skill"] is None

@pytest.mark.parametrize("workflow", CONFIG["workflows"])
@pytest.mark.parametrize("stage", CONFIG["stage_policy"])
def test_exclusive_route(workflow, stage):
    result = select(workflow, stage)
    assert result["skill"] == CONFIG["workflows"][workflow]
    assert (ROOT/result["skill"]).is_file()
    assert result["strategy"] == CONFIG["stage_policy"][stage]
    assert not result["upstream_autoload"]

@pytest.mark.parametrize("workflow,stage", [("engineering","explain"),("professional-study","both"),(None,"review")])
def test_invalid_route(workflow,stage):
    with pytest.raises(ValueError):
        select(workflow,stage)

def test_authority_pending():
    assert CONFIG["authoritative_state"] == "active-P1"
    assert not CONFIG["global_hooks"] and not CONFIG["auto_model_calls"]
    assert len(list((ROOT/"references").glob("*.md"))) == 2

def test_course_isolation(tmp_path):
    assert paths(tmp_path,"bio") != paths(tmp_path,"chem")
    for invalid in ("../x","a/b","a\\b","CON","C:"):
        with pytest.raises(ValueError):
            paths(tmp_path,invalid)
    with pytest.raises(ValueError):
        bounded(tmp_path,tmp_path.parent/"outside")
    with pytest.raises(ValueError):
        run(tmp_path,"bio","grade",[])

def test_fsrs_smoke():
    from fsrs import Card, Scheduler, Rating
    scheduler = Scheduler(desired_retention=0.9)
    card = Card()
    reviewed, log = scheduler.review_card(card, Rating.Good, datetime.now(timezone.utc))
    assert reviewed.card_id == card.card_id and reviewed.due is not None
    assert log.rating == Rating.Good

def test_pdf_and_coach_fixture(tmp_path, capsys):
    import pypdfium2 as pdfium
    materials, cache = paths(tmp_path,"fixture")
    materials.mkdir(parents=True)
    (materials/"chapter1.txt").write_text("Chapter 1\nA cell membrane is a selectively permeable barrier.\n",encoding="utf-8")
    doc = pdfium.PdfDocument.new()
    doc.new_page(200,200).close()
    doc.save(materials/"blank.pdf")
    doc.close()
    assert run(tmp_path,"fixture","setup",[]) == 0
    assert (cache/"study_state.json").is_file()
    assert (cache/"last_workspace").is_file()
    assert run(tmp_path,"fixture","ask",["membrane"]) == 0
    assert "chapter1.txt" in capsys.readouterr().out
    assert run(tmp_path,"fixture","figure",["blank.pdf","1"]) == 0
    assert any(cache.rglob("*.png"))
    state = json.loads((cache/"study_state.json").read_text(encoding="utf-8"))
    assert state["history"] == [] and state["mistakes"] == []
    with pytest.raises(ValueError):
        run(tmp_path,"fixture","setup",[])


def test_foreign_cache_rejected(tmp_path):
    materials, cache = paths(tmp_path,"fixture")
    materials.mkdir(parents=True)
    cache.mkdir(parents=True)
    (cache/"study_state.json").write_text(json.dumps({"materials": str(tmp_path/"other")}), encoding="utf-8")
    with pytest.raises(ValueError,match="root mismatch"):
        run(tmp_path,"fixture","ask",["test"])

