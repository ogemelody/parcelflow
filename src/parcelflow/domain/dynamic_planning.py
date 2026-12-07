from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
from itertools import product

from parcelflow.domain.hashing import deterministic_hash
from parcelflow.domain.models import (
    BatchReservation,
    BomRequirement,
    DynamicPlanLine,
    DynamicProductionPlan,
    InventoryBatch,
    PlanningRequest,
)

MAX_EXACT_COMBINATIONS = 1_000_000


class InfeasiblePlanError(ValueError):
    """Raised when no production recommendation can satisfy all hard constraints."""


def create_dynamic_plan(
    *,
    requests: tuple[PlanningRequest, ...],
    bom: tuple[BomRequirement, ...],
    inventory_batches: tuple[InventoryBatch, ...],
    solver_backend: str = "auto",
    plan_version: int = 1,
    created_at: datetime | None = None,
) -> DynamicProductionPlan:
    """Solve all requests together, then reserve shared inventory by FEFO batch."""
    ordered_requests = tuple(sorted(requests, key=lambda row: (row.priority_rank, row.request_id)))
    ordered_bom = tuple(
        sorted(bom, key=lambda row: (row.parcel_type_id, row.component_product_id))
    )
    ordered_batches = tuple(
        sorted(
            inventory_batches,
            key=lambda row: (
                row.product_id,
                row.fefo_priority,
                row.best_before_date,
                row.batch_id,
            ),
        )
    )
    _validate_inputs(ordered_requests, ordered_bom, ordered_batches)
    fingerprint = _input_fingerprint(ordered_requests, ordered_bom, ordered_batches)
    plan_id = f"DPLAN-{fingerprint[:16].upper()}"
    selected_backend = _select_backend(solver_backend)
    if selected_backend == "ortools_cp_sat":
        quantities = _solve_with_ortools(ordered_requests, ordered_bom, ordered_batches)
    else:
        quantities = _solve_with_exact_enumeration(
            ordered_requests,
            ordered_bom,
            ordered_batches,
        )
    _assert_feasible_solution(quantities, ordered_requests, ordered_bom, ordered_batches)
    reservations = _allocate_fefo_reservations(
        plan_id,
        quantities,
        ordered_requests,
        ordered_bom,
        ordered_batches,
    )
    binding_constraints = _binding_constraints(
        quantities,
        ordered_requests,
        ordered_bom,
        ordered_batches,
    )
    lines = tuple(
        DynamicPlanLine(
            request_id=request.request_id,
            parcel_type_id=request.parcel_type_id,
            requested_parcels=request.requested_parcels,
            minimum_parcels=request.minimum_parcels,
            request_capacity=request.request_capacity,
            recommended_parcels=quantities[request.request_id],
            decision_reason=_line_decision_reason(request, quantities[request.request_id]),
        )
        for request in ordered_requests
    )
    total = sum(quantities.values())
    constraint_text = ", ".join(binding_constraints) or "requested demand"
    recommendation_text = ", ".join(
        f"{line.parcel_type_id}={line.recommended_parcels}" for line in lines
    )
    explanation = (
        f"Recommended {total} parcels ({recommendation_text}) using {selected_backend}. "
        f"All BOM, minimum, request-capacity, line-capacity and inventory constraints pass. "
        f"Binding constraints: {constraint_text}. Components are reserved by FEFO batch."
    )
    return DynamicProductionPlan(
        plan_id=plan_id,
        plan_version=plan_version,
        scenario_id=ordered_requests[0].scenario_id,
        solver_backend=selected_backend,
        status="ACTIVE",
        total_recommended_parcels=total,
        binding_constraints=binding_constraints,
        explanation=explanation,
        input_fingerprint=fingerprint,
        lines=lines,
        reservations=reservations,
        created_at=created_at or datetime.now(UTC),
    )


def _validate_inputs(
    requests: tuple[PlanningRequest, ...],
    bom: tuple[BomRequirement, ...],
    batches: tuple[InventoryBatch, ...],
) -> None:
    if not requests:
        raise ValueError("At least one planning request is required")
    if len({request.scenario_id for request in requests}) != 1:
        raise ValueError("All requests must belong to one planning scenario")
    if len({request.request_id for request in requests}) != len(requests):
        raise ValueError("Planning request identifiers must be unique")
    line_capacities: dict[str, set[int]] = defaultdict(set)
    for request in requests:
        values = (
            request.requested_parcels,
            request.minimum_parcels,
            request.request_capacity,
            request.line_capacity,
        )
        if any(value < 0 for value in values):
            raise ValueError("Planning quantities and capacities cannot be negative")
        upper_bound = min(request.requested_parcels, request.request_capacity)
        if request.minimum_parcels > upper_bound:
            raise InfeasiblePlanError(
                f"Minimum commitment exceeds request bound for {request.request_id}"
            )
        line_capacities[request.production_line_id].add(request.line_capacity)
    if any(len(capacities) != 1 for capacities in line_capacities.values()):
        raise ValueError("Requests on the same production line must declare one line capacity")
    bom_by_parcel = defaultdict(list)
    for requirement in bom:
        if requirement.quantity_per_parcel <= 0:
            raise ValueError("BOM quantity_per_parcel must be greater than zero")
        bom_by_parcel[requirement.parcel_type_id].append(requirement)
    missing_bom = [
        request.parcel_type_id
        for request in requests
        if request.parcel_type_id not in bom_by_parcel
    ]
    if missing_bom:
        raise ValueError(f"Missing BOM for parcel types: {', '.join(sorted(missing_bom))}")
    available_products = {batch.product_id for batch in batches if batch.available_eaches > 0}
    required_products = {row.component_product_id for row in bom}
    missing_inventory = sorted(required_products - available_products)
    if missing_inventory:
        raise InfeasiblePlanError(
            f"No eligible inventory for components: {', '.join(missing_inventory)}"
        )


