# Implementation Plan

## Phase 1 — Planning contract

- Define request, BOM, inventory batch, plan line and batch reservation models.
- Add a solver-neutral planning input and deterministic fingerprint.

## Phase 2 — Feasible recommendation

- Implement exact enumeration for the small executable scenario.
- Add an optional OR-Tools CP-SAT adapter behind the same contract.
- Enforce demand, minimum commitment, request capacity, line capacity and shared inventory.

## Phase 3 — FEFO reservation and persistence

- Read governed BOM, request and FEFO batch inputs from DuckDB.
- Allocate solved component demand across eligible batches by FEFO priority.
- Persist immutable plan header, lines and batch reservations transactionally.
- Return the existing plan on identical replay and version changed inputs.

## Phase 4 — Evidence

- Add unit and acceptance tests for feasibility, oversubscription, replay, versioning and FEFO.
- Add a deterministic scenario script and Streamlit view.
- Update architecture, guardrails, ADR and interview demonstration notes.

## Verification gates

1. Ruff and Python tests pass.
2. dbt build passes.
3. Every planned component allocation is less than or equal to eligible inventory.
4. Every batch reservation follows FEFO and sums to BOM demand.
5. Replaying unchanged inputs creates no duplicate plan rows.
