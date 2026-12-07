# dbt Lineage

```mermaid
flowchart TD
    A[raw.expected_receipts] --> D[stg_expected_receipts]
    B[raw.receipt_record_history] --> E[stg_receipt_record_history]
    C[raw.receipt_quarantine_current] --> F[stg_receipt_quarantine_current]
    C2[raw.receipt_quarantine_history] --> F2[stg_receipt_quarantine_history]
    V[raw.warehouse_receipts] --> W[stg_warehouse_receipts]
    D --> G[int_receipt_reconciliation]
    E --> M[int_receipt_history_in_eaches]
    N[raw.packaging_conversions] --> M
    M --> O[int_inventory_receipt_movements]
    O --> P[int_inventory_ledger]
    Q[raw.inventory_events] --> P
    P --> R[mart_inventory_ledger]
    P --> S[mart_inventory_balance]
    T[raw.category_selling_cutoffs] --> U[mart_fefo_inventory]
    S --> U
    U --> I[mart_inventory_available]
    U --> PB[mart_planning_inventory_batches]
    W --> G
    F --> G
    F2 --> X[quarantine exclusion test]
    G --> H[mart_receipt_reconciliation]
    I --> J[Versioned production plan]
    K[raw.bill_of_materials] --> J
    L[raw.production_requests] --> J
    PB --> DP[Dynamic constraint solver]
    K --> DP
    L --> DP
    DP --> DR[Versioned plan lines and FEFO reservations]
```

The reconciliation mart answers what was expected, physically confirmed, currently quarantined and validated. Current quarantine contains one unresolved row per logical receipt line; quarantine history preserves every distinct rejected payload for audit without double counting it. Payload history produces receipt and correction movements in canonical eaches. The ledger derives batch balances; category cutoffs and FEFO determine allocatable inventory. Quarantine never joins the ledger. Dynamic planning consumes the governed FEFO batch contract plus versioned BOM and request inputs, then persists explainable plan lines and batch-level reservations.
