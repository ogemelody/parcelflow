from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from pathlib import Path

from parcelflow.domain.dynamic_planning import create_dynamic_plan
from parcelflow.domain.models import (
    BomRequirement,
    DynamicProductionPlan,
    InventoryBatch,
    PlanningRequest,
)


def create_and_persist_dynamic_plan(
    database_path: Path,
    *,
    scenario_id: str = "DYNAMIC-2026-1205",
    solver_backend: str = "auto",
) -> DynamicProductionPlan:
    """Read governed planning inputs and transactionally persist one feasible decision."""
    import duckdb

    with duckdb.connect(str(database_path)) as connection:
        _ensure_decision_tables(connection)
        requests = _read_requests(connection, scenario_id)
        bom = _read_bom(connection, requests)
        batches = _read_allocatable_batches(connection, scenario_id)
        plan = create_dynamic_plan(
            requests=requests,
            bom=bom,
            inventory_batches=batches,
            solver_backend=solver_backend,
        )
        existing = connection.execute(
            """
            select plan_version, status, solver_backend, created_at
            from decision.dynamic_plan_runs
            where input_fingerprint = ?
            """,
            [plan.input_fingerprint],
        ).fetchone()
        if existing:
            return replace(
                plan,
                plan_version=int(existing[0]),
                status=existing[1],
                solver_backend=existing[2],
                created_at=existing[3],
            )
        next_version = connection.execute(
            """
            select coalesce(max(plan_version), 0) + 1
            from decision.dynamic_plan_runs
            where scenario_id = ?
            """,
            [scenario_id],
        ).fetchone()[0]
        plan = replace(plan, plan_version=int(next_version))
        _persist_plan(connection, plan)
        return plan


def _read_requests(connection, scenario_id: str) -> tuple[PlanningRequest, ...]:
    rows = connection.execute(
        """
        select
            request_id,
            scenario_id,
            parcel_type_id,
            production_line_id,
            cast(requested_parcels as integer),
            cast(minimum_parcels as integer),
            cast(request_capacity as integer),
            cast(line_capacity as integer),
            cast(priority_rank as integer)
        from raw.production_requests
        where scenario_id = ?
        order by cast(priority_rank as integer), request_id
        """,
        [scenario_id],
    ).fetchall()
    if not rows:
        raise RuntimeError(f"No production requests found for scenario {scenario_id}")
    return tuple(PlanningRequest(*row) for row in rows)


def _read_bom(connection, requests: tuple[PlanningRequest, ...]) -> tuple[BomRequirement, ...]:
    parcel_types = [request.parcel_type_id for request in requests]
    placeholders = ", ".join("?" for _ in parcel_types)
    rows = connection.execute(
        f"""
        select parcel_type_id, component_product_id, quantity_per_parcel, bom_version
        from (
            select
                parcel_type_id,
                component_product_id,
                cast(quantity_per_parcel as integer) as quantity_per_parcel,
                cast(bom_version as integer) as bom_version,
                row_number() over (
                    partition by parcel_type_id, component_product_id
                    order by cast(bom_version as integer) desc
                ) as version_rank
            from raw.bill_of_materials
            where parcel_type_id in ({placeholders})
        )
        where version_rank = 1
        order by parcel_type_id, component_product_id
        """,
        parcel_types,
    ).fetchall()
    return tuple(BomRequirement(*row) for row in rows)


