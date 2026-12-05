from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class AcceptedReceipt:
    provider_id: str
    delivery_id: str
    line_id: str
    product_id: str
    product_name: str
    batch_id: str
    product_category: str
    country_of_origin: str
    storage_condition: str
    quantity_received: int
    unit_of_measure: str
    best_before_date: date
    warehouse_id: str
    received_at: datetime
    record_key: str
    source_record_hash: str
    source_file_hash: str
    raw_payload: str
    contract_version: int
    schema_change_type: str
    ingestion_run_id: str
    ingested_at: datetime

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass(frozen=True)
class QuarantinedReceipt:
    quarantine_record_key: str
    provider_id: str
    delivery_id: str
    line_id: str
    product_id: str
    batch_id: str
    product_category: str
    quantity_received: int
    reason_code: str
    reason_detail: str
    source_record_hash: str
    source_file_hash: str
    raw_payload: str
    contract_version: int
    ingestion_run_id: str
    ingested_at: datetime

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass(frozen=True)
class ProductionPlan:
    plan_id: str
    plan_version: int
    request_id: str
    parcel_type_id: str
    requested_parcels: int
    available_component_units: int
    units_per_parcel: int
    production_capacity: int
    recommended_parcels: int
    reserved_component_units: int
    remaining_component_units: int
    binding_constraint: str
    status: str
    explanation: str
    input_fingerprint: str
    created_at: datetime

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def decimal_to_minor_units(value: Decimal) -> int:
    """Convert money to integer minor units to avoid floating-point allocation errors."""
    return int(value * 100)

