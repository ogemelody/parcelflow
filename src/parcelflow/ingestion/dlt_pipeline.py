from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from parcelflow.ingestion.archive import ArchiveResult, archive_source
from parcelflow.ingestion.contracts import ProviderContract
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
    quarantine_resource = dlt.resource(
        [row.as_dict() for row in result.quarantined],
        name="receipt_quarantine",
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
                "ingested_at": datetime.now(UTC),
            }
        ],
        name="ingestion_audit",
        write_disposition="append",
    )
    reference_resources = _reference_resources(dlt, source_path.parent)
    load_info = pipeline.run(
        [accepted_resource, quarantine_resource, audit_resource, *reference_resources]
    )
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
        load_package_id=load_package_id,
    )


def _reference_resources(dlt: Any, input_directory: Path) -> list[Any]:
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
    return resources


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))

