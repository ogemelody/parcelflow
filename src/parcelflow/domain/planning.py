from __future__ import annotations

from datetime import UTC, datetime

from parcelflow.domain.hashing import deterministic_hash
from parcelflow.domain.models import ProductionPlan


def create_production_plan(
    *,
    request_id: str,
    parcel_type_id: str,
    requested_parcels: int,
    available_component_units: int,
    units_per_parcel: int,
    production_capacity: int,
    plan_version: int = 1,
    created_at: datetime | None = None,
) -> ProductionPlan:
    """Create an explainable plan without allocating more stock than is available."""
    values = {
        "requested_parcels": requested_parcels,
        "available_component_units": available_component_units,
        "units_per_parcel": units_per_parcel,
        "production_capacity": production_capacity,
    }
    if any(value < 0 for value in values.values()):
        raise ValueError("Planning inputs cannot be negative")
    if units_per_parcel == 0:
        raise ValueError("units_per_parcel must be greater than zero")

    inventory_limit = available_component_units // units_per_parcel
    limits = {
        "requested_demand": requested_parcels,
        "validated_inventory": inventory_limit,
        "production_capacity": production_capacity,
    }
    recommended = min(limits.values())
    binding_constraint = next(name for name, value in limits.items() if value == recommended)
    reserved = recommended * units_per_parcel
    remaining = available_component_units - reserved
    fingerprint_payload = {
        "request_id": request_id,
        "parcel_type_id": parcel_type_id,
        **values,
    }
    fingerprint = deterministic_hash(fingerprint_payload)
    plan_id = f"PLAN-{fingerprint[:16].upper()}"
    explanation = (
        f"Requested {requested_parcels} parcels; {available_component_units} validated units "
        f"at {units_per_parcel} units per parcel allow {inventory_limit}. Production capacity "
        f"allows {production_capacity}. Therefore {recommended} parcels are recommended; "
        f"the binding constraint is {binding_constraint}."
    )

    return ProductionPlan(
        plan_id=plan_id,
        plan_version=plan_version,
        request_id=request_id,
        parcel_type_id=parcel_type_id,
        requested_parcels=requested_parcels,
        available_component_units=available_component_units,
        units_per_parcel=units_per_parcel,
        production_capacity=production_capacity,
        recommended_parcels=recommended,
        reserved_component_units=reserved,
        remaining_component_units=remaining,
        binding_constraint=binding_constraint,
        status="ACTIVE",
        explanation=explanation,
        input_fingerprint=fingerprint,
        created_at=created_at or datetime.now(UTC),
    )

