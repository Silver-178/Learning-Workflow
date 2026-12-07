"""Explicit project-local selection only; never dispatches a model or other Skill."""
from pathlib import Path
import argparse
import json

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT/"shared"/"routing.json").read_text(encoding="utf-8-sig"))

def select(workflow=None, stage=None):
    if workflow is None:
        if stage is not None:
            raise ValueError("stage requires explicit workflow")
        return {"workflow": None, "skill": None, "strategy": None}
    if workflow not in CONFIG["workflows"] or stage not in CONFIG["stage_policy"]:
        raise ValueError("invalid workflow or stage")
    return {"workflow": workflow, "skill": CONFIG["workflows"][workflow],
            "strategy": CONFIG["stage_policy"][stage], "upstream_autoload": False}

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--workflow", choices=CONFIG["workflows"])
    p.add_argument("--stage", choices=CONFIG["stage_policy"])
    a = p.parse_args()
    print(json.dumps(select(a.workflow, a.stage), ensure_ascii=True))
