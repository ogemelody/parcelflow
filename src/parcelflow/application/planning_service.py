from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from parcelflow.domain.models import ProductionPlan
from parcelflow.domain.planning import create_production_plan


def create_and_persist_flagship_plan(database_path: Path) -> ProductionPlan:
    """Read governed planning inputs, create a decision and persist it immutably."""
    import duckdb

    with duckdb.connect(str(database_path)) as connection:
        connection.execute("create schema if not exists decision")
        connection.execute(
            """
            create table if not exists decision.production_plans (
                plan_id varchar primary key,
                plan_version integer not null,
                request_id varchar not null,
                parcel_type_id varchar not null,
                requested_parcels integer not null,
                available_component_units integer not null,
                units_per_parcel integer not null,
                production_capacity integer not null,
                recommended_parcels integer not null,
                reserved_component_units integer not null,
                remaining_component_units integer not null,
                binding_constraint varchar not null,
                status varchar not null,
                explanation varchar not null,
                input_fingerprint varchar not null,
                created_at timestamp not null
            )
            """
        )
        row = connection.execute(
            """
            select
                r.request_id,
                r.parcel_type_id,
                cast(r.requested_parcels as integer),
                cast(i.available_units as integer),
                cast(b.quantity_per_parcel as integer),
                cast(r.production_capacity as integer)
            from raw.production_requests r
            join raw.bill_of_materials b using (parcel_type_id)
            join analytics.mart_inventory_available i
              on i.product_id = b.component_product_id
            where r.request_id = 'REQ-2026-1203'
            qualify row_number() over (
                partition by r.request_id, b.component_product_id
                order by cast(b.bom_version as integer) desc
            ) = 1
            order by cast(r.requested_at as timestamp) desc
            limit 1
            """
        ).fetchone()
        if row is None:
            raise RuntimeError("Planning inputs are incomplete")
        reserved_by_other_requests = connection.execute(
            """
            select coalesce(sum(reserved_component_units), 0)
            from decision.production_plans
            where status = 'ACTIVE' and request_id <> ? and parcel_type_id = ?
            """,
            [row[0], row[1]],
        ).fetchone()[0]
        allocatable_units = max(0, row[3] - reserved_by_other_requests)
        plan = create_production_plan(
            request_id=row[0],
            parcel_type_id=row[1],
            requested_parcels=row[2],
            available_component_units=allocatable_units,
            units_per_parcel=row[4],
            production_capacity=row[5],
        )
        existing = connection.execute(
            """
            select plan_version, created_at
            from decision.production_plans
            where input_fingerprint = ?
            """,
            [plan.input_fingerprint],
        ).fetchone()
        if existing:
            return replace(plan, plan_version=existing[0], created_at=existing[1])
        next_version = connection.execute(
            """
            select coalesce(max(plan_version), 0) + 1
            from decision.production_plans
            where request_id = ?
            """,
            [plan.request_id],
        ).fetchone()[0]
        plan = replace(plan, plan_version=next_version)
        connection.execute("begin transaction")
        connection.execute(
            "update decision.production_plans set status = 'SUPERSEDED' where request_id = ? and status = 'ACTIVE'",
            [plan.request_id],
        )
        connection.execute(
            """
            insert into decision.production_plans
            values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                plan.plan_id,
                plan.plan_version,
                plan.request_id,
                plan.parcel_type_id,
                plan.requested_parcels,
                plan.available_component_units,
                plan.units_per_parcel,
                plan.production_capacity,
                plan.recommended_parcels,
                plan.reserved_component_units,
                plan.remaining_component_units,
                plan.binding_constraint,
                plan.status,
                plan.explanation,
                plan.input_fingerprint,
                plan.created_at,
            ],
        )
        connection.execute("commit")
    return plan

