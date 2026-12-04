from datetime import UTC, datetime

import pytest

from parcelflow.domain.planning import create_production_plan


def test_flagship_plan_is_inventory_constrained_and_explainable() -> None:
    plan = create_production_plan(
        request_id="REQ-1",
        parcel_type_id="BISCUIT-RESCUE-PARCEL",
        requested_parcels=400,
        available_component_units=450,
        units_per_parcel=2,
        production_capacity=500,
        created_at=datetime(2026, 12, 3, tzinfo=UTC),
    )
    assert plan.recommended_parcels == 225
    assert plan.reserved_component_units == 450
    assert plan.remaining_component_units == 0
    assert plan.binding_constraint == "validated_inventory"
    assert "450 validated units" in plan.explanation


def test_plan_never_oversubscribes_inventory() -> None:
    plan = create_production_plan(
        request_id="REQ-1",
        parcel_type_id="P1",
        requested_parcels=1_000,
        available_component_units=11,
        units_per_parcel=2,
        production_capacity=1_000,
    )
    assert plan.recommended_parcels == 5
    assert plan.reserved_component_units <= plan.available_component_units


def test_zero_bom_quantity_is_rejected() -> None:
    with pytest.raises(ValueError, match="greater than zero"):
        create_production_plan(
            request_id="REQ-1",
            parcel_type_id="P1",
            requested_parcels=10,
            available_component_units=10,
            units_per_parcel=0,
            production_capacity=10,
        )

