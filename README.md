# ParcelFlow

**Inventory-to-parcel decision intelligence for unpredictable surplus supply.**

ParcelFlow is a synthetic proof of concept that turns warehouse intake into governed inventory and explainable parcel-production recommendations. It was built to demonstrate data engineering judgment across ingestion, data contracts, inventory semantics, optimization, reliability and operational decision support.

> This project uses synthetic data and public information. It does not represent or claim knowledge of Too Good To Go's internal architecture, rules or systems.

## What sparked my curiosity

The idea came from the Marketplace Universe podcast episode [Inside Too Good To Go: 4 Million Parcels, Zero Forecast — And Why It Works](https://marketplace-universe.com/captivate-podcast/inside-too-good-to-go-4-million-parcels-zero-forecast-and-why-it-works-ltm163/), featuring Too Good To Go Germany and Spring GDS.

The discussion highlighted an unusual operating reality: surplus inventory cannot be planned like stable retail supply. The warehouse may only know the actual quantity and shelf-life when goods physically arrive. That confirmed intake then influences parcel composition, kitting capacity and what can be offered to consumers.

That led to the engineering question behind ParcelFlow:

> How can a data platform preserve uncertain source events, establish trustworthy available inventory and revise production without overselling stock or hiding operational exceptions?

## Problem statement

A provider is expected to deliver **800 biscuit units**. Only **500 arrive**, and **50 cannot be validated** because required shelf-life information is missing.

ParcelFlow must preserve the original payload, quarantine the invalid line, expose **450 validated units**, and revise the provisional plan from **400 to 225 parcels** at two biscuit units per parcel. Replaying the same file must not duplicate inventory.

![ParcelFlow operational decision](docs/images/parcelflow-operational-decision.png)

## Implementation


```mermaid
flowchart LR
    A[Provider files] --> B[Immutable archive]
    A --> C[dlt ingestion]
    D[Versioned YAML contract] --> C
    C --> E[(DuckDB raw)]
    C --> Q[Quarantine]
    E --> F[dbt inventory models]
    F --> G[Planning service]
    G --> H[Streamlit operations view]
    I[Airflow DAG] --> C
    I --> F
    I --> G
```

- **Ingestion:** Python and dlt normalize heterogeneous Spring GDS and Northstar files through provider-specific YAML contracts.
- **Inventory:** dbt converts packaging units to eaches, builds a signed movement ledger, reconciles expected and confirmed receipts, and derives FEFO-eligible inventory.
- **Planning:** Python and OR-Tools evaluate BOM, shared-component inventory, minimum commitments and production capacity in one coordinated decision.
- **Operations:** Airflow defines retries, dependencies and publication gates; Streamlit exposes reconciliation, quarantine, replay, health and planning evidence.

### Replay remains visible without duplicating inventory

Every ingestion attempt receives its own run ID for operational auditability. The `archive_already_existed` flag proves that a repeated source file was recognized; deterministic keys and payload hashes prevent that replay from creating another inventory movement.

![ParcelFlow replay and ingestion audit](docs/images/parcelflow-replay-audit.png)

### Competing parcel recipes are planned together

The planning service recommends **103 parcels** across two recipes while respecting BOM, minimum commitment, line-capacity and shared-inventory constraints. It identifies `SNACK-002` as the binding constraint and reserves its physical batches in FEFO order.

![ParcelFlow shared-inventory production plan](docs/images/parcelflow-shared-inventory-plan.png)

## Engineering decisions and trade-offs

| Decision | Why it earned its place | Trade-off accepted                                                                                                          |
|---|---|-----------------------------------------------------------------------------------------------------------------------------|
| Configuration-driven provider contracts | New column mappings, delimiters and validation rules can be introduced without duplicating ingestion logic. Contract versions make schema evolution explicit. | Configuration handles known variation genuinely different source behavior still requires code.                              |
| Immutable raw archive plus current and history tables | Source evidence can be replayed, while consumers get a clear current state and auditors retain corrections. | More storage and more tables than an overwrite-only design.                                                                 |
| Row quarantine versus batch rejection | An invalid row is isolated without discarding valid stock; a missing required column rejects the batch because its meaning cannot be trusted. | Partial acceptance requires careful reconciliation and operational ownership of the quarantine queue.                       |
| Deterministic business keys and payload hashes | Identical replay becomes a no-op, while a changed payload on the same business key is treated as a correction. | Hash stability depends on canonical serialization and governed key definitions.                                             |
| Signed inventory ledger instead of mutable balances | Receipts, corrections, consumption, returns, donations and adjustments remain traceable; balances are derived rather than silently overwritten. | Queries are more involved and event semantics must be tightly tested.                                                       |
| Canonical eaches with effective-dated packaging conversion | Cases and pallets can be compared consistently without losing the source unit or historical conversion context. | Requires maintained product-packaging reference data.                                                                       |
| FEFO with category selling cutoffs | Inventory is prioritized by commercial shelf-life eligibility, not arrival order alone. | FEFO is more data-dependent than FIFO and fails safely when best-before data is absent.                                     |
| dbt for transformations, Python for optimization | dbt provides declarative lineage and tests; the planning service handles BOM and shared-capacity constraints that are awkward to express as SQL models. | Native dbt lineage ends at the governed planning marts decision lineage continues in versioned plan and reservation tables. |
| DuckDB as a local warehouse substitute | The complete scenario is reproducible and inexpensive to run locally while preserving warehouse-style SQL modeling. | It does not reproduce Redshift concurrency, workload management, distribution or operational scale.                         |

## Lineage and quality evidence

The dbt graph makes the control path visible: raw receipts and packaging rules feed staged models, the movement ledger, inventory balance, FEFO eligibility and the planning inventory mart. Singular tests enforce quarantine exclusion, inventory conservation, non-negative balances and reservation validity.

![ParcelFlow dbt lineage](docs/images/parcelflow-dbt-lineage.png)

The current suite runs **22 Python tests** and **49 dbt nodes**: covering clean load, replay, correction, schema evolution, packaging, ledger integrity, FEFO and shared-inventory planning.

## Run locally

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev,optimization]'

python scripts/run_dynamic_planning_demo.py
python -m pytest
streamlit run streamlit/app.py
```

Generate the interactive dbt lineage:

```bash
export PARCELFLOW_DB_PATH="$(pwd)/data/warehouse/parcelflow.duckdb"
dbt build --project-dir dbt --profiles-dir dbt
dbt docs generate --project-dir dbt --profiles-dir dbt
dbt docs serve --project-dir dbt --profiles-dir dbt --port 8080
```

Further detail: [architecture](docs/architecture.md), [guardrails](docs/guardrails.md), [engineering decisions](docs/engineering-decisions.md), and the [dynamic-planning ADR](docs/adr/0007-dynamic-planning-solver-boundary.md).
