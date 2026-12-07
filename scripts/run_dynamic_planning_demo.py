from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

from run_flagship_demo import DATABASE_PATH, run_demo

from parcelflow.application.dynamic_planning_service import create_and_persist_dynamic_plan


def run_dynamic_demo() -> dict[str, object]:
    pipeline = run_demo()
    dynamic_plan = create_and_persist_dynamic_plan(DATABASE_PATH)
    return {
        "pipeline": pipeline,
        "dynamic_plan": asdict(dynamic_plan),
    }


def _json_default(value: object) -> str:
    if isinstance(value, (datetime, date, Path)):
        return str(value)
    raise TypeError(f"Cannot serialize {type(value).__name__}")


if __name__ == "__main__":
    print(json.dumps(run_dynamic_demo(), indent=2, default=_json_default))
