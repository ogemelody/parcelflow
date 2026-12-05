from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

from airflow.decorators import dag, get_current_context, task
from airflow.exceptions import AirflowFailException

from parcelflow.application.planning_service import create_and_persist_flagship_plan
from parcelflow.ingestion.dlt_pipeline import run_receipt_ingestion
from parcelflow.monitoring.quality_gate import (
    assert_quality_gate,
    evaluate_ingestion_quality,
    load_thresholds,
)
from parcelflow.orchestration.failure_policy import FailureDisposition, classify_failure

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
    params={
        "source_file": "warehouse_receipts_flagship.csv",
        "contract_file": "spring_gds_receipts_v1.yml",
    },
    tags=["parcelflow", "inventory", "synthetic"],
)
def parcelflow_flagship():
    @task
    def ingest() -> dict[str, int | str | bool | None]:
        context = get_current_context()
        source_name = Path(str(context["params"]["source_file"])).name
        contract_name = Path(str(context["params"]["contract_file"])).name
        try:
            summary = run_receipt_ingestion(
                source_path=ROOT / "data" / "input" / source_name,
                contract_path=ROOT / "config" / "providers" / contract_name,
                archive_directory=ROOT / "data" / "raw" / "archive",
                database_path=DATABASE_PATH,
            )
        except Exception as error:
            if classify_failure(error) is FailureDisposition.FAIL_FAST:
                raise AirflowFailException(str(error)) from error
            raise
        return {
            "run_id": summary.ingestion_run_id,
            "received_units": summary.received_units,
            "accepted_units": summary.accepted_units,
            "quarantined_units": summary.quarantined_units,
            "correction_records": summary.correction_records,
            "source_max_received_at": (
                summary.source_max_received_at.isoformat()
                if summary.source_max_received_at
                else None
            ),
            "completed_at": summary.completed_at.isoformat(),
            "replay": summary.archive_already_existed,
        }

    @task
    def quality_gate(summary: dict[str, int | str | bool | None]) -> dict[str, object]:
        source_time = summary["source_max_received_at"]
        gate_input = SimpleNamespace(
            received_units=summary["received_units"],
            accepted_units=summary["accepted_units"],
            quarantined_units=summary["quarantined_units"],
            correction_records=summary["correction_records"],
            source_max_received_at=(
                datetime.fromisoformat(str(source_time)) if source_time else None
            ),
        )
        result = evaluate_ingestion_quality(
            gate_input,
            load_thresholds(ROOT / "config" / "monitoring.yml"),
            evaluated_at=datetime.fromisoformat(str(summary["completed_at"])),
        )
        try:
            assert_quality_gate(result)
        except Exception as error:
            raise AirflowFailException(str(error)) from error
        return {"status": result.status, "reasons": list(result.reasons)}

    @task
    def build_and_test_models(_: dict[str, object]) -> None:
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
    gate_result = quality_gate(ingestion_result)
    model_build = build_and_test_models(gate_result)
    model_build >> publish_plan()


parcelflow_flagship()

