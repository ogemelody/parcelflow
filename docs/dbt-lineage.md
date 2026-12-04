# dbt Lineage

```mermaid
flowchart TD
    A[raw.expected_receipts] --> D[stg_expected_receipts]
    B[raw.warehouse_receipts] --> E[stg_warehouse_receipts]
    C[raw.receipt_quarantine] --> F[stg_receipt_quarantine]
    D --> G[int_receipt_reconciliation]
    E --> G
    F --> G
    G --> H[mart_receipt_reconciliation]
    E --> I[mart_inventory_available]
    I --> J[Versioned production plan]
    K[raw.bill_of_materials] --> J
    L[raw.production_requests] --> J
```

The reconciliation mart answers what was expected, physically confirmed, quarantined and validated. The inventory mart intentionally excludes quarantine. The production decision consumes only governed availability plus the versioned BOM and request.

