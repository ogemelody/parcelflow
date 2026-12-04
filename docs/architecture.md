# Architecture

ParcelFlow separates evidence, state, business semantics and decisions.

```mermaid
flowchart TD
    subgraph Evidence
      A[Provider CSV] --> B[Checksum-addressed raw archive]
    end
    subgraph Ingestion
      A --> C[Contract loader]
      D[Provider YAML v1] --> C
      C --> E[Accepted receipts]
      C --> F[Quarantine with reason codes]
    end
    subgraph Warehouse
      E --> G[dbt staging]
      H[Expected receipts] --> G
      G --> I[Validated inventory]
      I --> J[Production planning inputs]
    end
    subgraph Decision
      J --> K[Deterministic planner]
      K --> L[Versioned plan and explanation]
      L --> M[Streamlit demo]
    end
```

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

