from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from parcelflow.domain.hashing import canonical_json, composite_key, deterministic_hash
from parcelflow.domain.models import AcceptedReceipt, QuarantinedReceipt
from parcelflow.ingestion.contracts import ProviderContract


@dataclass(frozen=True)
class NormalizationResult:
    accepted: tuple[AcceptedReceipt, ...]
    quarantined: tuple[QuarantinedReceipt, ...]
    received_units: int
    accepted_units: int
    quarantined_units: int


def normalize_receipt_file(
    source_path: Path,
    contract: ProviderContract,
    *,
    source_file_hash: str,
    ingestion_run_id: str,
) -> NormalizationResult:
    accepted: list[AcceptedReceipt] = []
    quarantined: list[QuarantinedReceipt] = []
    ingested_at = datetime.now(UTC)

    with source_path.open(encoding=contract.encoding, newline="") as handle:
        reader = csv.DictReader(handle, delimiter=contract.delimiter)
        contract.assert_headers(reader.fieldnames)
        for source_row_number, raw in enumerate(reader, start=2):
            normalized = {
                target: (raw.get(source, "") or "").strip()
                for source, target in contract.column_mapping.items()
            }
            normalized["provider_id"] = contract.provider_id
            for field, default_value in contract.canonical_defaults.items():
                if not normalized.get(field):
                    normalized[field] = default_value
            raw_hash = deterministic_hash(raw)
            quantity, quantity_error = _parse_quantity(normalized.get("quantity_received", ""))
            reason_code, reason_detail = _validate(normalized, quantity, quantity_error, contract)

            if reason_code:
                quarantine_record_key = _quarantine_record_key(
                    normalized,
                    contract,
                    source_file_hash=source_file_hash,
                    source_row_number=source_row_number,
                )
                quarantined.append(
                    QuarantinedReceipt(
                        quarantine_record_key=quarantine_record_key,
                        provider_id=contract.provider_id,
                        delivery_id=normalized.get("delivery_id", ""),
                        line_id=normalized.get("line_id", ""),
                        product_id=normalized.get("product_id", ""),
                        batch_id=normalized.get("batch_id", ""),
                        product_category=normalized.get("product_category", ""),
                        quantity_received=quantity,
                        reason_code=reason_code,
                        reason_detail=reason_detail,
                        source_record_hash=raw_hash,
                        source_file_hash=source_file_hash,
                        raw_payload=canonical_json(raw),
                        contract_version=contract.contract_version,
                        ingestion_run_id=ingestion_run_id,
                        ingested_at=ingested_at,
                    )
                )
                continue

            record_key = composite_key(normalized, contract.business_key)
            accepted.append(
                AcceptedReceipt(
                    provider_id=contract.provider_id,
                    delivery_id=normalized["delivery_id"],
                    line_id=normalized["line_id"],
                    product_id=normalized["product_id"],
                    product_name=normalized.get("product_name", ""),
                    batch_id=normalized["batch_id"],
                    product_category=normalized["product_category"],
                    country_of_origin=normalized["country_of_origin"],
                    storage_condition=normalized["storage_condition"],
                    quantity_received=quantity,
                    unit_of_measure=normalized["unit_of_measure"],
                    best_before_date=datetime.strptime(
                        normalized["best_before_date"],
                        contract.date_formats["best_before_date"],
                    ).date(),
                    warehouse_id=normalized["warehouse_id"],
                    received_at=datetime.strptime(
                        normalized["received_at"], contract.date_formats["received_at"]
                    ),
                    record_key=record_key,
                    source_record_hash=raw_hash,
                    source_file_hash=source_file_hash,
                    raw_payload=canonical_json(raw),
                    contract_version=contract.contract_version,
                    schema_change_type=contract.schema_change_type,
                    ingestion_run_id=ingestion_run_id,
                    ingested_at=ingested_at,
                )
            )

    received_units = sum(row.quantity_received for row in accepted) + sum(
        row.quantity_received for row in quarantined
    )
    return NormalizationResult(
        accepted=tuple(accepted),
        quarantined=tuple(quarantined),
        received_units=received_units,
        accepted_units=sum(row.quantity_received for row in accepted),
        quarantined_units=sum(row.quantity_received for row in quarantined),
    )


def _quarantine_record_key(
    normalized: dict[str, str],
    contract: ProviderContract,
    *,
    source_file_hash: str,
    source_row_number: int,
) -> str:
    """Identify a logical rejected line, falling back when its business key is incomplete."""
    if all(normalized.get(field) for field in contract.business_key):
        return composite_key(normalized, contract.business_key)
    return deterministic_hash(
        {
            "provider_id": contract.provider_id,
            "source_file_hash": source_file_hash,
            "source_row_number": source_row_number,
        }
    )


def _parse_quantity(raw_quantity: str) -> tuple[int, str | None]:
    try:
        return int(raw_quantity), None
    except (TypeError, ValueError):
        return 0, "Quantity must be an integer"


def _validate(
    row: dict[str, str],
    quantity: int,
    quantity_error: str | None,
    contract: ProviderContract,
) -> tuple[str | None, str]:
    if quantity_error:
        return "INVALID_QUANTITY", quantity_error
    if contract.positive_quantity and quantity <= 0:
        return "INVALID_QUANTITY", "Quantity must be greater than zero"
    if not row.get("best_before_date"):
        return "MISSING_BEST_BEFORE_DATE", "Food stock requires a best-before date"
    try:
        datetime.strptime(row["best_before_date"], contract.date_formats["best_before_date"])
    except ValueError:
        return "INVALID_BEST_BEFORE_DATE", "Best-before date does not match the contract format"
    if contract.allowed_units and row.get("unit_of_measure") not in contract.allowed_units:
        return "INVALID_UNIT_OF_MEASURE", "Unit is not allowed by the contract"
    for field in (
        "delivery_id",
        "line_id",
        "product_id",
        "batch_id",
        "product_category",
        "warehouse_id",
        "received_at",
    ):
        if not row.get(field):
            return f"MISSING_{field.upper()}", f"{field} is required"
    try:
        datetime.strptime(row["received_at"], contract.date_formats["received_at"])
    except ValueError:
        return "INVALID_RECEIVED_AT", "Receipt timestamp does not match the contract format"
    return None, ""

