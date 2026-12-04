# Feature Specification: ParcelFlow Flagship MVP

**Status:** Approved by user direction on 2026-12-03  
**Business goal:** Turn uncertain warehouse intake into a reliable, explainable parcel-production decision.

## Problem

Production cannot safely be planned from an expected delivery alone. Physical receipt may be short, receipt lines may fail validation, shelf-life rules may make stock ineligible, and two plans must not allocate the same inventory twice.

## Flagship scenario

- 800 biscuit units are expected.
- 500 units are physically reported by the warehouse.
- A 50-unit line lacks a usable best-before date and is quarantined.
- 450 units are validated and eligible.
- Each parcel requires two biscuit units.
- The pre-receipt plan of 400 parcels is revised to 225.
- Replaying the same file does not create additional inventory.

## Functional requirements

### FR-001 Source preservation
The system must archive the byte-identical input before validation. Its SHA-256 checksum is the immutable ingestion identity.

### FR-002 Configuration-driven integration
Provider field mapping, schema version, required fields, business key, date formats and invalid-record action must live in versioned YAML rather than provider-specific transformation code.

### FR-003 Contract enforcement
The system must reject unsupported contract versions, distinguish batch-fatal structural errors from row-level errors, and attach machine-readable reason codes to quarantined records.

### FR-004 Idempotent receipt state
A deterministic key must identify a logical receipt line. Reprocessing an identical input must update/no-op that line, not add another inventory movement.

### FR-005 Inventory availability
Only accepted receipt quantities may contribute to available inventory. Quarantined quantity must remain visible for investigation but unavailable for allocation.

### FR-006 Explainable plan
The plan must show requested quantity, BOM requirement, validated availability, binding constraint, recommended quantity and inventory reserved.

### FR-007 Testable orchestration
Airflow must coordinate ingestion, dbt build/tests and plan generation, while business logic remains callable and testable outside Airflow.

## Non-functional requirements

- Synthetic data only.
- Deterministic results for the same inputs and rules.
- Replayable from immutable source files.
- Modular ingestion, transformation, planning and presentation layers.
- Local-first implementation with a clear Redshift/AWS migration path.
- No statements presented as facts about internal Too Good To Go systems.

## Out of scope for the first executable slice

- Forecasting demand.
- Route optimization.
- Real-time streaming.
- Multi-warehouse network optimization.
- Customer pricing.
- Full returns, donation and cost allocation implementation; these remain designed extensions.

## Acceptance criteria

1. The source archive contains one checksum-addressed copy after one or multiple replays.
2. The ingestion audit reports 500 received, 450 accepted and 50 quarantined units.
3. The invalid line has reason `MISSING_BEST_BEFORE_DATE`.
4. Available biscuit inventory equals 450 units.
5. Recommended production equals `min(400 requested, floor(450 / 2)) = 225` parcels.
6. Reserved biscuit inventory equals 450 and remaining allocatable inventory equals zero.
7. Replaying the input leaves accepted inventory at 450.
8. Unit tests, acceptance tests and dbt tests pass.

