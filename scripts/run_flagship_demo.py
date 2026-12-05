from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

from parcelflow.application.planning_service import create_and_persist_flagship_plan
from parcelflow.ingestion.dlt_pipeline import run_receipt_ingestion

ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = ROOT / "data" / "warehouse" / "parcelflow.duckdb"


def run_demo() -> dict[str, object]:
    ingestion = run_receipt_ingestion(
        source_path=ROOT / "data" / "input" / "warehouse_receipts_flagship.csv",
        contract_path=ROOT / "config" / "providers" / "spring_gds_receipts_v1.yml",
        archive_directory=ROOT / "data" / "raw" / "archive",
        database_path=DATABASE_PATH,
    )
    second_provider_ingestion = run_receipt_ingestion(
        source_path=ROOT / "data" / "input" / "northstar_receipts.csv",
        contract_path=ROOT / "config" / "providers" / "northstar_receipts_v1.yml",
        archive_directory=ROOT / "data" / "raw" / "archive",
        database_path=DATABASE_PATH,
    )
    environment = os.environ.copy()
    environment["PARCELFLOW_DB_PATH"] = str(DATABASE_PATH)
    subprocess.run(
        [
            str(Path(sys.executable).parent / "dbt"),
            "build",
            "--project-dir",
            str(ROOT / "dbt"),
            "--profiles-dir",
            str(ROOT / "dbt"),
        ],
        check=True,
        cwd=ROOT,
        env=environment,
    )
    plan = create_and_persist_flagship_plan(DATABASE_PATH)
    return {
        "ingestion": asdict(ingestion),
        "second_provider_ingestion": asdict(second_provider_ingestion),
        "plan": asdict(plan),
    }


def _json_default(value: object) -> str:
    if isinstance(value, (datetime, date, Path)):
        return str(value)
    raise TypeError(f"Cannot serialize {type(value).__name__}")


if __name__ == "__main__":
    print(json.dumps(run_demo(), indent=2, default=_json_default))

