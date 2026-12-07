# Dynamic Parcel Planning

## Scenario

| Request | Maximum | Minimum | Biscuit BOM | Snack BOM |
|---|---:|---:|---:|---:|
| Mixed rescue parcel | 100 | 0 | 2 | 1 |
| Snack-heavy parcel | 50 | 20 | 1 | 2 |

The requests share a line capacity of 110 parcels and compete for 450 biscuit units and 123 snack units.

## Recommendation

| Parcel | Recommended |
|---|---:|
| Mixed rescue parcel | 83 |
| Snack-heavy parcel | 20 |
| Total | 103 |

Component usage is 186 biscuits and 123 snacks. Snacks are the binding constraint. The 20-parcel minimum for the snack-heavy request is satisfied, and unused line capacity is retained because no additional parcel can be produced without exceeding snack inventory.

## FEFO reservations

The solver decides parcel quantities at component level. A separate deterministic step allocates those requirements to eligible batches in FEFO order:

- 85 snacks from `LOT-NS-EARLY`.
- 38 snacks from `LOT-NS-LATE`.
- 186 biscuits from `BATCH-BIS-001`.

The plan is persisted only after reservation totals reproduce the BOM demand exactly.

## Objective and trade-off

The primary objective maximizes total rescued parcels. Priority rank breaks ties but cannot trade away total rescued volume. Minimum commitments are hard constraints, not objective weights. This makes commercial commitments explicit and prevents an opaque weighted objective from silently starving a parcel type.

Exact enumeration is appropriate only for this small proof of concept. OR-Tools CP-SAT implements the same contract for larger search spaces and is checked against the exact result in CI.
