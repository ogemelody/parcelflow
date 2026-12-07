# Feature Specification: Dynamic Parcel Planning

**Status:** Implemented and verified on 2026-12-05  
**Branch:** `feature/003-dynamic-parcel-planning`

## Purpose

Convert validated, FEFO-eligible batch inventory into a feasible multi-parcel production recommendation without reserving the same component twice.

## User stories

### US-001 Shared-component planning

As a production planner, I can plan multiple parcel types that compete for the same components.

**Acceptance:** recommended quantities satisfy every BOM requirement and never consume more component inventory than is available.

### US-002 Capacity and minimum commitments

As an operations lead, I can constrain production by request-level capacity, shared line capacity and a minimum commercial commitment.

**Acceptance:** every solution respects request bounds and shared capacity; an infeasible minimum commitment fails without persisting a partial plan.

### US-003 FEFO reservation

As a warehouse operator, I can see which eligible batches are reserved for the plan.

**Acceptance:** component demand is allocated by ascending FEFO priority, ineligible stock is excluded and batch reservations sum exactly to planned BOM demand.

### US-004 Versioned, explainable decisions

As an auditor, I can replay identical inputs safely and understand why the plan is constrained.

**Acceptance:** identical inputs return the same plan; changed governed inputs create a new version; the plan records solver, constraints, quantities and binding components.

### US-005 Solver boundary

As a platform owner, I can use a transparent exact solver for the executable proof of concept and switch to OR-Tools CP-SAT without changing planning semantics.

**Acceptance:** both backends implement the same request, BOM, inventory and capacity contract; `auto` selects OR-Tools when installed and otherwise uses deterministic exact enumeration.

## Flagship dynamic scenario

- Mixed parcel: 2 biscuits and 1 snack; minimum 0; maximum 100.
- Snack-heavy parcel: 1 biscuit and 2 snacks; minimum 20; maximum 50.
- Shared line capacity: 110 parcels.
- Eligible inventory: 450 biscuits and 123 snacks across FEFO batches.
- Expected recommendation: 83 mixed parcels and 20 snack-heavy parcels.
- Binding component: snacks, with all 123 eligible units reserved.

## Non-functional guardrails

- Planning inputs and outputs are deterministic and hashable.
- No plan is persisted unless all constraints and reservation invariants pass.
- Reservations are stored at batch level and linked to plan, request and component.
- Exact replay is idempotent.
- The existing single-parcel flagship plan remains backward compatible.
- All examples remain synthetic and make no claim about Too Good To Go internal systems.
