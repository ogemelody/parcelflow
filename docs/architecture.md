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
      U --> I[Validated allocatable inventory]
      I --> J[Production planning inputs]
    end
    subgraph Decision
      J --> K[Deterministic planner]
      K --> L[Versioned plan and explanation]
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

