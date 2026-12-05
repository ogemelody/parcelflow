from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

import duckdb

from parcelflow.ingestion.contracts import ContractError
from parcelflow.ingestion.dlt_pipeline import run_receipt_ingestion
from parcelflow.monitoring.quality_gate import evaluate_ingestion_quality, load_thresholds
from parcelflow.orchestration.failure_policy import TransientPipelineError, execute_with_retry

ROOT = Path(__file__).resolve().parents[1]


def run_scenarios() -> dict[str, object]:
    failure_recovery = _demonstrate_failure_recovery()
    with tempfile.TemporaryDirectory(prefix="parcelflow-scenarios-") as temporary_directory:
        workspace = Path(temporary_directory)
        database = workspace / "scenarios.duckdb"
        archive = workspace / "archive"
        original = _ingest(
            "warehouse_receipts_flagship.csv",
            "spring_gds_receipts_v1.yml",
            database,
            archive,
        )
        exact_replay = _ingest(
            "warehouse_receipts_flagship.csv",
            "spring_gds_receipts_v1.yml",
            database,
            archive,
        )
        correction = _ingest(
            "warehouse_receipts_correction_v2.csv",
            "spring_gds_receipts_v2.yml",
            database,
            archive,
        )
        stale_version_rejected = False
        try:
            _ingest(
                "warehouse_receipts_flagship.csv",
                "spring_gds_receipts_v1.yml",
                database,
                archive,
            )
        except ContractError:
            stale_version_rejected = True
        second_provider = _ingest(
            "northstar_receipts.csv",
            "northstar_receipts_v1.yml",
            database,
            archive,
        )
        _run_dbt(database)
        thresholds = load_thresholds(ROOT / "config" / "monitoring.yml")
        health = {
            "original": evaluate_ingestion_quality(
                original, thresholds, evaluated_at=original.completed_at
            ).status,
            "second_provider": evaluate_ingestion_quality(
                second_provider,
                thresholds,
                evaluated_at=second_provider.completed_at,
            ).status,
        }
        with duckdb.connect(str(database), read_only=True) as connection:
            return {
                "providers": connection.execute(
                    "select provider_id, count(*) from raw.warehouse_receipts group by 1 order by 1"
                ).fetchall(),
                "replay": {
                    "archive_reused": exact_replay.archive_already_existed,
                    "current_biscuit_rows": connection.execute(
                        """
                        select count(*) from raw.warehouse_receipts
                        where provider_id = 'SPRING_GDS_SYNTHETIC'
                        """
                    ).fetchone()[0],
                },
                "schema_evolution": {
                    "accepted_contract_version": correction.contract_version,
                    "stale_v1_rejected_after_v2": stale_version_rejected,
                    "change_type": connection.execute(
                        """
                        select schema_change_type from raw.warehouse_receipts
                        where delivery_id = 'DEL-2026-1203' and line_id = '1'
                        """
                    ).fetchone()[0],
                },
                "correction": {
                    "detected_records": correction.correction_records,
                    "history_versions": connection.execute(
                        """
                        select count(*) from raw.receipt_record_history
                        where delivery_id = 'DEL-2026-1203' and line_id = '1'
                        """
                    ).fetchone()[0],
                    "ledger_movements": connection.execute(
                        """
                        select event_type, quantity_eaches
                        from intermediate.int_inventory_receipt_movements
                        where product_id = 'BISCUIT-001'
                        order by payload_version
                        """
                    ).fetchall(),
                },
                "packaging": connection.execute(
                    """
                    select batch_id, quantity_received, unit_of_measure, quantity_eaches
                    from intermediate.int_receipt_history_in_eaches
                    where provider_id = 'NORTHSTAR_SYNTHETIC'
                    order by batch_id
                    """
                ).fetchall(),
                "ledger_balances": connection.execute(
                    """
                    select batch_id, balance_eaches
                    from analytics.mart_inventory_balance
                    where product_id = 'SNACK-002'
                    order by batch_id
                    """
                ).fetchall(),
                "reservation_flow": connection.execute(
                    """
                    select event_type, quantity_eaches, reserved_delta_eaches
                    from analytics.mart_inventory_ledger
                    where product_id = 'SNACK-002' and batch_id = 'LOT-NS-EARLY'
                    order by event_at, event_id
                    """
                ).fetchall(),
                "fefo": connection.execute(
                    """
                    select batch_id, best_before_date, fefo_priority
                    from analytics.mart_fefo_inventory
                    where product_id = 'SNACK-002'
                    order by fefo_priority
                    """
                ).fetchall(),
                "quality_gates": health,
                "failure_recovery": failure_recovery,
            }


def _ingest(source: str, contract: str, database: Path, archive: Path):
    return run_receipt_ingestion(
        source_path=ROOT / "data" / "input" / source,
        contract_path=ROOT / "config" / "providers" / contract,
        archive_directory=archive,
        database_path=database,
    )


def _run_dbt(database: Path) -> None:
    environment = os.environ.copy()
    environment["PARCELFLOW_DB_PATH"] = str(database)
    subprocess.run(
        [
            str(Path(sys.executable).parent / "dbt"),
            "build",
            "--quiet",
            "--project-dir",
            str(ROOT / "dbt"),
            "--profiles-dir",
            str(ROOT / "dbt"),
        ],
        check=True,
        cwd=ROOT,
        env=environment,
    )


def _demonstrate_failure_recovery() -> dict[str, object]:
    transient_attempts = 0

    def transient_operation() -> str:
        nonlocal transient_attempts
        transient_attempts += 1
        if transient_attempts == 1:
            raise TransientPipelineError("simulated temporary warehouse outage")
        return "RECOVERED"

    transient_outcome = execute_with_retry(transient_operation, max_attempts=3)
    fail_fast_attempts = 0

    def deterministic_contract_failure() -> None:
        nonlocal fail_fast_attempts
        fail_fast_attempts += 1
        raise ContractError("simulated unsupported contract")

    try:
        execute_with_retry(deterministic_contract_failure, max_attempts=3)
    except ContractError:
        deterministic_outcome = "FAILED_WITHOUT_RETRY"
    return {
        "transient_outcome": transient_outcome,
        "transient_attempts": transient_attempts,
        "deterministic_outcome": deterministic_outcome,
        "deterministic_attempts": fail_fast_attempts,
    }


def _json_default(value: object) -> str:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise TypeError(f"Cannot serialize {type(value).__name__}")


if __name__ == "__main__":
    print(json.dumps(run_scenarios(), indent=2, default=_json_default))

