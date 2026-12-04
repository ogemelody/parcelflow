from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from parcelflow.application.planning_service import create_and_persist_flagship_plan
from parcelflow.ingestion.dlt_pipeline import run_receipt_ingestion


duckdb = pytest.importorskip("duckdb")
pytest.importorskip("dlt")
ROOT = Path(__file__).resolve().parents[2]


DBT_EXECUTABLE = Path(sys.executable).parent / "dbt"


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
            "select count(*), sum(quantity_received) from raw.receipt_quarantine"
        ).fetchone()
        assert accepted == (1, 450)
        assert quarantined == (1, 50)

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
    first_plan = create_and_persist_flagship_plan(database)
    second_plan = create_and_persist_flagship_plan(database)
    assert first_plan.recommended_parcels == 225
    assert second_plan.plan_id == first_plan.plan_id
    with duckdb.connect(str(database)) as connection:
        assert connection.execute("select count(*) from decision.production_plans").fetchone()[0] == 1

