# Architecture

ParcelFlow separates evidence, state, business semantics and decisions.

```mermaid
flowchart TD
    subgraph Evidence
      A[Provider CSV] --> B[Checksum-addressed raw archive]
    end
    subgraph Ingestion
      A --> C[Contract loader]
      D[Versioned provider YAML] --> C
      C --> E[Current receipt state]
      C --> N[Payload history]
      C --> F[Quarantine with reason codes]
    end
    subgraph Warehouse
      E --> G[dbt staging]
      N --> O[Correction deltas]
      H[Expected receipts] --> G
      O --> P[Signed inventory ledger]
      Q[Returns / consumption / donation / adjustments] --> P
      R[Effective packaging conversions] --> P
      P --> S[Batch balances]
      T[Category selling cutoffs] --> U[FEFO eligibility and priority]
      S --> U
      U --> I[FEFO planning batches]
      I --> J[Requests plus versioned BOM]
    end
    subgraph Decision
      J --> K[Solver-neutral constraint model]
      K --> K1[Exact enumeration or OR-Tools CP-SAT]
      K1 --> L[Versioned plan and explanation]
      L --> L1[FEFO batch reservations]
      L --> M[Streamlit demo]
    end
    subgraph Operations
      V[Ingestion audit] --> W[Health metrics]
      X[Threshold configuration] --> W
      W --> Y{Quality gate}
      Y -->|pass| G
      Y -->|fail| Z[Block publication]
    end
```

## Failure semantics

| Failure class | Example | Response |
|---|---|---|
| Deterministic contract | Unsupported schema version | Fail fast; no retry |
| Row quality | Missing best-before date | Quarantine row; continue valid independent rows |
| Quality gate | Quarantine threshold exceeded | Block dbt/planning publication |
| Transient dependency | Temporary warehouse/network timeout | Retry with bounded attempts |
| Exact replay | Same file checksum and payload hashes | Audit the run; no duplicate state/history |
| Correction | Same business key, changed payload | Update current state; preserve history; ledger only the delta |
| Infeasible plan | Minimum, capacity or inventory constraints conflict | Fail without persisting a partial plan |
| Exact plan replay | Same requests, BOM and available batches | Return existing plan and reservations |
| Changed planning input | Governed fingerprint changes | Create next version and supersede prior active plan |

## Production mapping

| Local component | Production analogue |
|---|---|
| Local CSV drop | S3 landing prefix or managed file transfer |
| Checksum archive | Versioned S3 raw zone with object metadata |
| dlt | Containerized ingestion job |
| DuckDB | Amazon Redshift |
| Local Airflow | Managed Airflow or existing orchestration platform |
| Streamlit | Internal operational application or BI semantic layer |

DuckDB is not presented as a scalable substitute for Redshift. It keeps the proof of concept executable while preserving SQL, dimensional modeling, contracts and orchestration boundaries that transfer to a cloud warehouse.

