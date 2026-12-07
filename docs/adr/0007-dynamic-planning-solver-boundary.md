# ADR 0007: Solver-neutral dynamic planning with deterministic fallback

## Status

Accepted for Milestone 003.

## Context

Multiple parcel types now compete for shared component inventory and production capacity. A sequence of independent `min()` calculations can oversubscribe inventory because each calculation may observe the same stock.

## Decision

Represent planning as one constrained decision over all requests. Keep the domain contract independent of a solver implementation. Use deterministic exact enumeration for the small proof-of-concept search space and provide an OR-Tools CP-SAT adapter selected by `auto` when the optional dependency is installed.

The objective maximizes total produced parcels first and uses request priority only as a deterministic tie-breaker. Minimum commitments, request capacities, shared line capacity and component availability are hard constraints. FEFO allocation happens after solving and must reproduce the solved component totals exactly before persistence.

## Consequences

- The local demonstration remains executable without a heavy optimization dependency.
- The same inputs can be validated against OR-Tools when installed.
- Exact enumeration is intentionally limited to small scenarios and is not presented as a production-scale optimizer.
- A plan is rejected rather than partially persisted when constraints or FEFO reservations cannot be satisfied.
