from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import yaml

from parcelflow.ingestion.archive import ArchiveResult, archive_source
from parcelflow.ingestion.contracts import ContractError, ProviderContract
from parcelflow.ingestion.normalizer import NormalizationResult, normalize_receipt_file


@dataclass(frozen=True)
class IngestionSummary:
    ingestion_run_id: str
    source_file_hash: str
    archive_path: str
    archive_already_existed: bool
    received_units: int
    accepted_units: int
    quarantined_units: int
    accepted_records: int
    quarantined_records: int
    correction_records: int
    contract_version: int
    source_max_received_at: datetime | None
    completed_at: datetime
    load_package_id: str


def run_receipt_ingestion(
    *,
    source_path: Path,
    contract_path: Path,
    archive_directory: Path,
    database_path: Path,
) -> IngestionSummary:
    """Archive, validate and idempotently load one provider receipt batch."""
    import dlt

    archive: ArchiveResult = archive_source(source_path, archive_directory)
    contract = ProviderContract.from_yaml(contract_path)
    run_id = f"RUN-{datetime.now(UTC):%Y%m%dT%H%M%S}-{uuid4().hex[:8]}"
    result: NormalizationResult = normalize_receipt_file(
        source_path,
        contract,
        source_file_hash=archive.source_file_hash,
        ingestion_run_id=run_id,
    )
    _assert_not_stale(database_path, result)
    correction_records = _detect_corrections(database_path, result)
    completed_at = datetime.now(UTC)
    source_max_received_at = max(
        (row.received_at for row in result.accepted),
        default=None,
    )

    database_path.parent.mkdir(parents=True, exist_ok=True)
    pipeline = dlt.pipeline(
        pipeline_name="parcelflow_provider_ingestion",
        destination=dlt.destinations.duckdb(str(database_path)),
        dataset_name="raw",
    )

    accepted_resource = dlt.resource(
        [row.as_dict() for row in result.accepted],
        name="warehouse_receipts",
        write_disposition="merge",
        primary_key="record_key",
    )
    history_resource = dlt.resource(
        [row.as_dict() for row in result.accepted],
        name="receipt_record_history",
        write_disposition="merge",
        primary_key="source_record_hash",
    )
    quarantine_current_resource = dlt.resource(
        [row.as_dict() for row in result.quarantined],
        name="receipt_quarantine_current",
        write_disposition="merge",
        primary_key="quarantine_record_key",
    )
    quarantine_history_resource = dlt.resource(
        [row.as_dict() for row in result.quarantined],
        name="receipt_quarantine_history",
        write_disposition="merge",
        primary_key="source_record_hash",
    )
    audit_resource = dlt.resource(
        [
            {
                "ingestion_run_id": run_id,
                "source_file_hash": archive.source_file_hash,
                "source_path": str(source_path),
                "archive_path": str(archive.archive_path),
                "archive_already_existed": archive.already_existed,
                "received_units": result.received_units,
                "accepted_units": result.accepted_units,
                "quarantined_units": result.quarantined_units,
                "accepted_records": len(result.accepted),
                "quarantined_records": len(result.quarantined),
                "correction_records": correction_records,
                "contract_version": contract.contract_version,
                "source_max_received_at": source_max_received_at,
                "ingested_at": completed_at,
            }
        ],
        name="ingestion_audit",
        write_disposition="append",
    )
    reference_resources = _reference_resources(
        dlt,
        source_path.parent,
        contract_path.parent.parent / "monitoring.yml",
    )
    load_info = pipeline.run(
        [
            accepted_resource,
            history_resource,
            quarantine_current_resource,
            quarantine_history_resource,
            audit_resource,
            *reference_resources,
        ]
    )
    _resolve_quarantine_current(database_path, result)
    load_package_id = load_info.loads_ids[0] if load_info.loads_ids else "unknown"
    return IngestionSummary(
        ingestion_run_id=run_id,
        source_file_hash=archive.source_file_hash,
        archive_path=str(archive.archive_path),
        archive_already_existed=archive.already_existed,
        received_units=result.received_units,
        accepted_units=result.accepted_units,
        quarantined_units=result.quarantined_units,
        accepted_records=len(result.accepted),
        quarantined_records=len(result.quarantined),
        correction_records=correction_records,
        contract_version=contract.contract_version,
        source_max_received_at=source_max_received_at,
        completed_at=completed_at,
        load_package_id=load_package_id,
    )