def _read_allocatable_batches(
    connection,
    scenario_id: str,
) -> tuple[InventoryBatch, ...]:
    rows = connection.execute(
        """
        with other_active_reservations as (
            select
                r.component_product_id as product_id,
                r.batch_id,
                r.warehouse_id,
                sum(r.reserved_eaches) as reserved_eaches
            from decision.dynamic_plan_reservations r
            join decision.dynamic_plan_runs p using (plan_id)
            where p.status = 'ACTIVE'
              and p.scenario_id <> ?
            group by 1, 2, 3
        )
        select
            b.product_id,
            b.batch_id,
            b.warehouse_id,
            cast(b.available_eaches - coalesce(r.reserved_eaches, 0) as integer),
            b.best_before_date,
            cast(b.fefo_priority as integer)
        from analytics.mart_planning_inventory_batches b
        left join other_active_reservations r
          using (product_id, batch_id, warehouse_id)
        where b.available_eaches - coalesce(r.reserved_eaches, 0) > 0
        order by b.product_id, b.fefo_priority, b.batch_id
        """,
        [scenario_id],
    ).fetchall()
    return tuple(
        InventoryBatch(
            product_id=row[0],
            batch_id=row[1],
            warehouse_id=row[2],
            available_eaches=int(row[3]),
            best_before_date=(
                row[4] if isinstance(row[4], date) else date.fromisoformat(str(row[4]))
            ),
            fefo_priority=int(row[5]),
        )
        for row in rows
    )


def _ensure_decision_tables(connection) -> None:
    connection.execute("create schema if not exists decision")
    connection.execute(
        """
        create table if not exists decision.dynamic_plan_runs (
            plan_id varchar primary key,
            plan_version integer not null,
            scenario_id varchar not null,
            solver_backend varchar not null,
            status varchar not null,
            total_recommended_parcels integer not null,
            binding_constraints_json varchar not null,
            explanation varchar not null,
            input_fingerprint varchar not null unique,
            created_at timestamp not null
        )
        """
    )
    connection.execute(
        """
        create table if not exists decision.dynamic_plan_lines (
            plan_id varchar not null,
            request_id varchar not null,
            parcel_type_id varchar not null,
            requested_parcels integer not null,
            minimum_parcels integer not null,
            request_capacity integer not null,
            recommended_parcels integer not null,
            decision_reason varchar not null,
            primary key (plan_id, request_id)
        )
        """
    )
    connection.execute(
        """
        create table if not exists decision.dynamic_plan_reservations (
            reservation_id varchar primary key,
            plan_id varchar not null,
            request_id varchar not null,
            parcel_type_id varchar not null,
            component_product_id varchar not null,
            batch_id varchar not null,
            warehouse_id varchar not null,
            reserved_eaches integer not null,
            fefo_priority integer not null
        )
        """
    )


def _persist_plan(connection, plan: DynamicProductionPlan) -> None:
    connection.execute("begin transaction")
    try:
        connection.execute(
            """
            update decision.dynamic_plan_runs
            set status = 'SUPERSEDED'
            where scenario_id = ? and status = 'ACTIVE'
            """,
            [plan.scenario_id],
        )
        connection.execute(
            """
            insert into decision.dynamic_plan_runs values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                plan.plan_id,
                plan.plan_version,
                plan.scenario_id,
                plan.solver_backend,
                plan.status,
                plan.total_recommended_parcels,
                json.dumps(plan.binding_constraints),
                plan.explanation,
                plan.input_fingerprint,
                plan.created_at,
            ],
        )
        connection.executemany(
            "insert into decision.dynamic_plan_lines values (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                [
                    plan.plan_id,
                    line.request_id,
                    line.parcel_type_id,
                    line.requested_parcels,
                    line.minimum_parcels,
                    line.request_capacity,
                    line.recommended_parcels,
                    line.decision_reason,
                ]
                for line in plan.lines
            ],
        )
        connection.executemany(
            "insert into decision.dynamic_plan_reservations values (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                [
                    reservation.reservation_id,
                    plan.plan_id,
                    reservation.request_id,
                    reservation.parcel_type_id,
                    reservation.component_product_id,
                    reservation.batch_id,
                    reservation.warehouse_id,
                    reservation.reserved_eaches,
                    reservation.fefo_priority,
                ]
                for reservation in plan.reservations
            ],
        )
        connection.execute("commit")
    except Exception:
        connection.execute("rollback")
        raise
