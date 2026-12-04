from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow.decorators import dag, task

from parcelflow.application.planning_service import create_and_persist_flagship_plan
from parcelflow.ingestion.dlt_pipeline import run_receipt_ingestion


ROOT = Path(os.environ.get("PARCELFLOW_ROOT", Path(__file__).resolve().parents[2]))
DATABASE_PATH = ROOT / "data" / "warehouse" / "parcelflow.duckdb"


@dag(
    dag_id="parcelflow_flagship",
    schedule=None,
    start_date=datetime(2026, 12, 1),
    catchup=False,
    default_args={
        "owner": "parcelflow",
        "retries": 2,
        "retry_delay": timedelta(minutes=2),
        "execution_timeout": timedelta(minutes=10),
    },
    tags=["parcelflow", "inventory", "synthetic"],
)
def parcelflow_flagship():
    @task
    def ingest() -> dict[str, int | str | bool]:
        summary = run_receipt_ingestion(
            source_path=ROOT / "data" / "input" / "warehouse_receipts_flagship.csv",
            contract_path=ROOT / "config" / "providers" / "spring_gds_receipts_v1.yml",
            archive_directory=ROOT / "data" / "raw" / "archive",
            database_path=DATABASE_PATH,
        )
        return {
            "run_id": summary.ingestion_run_id,
            "received_units": summary.received_units,
            "accepted_units": summary.accepted_units,
            "quarantined_units": summary.quarantined_units,
            "replay": summary.archive_already_existed,
        }

    @task
    def build_and_test_models(_: dict[str, int | str | bool]) -> None:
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

    @task
    def publish_plan() -> dict[str, int | str]:
        plan = create_and_persist_flagship_plan(DATABASE_PATH)
        return {
            "plan_id": plan.plan_id,
            "recommended_parcels": plan.recommended_parcels,
            "binding_constraint": plan.binding_constraint,
        }

    ingestion_result = ingest()
    model_build = build_and_test_models(ingestion_result)
    model_build >> publish_plan()


parcelflow_flagship()