def _input_fingerprint(
    requests: tuple[PlanningRequest, ...],
    bom: tuple[BomRequirement, ...],
    batches: tuple[InventoryBatch, ...],
) -> str:
    return deterministic_hash(
        {
            "requests": [asdict(row) for row in requests],
            "bom": [asdict(row) for row in bom],
            "inventory_batches": [
                {**asdict(row), "best_before_date": row.best_before_date.isoformat()}
                for row in batches
            ],
        }
    )


def _select_backend(requested_backend: str) -> str:
    if requested_backend not in {"auto", "exact_enumeration", "ortools_cp_sat"}:
        raise ValueError(f"Unsupported solver backend: {requested_backend}")
    if requested_backend == "exact_enumeration":
        return requested_backend
    try:
        from ortools.sat.python import cp_model  # noqa: F401
    except ImportError:
        if requested_backend == "ortools_cp_sat":
            raise RuntimeError(
                "OR-Tools is not installed; run pip install -e '.[optimization]'"
            ) from None
        return "exact_enumeration"
    return "ortools_cp_sat"


def _solve_with_exact_enumeration(
    requests: tuple[PlanningRequest, ...],
    bom: tuple[BomRequirement, ...],
    batches: tuple[InventoryBatch, ...],
) -> dict[str, int]:
    ranges = [
        range(
            request.minimum_parcels,
            min(request.requested_parcels, request.request_capacity) + 1,
        )
        for request in requests
    ]
    combinations = 1
    for values in ranges:
        combinations *= len(values)
    if combinations > MAX_EXACT_COMBINATIONS:
        raise RuntimeError(
            "Exact planning search is too large; install the OR-Tools optimization extra"
        )
    best_quantities: dict[str, int] | None = None
    best_score: tuple[int, ...] | None = None
    for values in product(*ranges):
        candidate = {
            request.request_id: quantity for request, quantity in zip(requests, values)
        }
        if not _is_feasible(candidate, requests, bom, batches):
            continue
        priority_score = sum(
            (len(requests) - index) * candidate[request.request_id]
            for index, request in enumerate(requests)
        )
        score = (sum(values), priority_score, *values)
        if best_score is None or score > best_score:
            best_score = score
            best_quantities = candidate
    if best_quantities is None:
        raise InfeasiblePlanError("No plan satisfies minimum, capacity and inventory constraints")
    return best_quantities


def _solve_with_ortools(
    requests: tuple[PlanningRequest, ...],
    bom: tuple[BomRequirement, ...],
    batches: tuple[InventoryBatch, ...],
) -> dict[str, int]:
    from ortools.sat.python import cp_model

    model = cp_model.CpModel()
    variables = {
        request.request_id: model.NewIntVar(
            request.minimum_parcels,
            min(request.requested_parcels, request.request_capacity),
            request.request_id,
        )
        for request in requests
    }
    for line_id in {request.production_line_id for request in requests}:
        line_requests = [request for request in requests if request.production_line_id == line_id]
        model.Add(
            sum(variables[request.request_id] for request in line_requests)
            <= line_requests[0].line_capacity
        )
    availability = _availability_by_product(batches)
    for component in {row.component_product_id for row in bom}:
        model.Add(
            sum(
                variables[request.request_id]
                * _bom_quantity(bom, request.parcel_type_id, component)
                for request in requests
            )
            <= availability[component]
        )
    priority_terms = [
        (len(requests) - index) * variables[request.request_id]
        for index, request in enumerate(requests)
    ]
    max_priority_score = sum(
        (len(requests) - index)
        * min(request.requested_parcels, request.request_capacity)
        for index, request in enumerate(requests)
    )
    model.Maximize(
        sum(variables.values()) * (max_priority_score + 1) + sum(priority_terms)
    )
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise InfeasiblePlanError("OR-Tools found no feasible production plan")
    return {
        request.request_id: int(solver.Value(variables[request.request_id]))
        for request in requests
    }


