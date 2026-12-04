# ADR 0003: Deterministic planning before optimization

**Status:** Accepted

Use deterministic constraint arithmetic for the flagship plan. Introduce OR-Tools only for the later multi-product problem where shared components and capacity create competing feasible allocations.

This maximizes explainability for the first slice and prevents an optimization library from disguising a simple calculation.

