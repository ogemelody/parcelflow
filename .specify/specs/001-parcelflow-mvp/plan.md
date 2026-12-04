# Implementation Plan

## Phase 1 — Foundation and decisions

Define the bounded MVP, domain language, architecture, trade-offs, acceptance tests and synthetic contracts.

## Phase 2 — Provider ingestion

Archive source bytes, load a versioned provider configuration, normalize heterogeneous fields, calculate deterministic keys, quarantine invalid rows and merge accepted current state with dlt/DuckDB.

## Phase 3 — Inventory and planning

Use dbt to model expected versus confirmed receipts and validated availability. Generate an immutable, versioned plan from requested demand, BOM quantities and capacity constraints.

## Phase 4 — Demonstration and orchestration

Expose operational impact in Streamlit. Coordinate tasks in Airflow without putting business logic inside the DAG.

## Phase 5 — Expansion

Add packaging conversions, FEFO allocations, shared-component optimization with OR-Tools, effective-dated rate cards, finance reconciliation, returns and donation lineage.

## Verification gates

Each phase is complete only when its automated tests pass, its documentation explains the decision, and its changes are committed on a feature branch before merge to `main`.

