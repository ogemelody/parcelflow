from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import duckdb

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = ROOT / "data" / "warehouse" / "parcelflow.duckdb"

st.set_page_config(page_title="ParcelFlow", page_icon="📦", layout="wide")
st.markdown(
    """
    <style>
      .block-container {padding-top: 2rem; max-width: 1200px;}
      .pf-kicker {color:#137CC1; font-weight:700; letter-spacing:.08em; font-size:.8rem;}
      .pf-note {background:#F5F7FA; border-left:4px solid #EAA925; padding:1rem; border-radius:.4rem;}
    </style>
    """,
    unsafe_allow_html=True,
)
st.markdown('<div class="pf-kicker">INVENTORY-TO-PARCEL DECISION INTELLIGENCE</div>', unsafe_allow_html=True)
st.title("ParcelFlow operational decision")
st.caption("Synthetic proof of concept — not a representation of internal Too Good To Go systems")

flagship_action, dynamic_action = st.columns(2)
if flagship_action.button("Run or replay flagship receipt", type="primary"):
    with st.spinner("Archiving, validating, transforming and replanning…"):
        completed = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "run_flagship_demo.py")],
            cwd=ROOT,
            check=False,
            text=True,
            capture_output=True,
        )
    if completed.returncode:
        st.error("The pipeline failed. Inspect the error without publishing a plan.")
        st.code(completed.stderr)
    else:
        st.success("Pipeline completed. Replays do not duplicate inventory.")

if dynamic_action.button("Run shared-inventory planning scenario"):
    with st.spinner("Solving shared BOM, capacity and FEFO reservation constraints…"):
        completed = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "run_dynamic_planning_demo.py")],
            cwd=ROOT,
            check=False,
            text=True,
            capture_output=True,
        )
    if completed.returncode:
        st.error("Dynamic planning failed. No partial plan was published.")
        st.code(completed.stderr)
    else:
        st.success("Dynamic plan completed without inventory oversubscription.")

if not DATABASE_PATH.exists():
    st.info("Run the flagship receipt to create the local analytical database.")
    st.stop()

with duckdb.connect(str(DATABASE_PATH), read_only=True) as connection:
    reconciliation = connection.execute(
        """
        select * from analytics.mart_receipt_reconciliation
        where delivery_id = 'DEL-2026-1203'
        """
    ).fetchdf()
    quarantine = connection.execute(
        """
        select
            c.delivery_id,
            c.line_id,
            c.product_id,
            c.quantity_received,
            c.reason_code,
            c.reason_detail,
            (
                select count(*)
                from raw.receipt_quarantine_history h
                where h.quarantine_record_key = c.quarantine_record_key
            ) as rejected_versions
        from raw.receipt_quarantine_current c
        """
    ).fetchdf()
    quarantine_history = connection.execute(
        """
        select delivery_id, line_id, product_id, quantity_received, reason_code,
               contract_version, ingestion_run_id, ingested_at
        from raw.receipt_quarantine_history
        order by ingested_at desc
        """
    ).fetchdf()
    plan = connection.execute(
        """
        select * from decision.production_plans
        qualify row_number() over (order by created_at desc) = 1
        """
    ).fetchdf()
    audit = connection.execute(
        """
        select ingestion_run_id, archive_already_existed, accepted_units, quarantined_units,
               ingested_at
        from raw.ingestion_audit order by ingested_at desc
        """
    ).fetchdf()
    fefo = connection.execute(
        """
        select product_id, batch_id, balance_eaches, best_before_date,
               remaining_shelf_life_days, is_allocation_eligible, fefo_priority
        from analytics.mart_fefo_inventory
        order by product_id, fefo_priority nulls last, best_before_date
        """
    ).fetchdf()
    health = connection.execute(
        """
        select ingestion_run_id, received_units, quarantine_rate, freshness_minutes,
               correction_records, replay_detected, health_status
        from monitoring.mart_pipeline_health
        order by evaluated_at desc
        """
    ).fetchdf()
    has_dynamic_plan = connection.execute(
        """
        select count(*)
        from information_schema.tables
        where table_schema = 'decision' and table_name = 'dynamic_plan_runs'
        """
    ).fetchone()[0]
    if has_dynamic_plan:
        dynamic_plan = connection.execute(
            """
            select * from decision.dynamic_plan_runs
            where status = 'ACTIVE'
            order by created_at desc
            limit 1
            """
        ).fetchdf()
        if not dynamic_plan.empty:
            active_plan_id = dynamic_plan.iloc[0]["plan_id"]
            dynamic_lines = connection.execute(
                """
                select request_id, parcel_type_id, requested_parcels,
                       minimum_parcels, request_capacity, recommended_parcels,
                       decision_reason
                from decision.dynamic_plan_lines
                where plan_id = ?
                order by request_id
                """,
                [active_plan_id],
            ).fetchdf()
            dynamic_reservations = connection.execute(
                """
                select request_id, component_product_id, batch_id,
                       reserved_eaches, fefo_priority
                from decision.dynamic_plan_reservations
                where plan_id = ?
                order by component_product_id, fefo_priority, request_id
                """,
                [active_plan_id],
            ).fetchdf()
        else:
            dynamic_lines = None
            dynamic_reservations = None
    else:
        dynamic_plan = None
        dynamic_lines = None
        dynamic_reservations = None

row = reconciliation.iloc[0]
plan_row = plan.iloc[0]
metrics = st.columns(5)
metrics[0].metric("Expected", f"{row.expected_units:,}")
metrics[1].metric("Physically received", f"{row.confirmed_units:,}", "−300 vs expected")
metrics[2].metric("Quarantined", f"{row.quarantined_units:,}")
metrics[3].metric("Validated available", f"{row.validated_units:,}")
metrics[4].metric("Recommended parcels", f"{plan_row.recommended_parcels:,}", "−175 vs provisional")

st.subheader("Why the plan changed")
st.markdown(f'<div class="pf-note">{plan_row.explanation}</div>', unsafe_allow_html=True)

left, right = st.columns(2)
with left:
    st.subheader("Receipt reconciliation")
    st.dataframe(reconciliation, hide_index=True, use_container_width=True)
with right:
    st.subheader("Open quarantine work queue")
    st.dataframe(quarantine, hide_index=True, use_container_width=True)

with st.expander("Quarantine payload history"):
    st.caption("Distinct rejected versions are retained for audit but are not summed as current stock.")
    st.dataframe(quarantine_history, hide_index=True, use_container_width=True)

st.subheader("Replay and ingestion audit")
st.dataframe(audit, hide_index=True, use_container_width=True)

left, right = st.columns(2)
with left:
    st.subheader("Batch inventory and FEFO")
    st.dataframe(fefo, hide_index=True, use_container_width=True)
with right:
    st.subheader("Operational health gates")
    st.dataframe(health, hide_index=True, use_container_width=True)

st.subheader("Shared-inventory production plan")
if dynamic_plan is None or dynamic_plan.empty:
    st.info("Run the shared-inventory planning scenario to create a multi-parcel plan.")
else:
    dynamic_row = dynamic_plan.iloc[0]
    st.markdown(f'<div class="pf-note">{dynamic_row.explanation}</div>', unsafe_allow_html=True)
    planning_left, planning_right = st.columns(2)
    with planning_left:
        st.caption("Parcel recommendations")
        st.dataframe(dynamic_lines, hide_index=True, use_container_width=True)
    with planning_right:
        st.caption("FEFO batch reservations")
        st.dataframe(dynamic_reservations, hide_index=True, use_container_width=True)

