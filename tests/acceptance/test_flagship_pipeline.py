from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from parcelflow.application.dynamic_planning_service import create_and_persist_dynamic_plan
from parcelflow.application.planning_service import create_and_persist_flagship_plan
from parcelflow.ingestion.contracts import ContractError
from parcelflow.ingestion.dlt_pipeline import run_receipt_ingestion

duckdb = pytest.importorskip("duckdb")
pytest.importorskip("dlt")
ROOT = Path(__file__).resolve().parents[2]


DBT_EXECUTABLE = Path(sys.executable).parent / "dbt"


def run_dbt(database: Path) -> None:
    environment = os.environ.copy()
    environment["PARCELFLOW_DB_PATH"] = str(database)
    subprocess.run(
        [
            str(DBT_EXECUTABLE),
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


@pytest.mark.skipif(not DBT_EXECUTABLE.exists(), reason="dbt executable not installed")
def test_full_flagship_scenario_and_replay(tmp_path: Path) -> None:
    database = tmp_path / "parcelflow.duckdb"
    parameters = {
        "source_path": ROOT / "data" / "input" / "warehouse_receipts_flagship.csv",
        "contract_path": ROOT / "config" / "providers" / "spring_gds_receipts_v1.yml",
        "archive_directory": tmp_path / "archive",
        "database_path": database,
    }
    first = run_receipt_ingestion(**parameters)
    second = run_receipt_ingestion(**parameters)
    assert first.archive_already_existed is False
    assert second.archive_already_existed is True

    with duckdb.connect(str(database)) as connection:
        accepted = connection.execute(
            "select count(*), sum(quantity_received) from raw.warehouse_receipts"
        ).fetchone()
        quarantined = connection.execute(
            "select count(*), sum(quantity_received) from raw.receipt_quarantine_current"
        ).fetchone()
        assert accepted == (1, 450)
        assert quarantined == (1, 50)
        assert connection.execute(
            "select count(*) from raw.receipt_record_history"
        ).fetchone()[0] == 1
        assert connection.execute(
            "select count(*) from raw.receipt_quarantine_history"
        ).fetchone()[0] == 1

    run_dbt(database)
    first_plan = create_and_persist_flagship_plan(database)
    second_plan = create_and_persist_flagship_plan(database)
    assert first_plan.recommended_parcels == 225
    assert second_plan.plan_id == first_plan.plan_id
    with duckdb.connect(str(database)) as connection:
        assert connection.execute("select count(*) from decision.production_plans").fetchone()[0] == 1


@pytest.mark.skipif(not DBT_EXECUTABLE.exists(), reason="dbt executable not installed")
def test_configuration_driven_provider_packaging_ledger_and_fefo(tmp_path: Path) -> None:
    database = tmp_path / "parcelflow.duckdb"
    archive = tmp_path / "archive"
    run_receipt_ingestion(
        source_path=ROOT / "data" / "input" / "warehouse_receipts_flagship.csv",
        contract_path=ROOT / "config" / "providers" / "spring_gds_receipts_v1.yml",
        archive_directory=archive,
        database_path=database,
    )
    northstar = run_receipt_ingestion(
        source_path=ROOT / "data" / "input" / "northstar_receipts.csv",
        contract_path=ROOT / "config" / "providers" / "northstar_receipts_v1.yml",
        archive_directory=archive,
        database_path=database,
    )
    assert northstar.accepted_records == 2
    assert northstar.quarantined_records == 0
    run_dbt(database)

    with duckdb.connect(str(database)) as connection:
        providers = connection.execute(
            """
            select provider_id, count(*)
            from raw.warehouse_receipts
            group by 1 order by 1
            """
        ).fetchall()
        converted = connection.execute(
            """
            select batch_id, quantity_eaches
            from intermediate.int_receipt_history_in_eaches
            where provider_id = 'NORTHSTAR_SYNTHETIC'
            order by batch_id
            """
        ).fetchall()
        balances = connection.execute(
            """
            select batch_id, balance_eaches
            from analytics.mart_inventory_balance
            where product_id = 'SNACK-002'
            order by batch_id
            """
        ).fetchall()
        fefo = connection.execute(
            """
            select batch_id, fefo_priority
            from analytics.mart_fefo_inventory
            where product_id = 'SNACK-002'
            order by fefo_priority
            """
        ).fetchall()
        event_types = {
            row[0]
            for row in connection.execute(
                """
                select distinct event_type
                from analytics.mart_inventory_ledger
                where product_id = 'SNACK-002'
                """
            ).fetchall()
        }
        assert providers == [
            ("NORTHSTAR_SYNTHETIC", 2),
            ("SPRING_GDS_SYNTHETIC", 1),
        ]
        assert converted == [("LOT-NS-EARLY", 100), ("LOT-NS-LATE", 40)]
        assert balances == [("LOT-NS-EARLY", 85), ("LOT-NS-LATE", 38)]
        assert fefo == [("LOT-NS-EARLY", 1), ("LOT-NS-LATE", 2)]
        assert {
            "RECEIPT",
            "RETURN",
            "PRODUCTION_RESERVATION",
            "PRODUCTION_CONSUMPTION",
            "DONATION",
            "PHYSICAL_ADJUSTMENT",
        } <= event_types


@pytest.mark.skipif(not DBT_EXECUTABLE.exists(), reason="dbt executable not installed")
def test_replay_correction_and_additive_schema_evolution(tmp_path: Path) -> None:
    database = tmp_path / "parcelflow.duckdb"
    archive = tmp_path / "archive"
    base_parameters = {
        "source_path": ROOT / "data" / "input" / "warehouse_receipts_flagship.csv",
        "contract_path": ROOT / "config" / "providers" / "spring_gds_receipts_v1.yml",
        "archive_directory": archive,
        "database_path": database,
    }
    original = run_receipt_ingestion(**base_parameters)
    replay = run_receipt_ingestion(**base_parameters)
    correction_parameters = {
        "source_path": ROOT / "data" / "input" / "warehouse_receipts_correction_v2.csv",
        "contract_path": ROOT / "config" / "providers" / "spring_gds_receipts_v2.yml",
        "archive_directory": archive,
        "database_path": database,
    }
    correction = run_receipt_ingestion(**correction_parameters)
    correction_replay = run_receipt_ingestion(**correction_parameters)

    assert original.correction_records == 0
    assert replay.archive_already_existed
    assert replay.correction_records == 0
    assert correction.correction_records == 1
    assert correction.contract_version == 2
    assert correction_replay.archive_already_existed
    assert correction_replay.correction_records == 0
    with pytest.raises(ContractError, match="Stale contract version"):
        run_receipt_ingestion(**base_parameters)
    run_dbt(database)

    with duckdb.connect(str(database)) as connection:
        current_state = connection.execute(
            """
            select quantity_received, contract_version, country_of_origin
            from raw.warehouse_receipts
            where delivery_id = 'DEL-2026-1203' and line_id = '1'
            """
        ).fetchone()
        history_count = connection.execute(
            """
            select count(*) from raw.receipt_record_history
            where delivery_id = 'DEL-2026-1203' and line_id = '1'
            """
        ).fetchone()[0]
        receipt_movements = connection.execute(
            """
            select event_type, quantity_eaches
            from intermediate.int_inventory_receipt_movements
            where product_id = 'BISCUIT-001'
            order by payload_version
            """
        ).fetchall()
        available = connection.execute(
            """
            select available_units from analytics.mart_inventory_available
            where product_id = 'BISCUIT-001'
            """
        ).fetchone()[0]
        assert current_state == (460, 2, "DE")
        assert history_count == 2
        assert receipt_movements == [("RECEIPT", 450), ("RECEIPT_CORRECTION", 10)]
        assert available == 460

    corrected_plan = create_and_persist_flagship_plan(database)
    assert corrected_plan.recommended_parcels == 230


def test_quarantine_current_history_replay_and_resolution(tmp_path: Path) -> None:
    database = tmp_path / "parcelflow.duckdb"
    archive = tmp_path / "archive"
    contract = ROOT / "config" / "providers" / "spring_gds_receipts_v1.yml"

    def ingest(file_name: str):
        return run_receipt_ingestion(
            source_path=ROOT / "data" / "input" / file_name,
            contract_path=contract,
            archive_directory=archive,
            database_path=database,
        )

    ingest("warehouse_receipts_quarantine_initial.csv")
    ingest("warehouse_receipts_quarantine_initial.csv")
    with duckdb.connect(str(database), read_only=True) as connection:
        assert connection.execute(
            "select count(*), sum(quantity_received) from raw.receipt_quarantine_current"
        ).fetchone() == (1, 50)
        assert connection.execute(
            "select count(*) from raw.receipt_quarantine_history"
        ).fetchone()[0] == 1

    ingest("warehouse_receipts_quarantine_changed_invalid.csv")
    with duckdb.connect(str(database), read_only=True) as connection:
        assert connection.execute(
            "select count(*), sum(quantity_received) from raw.receipt_quarantine_current"
        ).fetchone() == (1, 50)
        assert connection.execute(
            "select reason_code from raw.receipt_quarantine_current"
        ).fetchone()[0] == "INVALID_BEST_BEFORE_DATE"
        assert connection.execute(
            "select count(*) from raw.receipt_quarantine_history"
        ).fetchone()[0] == 2

    ingest("warehouse_receipts_quarantine_resolved.csv")
    with duckdb.connect(str(database), read_only=True) as connection:
        assert connection.execute(
            "select count(*) from raw.receipt_quarantine_current"
        ).fetchone()[0] == 0
        assert connection.execute(
            "select count(*) from raw.receipt_quarantine_history"
        ).fetchone()[0] == 2
        assert connection.execute(
            """
            select count(*), sum(quantity_received)
            from raw.warehouse_receipts
            where delivery_id = 'DEL-QUAR-001'
            """
        ).fetchone() == (1, 50)


@pytest.mark.skipif(not DBT_EXECUTABLE.exists(), reason="dbt executable not installed")
def test_dynamic_plan_replay_versioning_and_fefo_reservations(tmp_path: Path) -> None:
    database = tmp_path / "parcelflow.duckdb"
    archive = tmp_path / "archive"
    run_receipt_ingestion(
        source_path=ROOT / "data" / "input" / "warehouse_receipts_flagship.csv",
        contract_path=ROOT / "config" / "providers" / "spring_gds_receipts_v1.yml",
        archive_directory=archive,
        database_path=database,
    )
    run_receipt_ingestion(
        source_path=ROOT / "data" / "input" / "northstar_receipts.csv",
        contract_path=ROOT / "config" / "providers" / "northstar_receipts_v1.yml",
        archive_directory=archive,
        database_path=database,
    )
    run_dbt(database)

    first = create_and_persist_dynamic_plan(database, solver_backend="exact_enumeration")
    replay = create_and_persist_dynamic_plan(database, solver_backend="exact_enumeration")
    assert first.plan_id == replay.plan_id
    assert first.plan_version == replay.plan_version == 1
    assert {line.request_id: line.recommended_parcels for line in first.lines} == {
        "REQ-DYN-MIXED": 83,
        "REQ-DYN-SNACK": 20,
    }

    with duckdb.connect(str(database)) as connection:
        assert connection.execute(
            "select count(*) from decision.dynamic_plan_runs"
        ).fetchone()[0] == 1
        active_reserved = dict(
            connection.execute(
                """
                select r.component_product_id, sum(r.reserved_eaches)
                from decision.dynamic_plan_reservations r
                join decision.dynamic_plan_runs p using (plan_id)
                where p.status = 'ACTIVE'
                group by 1 order by 1
                """
            ).fetchall()
        )
        assert active_reserved == {"BISCUIT-001": 186, "SNACK-002": 123}
        connection.execute(
            """
            update raw.production_requests
            set requested_parcels = '90'
            where request_id = 'REQ-DYN-MIXED'
            """
        )

    changed = create_and_persist_dynamic_plan(database, solver_backend="exact_enumeration")
    assert changed.plan_id != first.plan_id
    assert changed.plan_version == 2
    with duckdb.connect(str(database), read_only=True) as connection:
        assert connection.execute(
            "select count(*) from decision.dynamic_plan_runs where status = 'ACTIVE'"
        ).fetchone()[0] == 1
        assert connection.execute(
            "select count(*) from decision.dynamic_plan_runs where status = 'SUPERSEDED'"
        ).fetchone()[0] == 1