def _resolve_quarantine_current(database_path: Path, result: NormalizationResult) -> None:
    """Remove open quarantine state when the same logical line is now accepted."""
    accepted_keys = {row.record_key for row in result.accepted}
    if not accepted_keys:
        return
    import duckdb

    with duckdb.connect(str(database_path)) as connection:
        table_exists = connection.execute(
            """
            select count(*)
            from information_schema.tables
            where table_schema = 'raw' and table_name = 'receipt_quarantine_current'
            """
        ).fetchone()[0]
        if not table_exists:
            return
        connection.execute("begin transaction")
        try:
            for record_key in accepted_keys:
                connection.execute(
                    "delete from raw.receipt_quarantine_current "
                    "where quarantine_record_key = ?",
                    [record_key],
                )
            connection.execute("commit")
        except Exception:
            connection.execute("rollback")
            raise


def _detect_corrections(database_path: Path, result: NormalizationResult) -> int:
    """Count same-business-key/different-payload records before the merge."""
    if not database_path.exists() or not result.accepted:
        return 0
    import duckdb

    try:
        with duckdb.connect(str(database_path), read_only=True) as connection:
            existing = {
                row[0]: row[1]
                for row in connection.execute(
                    "select record_key, source_record_hash from raw.warehouse_receipts"
                ).fetchall()
            }
    except duckdb.Error:
        return 0
    return sum(
        1
        for row in result.accepted
        if row.record_key in existing and existing[row.record_key] != row.source_record_hash
    )


def _assert_not_stale(database_path: Path, result: NormalizationResult) -> None:
    """Prevent a late older contract payload from rolling current state backward."""
    if not database_path.exists() or not result.accepted:
        return
    import duckdb

    try:
        with duckdb.connect(str(database_path), read_only=True) as connection:
            existing_versions = {
                row[0]: int(row[1])
                for row in connection.execute(
                    "select record_key, contract_version from raw.warehouse_receipts"
                ).fetchall()
            }
    except duckdb.Error:
        return
    stale = [
        row.record_key
        for row in result.accepted
        if existing_versions.get(row.record_key, 0) > row.contract_version
    ]
    if stale:
        raise ContractError(
            f"Stale contract version would overwrite newer current state for {len(stale)} record(s)"
        )


def _reference_resources(
    dlt: Any,
    input_directory: Path,
    monitoring_config_path: Path,
) -> list[Any]:
    definitions = [
        (
            "expected_receipts.csv",
            "expected_receipts",
            ["provider_id", "delivery_id", "product_id"],
        ),
        ("production_requests.csv", "production_requests", "request_id"),
        (
            "bill_of_materials.csv",
            "bill_of_materials",
            ["parcel_type_id", "component_product_id", "bom_version"],
        ),
        (
            "packaging_conversions.csv",
            "packaging_conversions",
            ["product_id", "from_unit", "to_unit", "effective_from"],
        ),
        (
            "category_selling_cutoffs.csv",
            "category_selling_cutoffs",
            "product_category",
        ),
        ("inventory_events.csv", "inventory_events", "event_id"),
    ]
    resources = []
    for file_name, table_name, primary_key in definitions:
        rows = _read_csv(input_directory / file_name)
        kwargs: dict[str, Any] = {
            "name": table_name,
            "write_disposition": "merge" if primary_key else "replace",
        }
        if primary_key:
            kwargs["primary_key"] = primary_key
        resources.append(dlt.resource(rows, **kwargs))
    thresholds = yaml.safe_load(monitoring_config_path.read_text(encoding="utf-8"))
    resources.append(
        dlt.resource(
            [
                {
                    "threshold_id": "DEFAULT",
                    "max_freshness_minutes": thresholds["freshness"]["max_minutes"],
                    "min_received_units": thresholds["volume"]["min_received_units"],
                    "max_received_units": thresholds["volume"]["max_received_units"],
                    "max_quarantine_rate": thresholds["quality"]["max_quarantine_rate"],
                    "require_balanced_receipts": thresholds["reconciliation"][
                        "require_balanced_receipts"
                    ],
                }
            ],
            name="monitoring_thresholds",
            write_disposition="replace",
        )
    )
    return resources


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))

