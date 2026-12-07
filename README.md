# ParcelFlow

ParcelFlow is a synthetic proof of concept for inventory-to-parcel decision intelligence. It demonstrates how uncertain warehouse receipts become validated inventory and an explainable, capacity-aware production recommendation.

The flagship scenario starts with 800 expected biscuit units. The warehouse reports 500 units, 50 of which fail the receipt contract. ParcelFlow preserves the source, quarantines the invalid line, exposes 450 validated units and revises production from 400 to 225 parcels at two biscuit units per parcel.

> This project is inspired by public discussion of the Too Good To Go Parcels operating model. It does not claim to represent Too Good To Go's internal architecture, data, rules or systems.

## Implemented engineering evidence

| Claim | Executable evidence |
|---|---|
| Configuration-driven ingestion | Spring GDS CSV and heterogeneous Northstar semicolon CSV use the same normalizer with separate YAML contracts |
| Versioned contracts | Spring v1 and additive v2 are accepted; unsupported versions fail before load |
| Replay safety | File checksum archive and payload-hash merge keep one current record and one identical history version |
| Quarantine state/history | One unresolved state per logical line drives reconciliation; distinct rejected payloads remain auditable without double counting |
| Correction handling | Same business key plus changed payload updates current state, retains both versions and creates only the ledger delta |
| Complete ledger | Receipts, corrections, returns, production consumption, donations and physical adjustments are signed movements |
| Packaging hierarchy | Effective-dated CASE/PALLET-to-EACH conversion produces canonical quantities |
| FEFO | Batch balances are screened by category cutoff and prioritized by earliest eligible best-before date |
| Operational monitoring | Freshness, volume, quarantine, replay, correction and reconciliation metrics produce a publication gate |
| Failure recovery | Transient failures retry; contract and quality failures fail fast; Airflow blocks dbt/planning behind the gate |
| Shared-component planning | Two parcel types are solved together against BOM, minimum, request, line-capacity and shared-inventory constraints |
| Solver parity | Exact enumeration and OR-Tools CP-SAT produce the same governed recommendation for the synthetic scenario |
| FEFO reservations | Solved component demand is reserved at batch level in expiry priority and cannot exceed eligible inventory |
| Versioned decisions | Identical planning inputs return the existing plan; governed input changes create a new version and supersede the old one |

The current validation suite executes 22 Python tests and 49 dbt nodes (19 models and 30 tests), including clean-load, replay, correction, schema-evolution, packaging, ledger, FEFO and constrained multi-parcel planning scenarios.

## Architecture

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

## Quick start

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev,optimization]'
python scripts/run_flagship_demo.py
streamlit run streamlit/app.py
```

Run the automated checks:

```bash
python -m pytest
```

Run the evidence scenario that demonstrates two providers, replay, correction, schema evolution, packaging, ledger balances, FEFO and quality gates:

```bash
python scripts/run_senior_scenarios.py
```

Run the shared-inventory planning scenario:

```bash
python scripts/run_dynamic_planning_demo.py
```

If the analytical dependencies have not yet been installed, validate the core contract, quarantine and planning behavior with the available Python 3.12 environment:

```bash
PYTHONPATH=src python3.12 scripts/run_core_demo.py
```

See the [MVP specification](.specify/specs/001-parcelflow-mvp/spec.md), [inventory-intelligence specification](.specify/specs/002-inventory-intelligence/spec.md), [dynamic-planning specification](.specify/specs/003-dynamic-parcel-planning/spec.md), [guardrail evidence](docs/guardrails.md), [architecture](docs/architecture.md), and [engineering decisions](docs/engineering-decisions.md).

