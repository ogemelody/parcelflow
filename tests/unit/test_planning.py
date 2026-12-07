from datetime import UTC, date, datetime

import pytest

from parcelflow.domain.dynamic_planning import InfeasiblePlanError, create_dynamic_plan
from parcelflow.domain.models import BomRequirement, InventoryBatch, PlanningRequest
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


def _dynamic_inputs():
    requests = (
        PlanningRequest("REQ-MIXED", "SCENARIO-1", "MIXED", "LINE-1", 100, 0, 100, 110, 1),
        PlanningRequest("REQ-SNACK", "SCENARIO-1", "SNACK", "LINE-1", 50, 20, 50, 110, 2),
    )
    bom = (
        BomRequirement("MIXED", "BISCUIT", 2, 1),
        BomRequirement("MIXED", "SNACK", 1, 1),
        BomRequirement("SNACK", "BISCUIT", 1, 1),
        BomRequirement("SNACK", "SNACK", 2, 1),
    )
    batches = (
        InventoryBatch("BISCUIT", "BIS-1", "WH-1", 450, date(2027, 3, 31), 1),
        InventoryBatch("SNACK", "SNACK-EARLY", "WH-1", 85, date(2027, 1, 15), 1),
        InventoryBatch("SNACK", "SNACK-LATE", "WH-1", 38, date(2027, 3, 15), 2),
    )
    return requests, bom, batches


def test_dynamic_plan_protects_shared_inventory_and_reserves_fefo() -> None:
    requests, bom, batches = _dynamic_inputs()
    plan = create_dynamic_plan(
        requests=requests,
        bom=bom,
        inventory_batches=batches,
        solver_backend="exact_enumeration",
        created_at=datetime(2026, 12, 5, tzinfo=UTC),
    )

    recommendations = {line.request_id: line.recommended_parcels for line in plan.lines}
    assert recommendations == {"REQ-MIXED": 83, "REQ-SNACK": 20}
    assert plan.total_recommended_parcels == 103
    assert plan.binding_constraints == ("component_inventory:SNACK",)

    reserved_by_product: dict[str, int] = {}
    for reservation in plan.reservations:
        reserved_by_product[reservation.component_product_id] = (
            reserved_by_product.get(reservation.component_product_id, 0)
            + reservation.reserved_eaches
        )
    assert reserved_by_product == {"BISCUIT": 186, "SNACK": 123}
    snack_reservations = [
        reservation for reservation in plan.reservations if reservation.component_product_id == "SNACK"
    ]
    assert sum(row.reserved_eaches for row in snack_reservations if row.fefo_priority == 1) == 85
    assert sum(row.reserved_eaches for row in snack_reservations if row.fefo_priority == 2) == 38


def test_dynamic_plan_rejects_infeasible_minimum_commitment() -> None:
    requests, bom, batches = _dynamic_inputs()
    impossible = (
        requests[0],
        PlanningRequest("REQ-SNACK", "SCENARIO-1", "SNACK", "LINE-1", 70, 70, 70, 110, 2),
    )
    with pytest.raises(InfeasiblePlanError, match="No plan satisfies"):
        create_dynamic_plan(
            requests=impossible,
            bom=bom,
            inventory_batches=batches,
            solver_backend="exact_enumeration",
        )


def test_ortools_and_exact_backends_produce_the_same_governed_plan() -> None:
    requests, bom, batches = _dynamic_inputs()
    exact = create_dynamic_plan(
        requests=requests,
        bom=bom,
        inventory_batches=batches,
        solver_backend="exact_enumeration",
    )
    optimized = create_dynamic_plan(
        requests=requests,
        bom=bom,
        inventory_batches=batches,
        solver_backend="ortools_cp_sat",
    )
    assert [(line.request_id, line.recommended_parcels) for line in optimized.lines] == [
        (line.request_id, line.recommended_parcels) for line in exact.lines
    ]
    assert optimized.binding_constraints == exact.binding_constraints
    assert optimized.total_recommended_parcels == exact.total_recommended_parcels