def _is_feasible(
    quantities: dict[str, int],
    requests: tuple[PlanningRequest, ...],
    bom: tuple[BomRequirement, ...],
    batches: tuple[InventoryBatch, ...],
) -> bool:
    for line_id in {request.production_line_id for request in requests}:
        line_requests = [request for request in requests if request.production_line_id == line_id]
        if (
            sum(quantities[request.request_id] for request in line_requests)
            > line_requests[0].line_capacity
        ):
            return False
    availability = _availability_by_product(batches)
    for component in {row.component_product_id for row in bom}:
        required = sum(
            quantities[request.request_id]
            * _bom_quantity(bom, request.parcel_type_id, component)
            for request in requests
        )
        if required > availability[component]:
            return False
    return True


def _assert_feasible_solution(
    quantities: dict[str, int],
    requests: tuple[PlanningRequest, ...],
    bom: tuple[BomRequirement, ...],
    batches: tuple[InventoryBatch, ...],
) -> None:
    if not _is_feasible(quantities, requests, bom, batches):
        raise RuntimeError("Solver returned an infeasible plan")
    for request in requests:
        quantity = quantities[request.request_id]
        if not request.minimum_parcels <= quantity <= min(
            request.requested_parcels, request.request_capacity
        ):
            raise RuntimeError(f"Solver violated request bounds for {request.request_id}")


def _allocate_fefo_reservations(
    plan_id: str,
    quantities: dict[str, int],
    requests: tuple[PlanningRequest, ...],
    bom: tuple[BomRequirement, ...],
    batches: tuple[InventoryBatch, ...],
) -> tuple[BatchReservation, ...]:
    remaining = {
        (batch.product_id, batch.batch_id, batch.warehouse_id): batch.available_eaches
        for batch in batches
    }
    batches_by_product: dict[str, list[InventoryBatch]] = defaultdict(list)
    for batch in batches:
        batches_by_product[batch.product_id].append(batch)
    reservations: list[BatchReservation] = []
    for request in requests:
        requirements = [row for row in bom if row.parcel_type_id == request.parcel_type_id]
        for requirement in requirements:
            required = quantities[request.request_id] * requirement.quantity_per_parcel
            for batch in batches_by_product[requirement.component_product_id]:
                batch_key = (batch.product_id, batch.batch_id, batch.warehouse_id)
                reserved = min(required, remaining[batch_key])
                if reserved <= 0:
                    continue
                reservation_id = deterministic_hash(
                    {
                        "plan_id": plan_id,
                        "request_id": request.request_id,
                        "component_product_id": requirement.component_product_id,
                        "batch_id": batch.batch_id,
                        "warehouse_id": batch.warehouse_id,
                    }
                )
                reservations.append(
                    BatchReservation(
                        reservation_id=reservation_id,
                        request_id=request.request_id,
                        parcel_type_id=request.parcel_type_id,
                        component_product_id=requirement.component_product_id,
                        batch_id=batch.batch_id,
                        warehouse_id=batch.warehouse_id,
                        reserved_eaches=reserved,
                        fefo_priority=batch.fefo_priority,
                    )
                )
                remaining[batch_key] -= reserved
                required -= reserved
                if required == 0:
                    break
            if required:
                raise RuntimeError(
                    f"FEFO reservation could not satisfy {requirement.component_product_id}"
                )
    return tuple(reservations)


def _binding_constraints(
    quantities: dict[str, int],
    requests: tuple[PlanningRequest, ...],
    bom: tuple[BomRequirement, ...],
    batches: tuple[InventoryBatch, ...],
) -> tuple[str, ...]:
    constraints: list[str] = []
    availability = _availability_by_product(batches)
    for component in sorted({row.component_product_id for row in bom}):
        used = sum(
            quantities[request.request_id]
            * _bom_quantity(bom, request.parcel_type_id, component)
            for request in requests
        )
        if used == availability[component]:
            constraints.append(f"component_inventory:{component}")
    for line_id in sorted({request.production_line_id for request in requests}):
        line_requests = [request for request in requests if request.production_line_id == line_id]
        used = sum(quantities[request.request_id] for request in line_requests)
        if used == line_requests[0].line_capacity:
            constraints.append(f"production_line_capacity:{line_id}")
    return tuple(constraints)


def _line_decision_reason(request: PlanningRequest, recommended: int) -> str:
    if recommended == request.requested_parcels:
        return "requested_demand"
    if recommended == request.request_capacity:
        return "request_capacity"
    if request.minimum_parcels and recommended == request.minimum_parcels:
        return "minimum_commitment"
    return "shared_constraints"


def _availability_by_product(batches: tuple[InventoryBatch, ...]) -> dict[str, int]:
    availability: dict[str, int] = defaultdict(int)
    for batch in batches:
        availability[batch.product_id] += batch.available_eaches
    return dict(availability)


def _bom_quantity(
    bom: tuple[BomRequirement, ...],
    parcel_type_id: str,
    component_product_id: str,
) -> int:
    return sum(
        row.quantity_per_parcel
        for row in bom
        if row.parcel_type_id == parcel_type_id
        and row.component_product_id == component_product_id
    )
