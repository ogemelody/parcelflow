# ParcelFlow

ParcelFlow is a synthetic proof of concept for inventory-to-parcel decision intelligence. It demonstrates how uncertain warehouse receipts become validated inventory and an explainable, capacity-aware production recommendation.

The flagship scenario starts with 800 expected biscuit units. The warehouse reports 500 units, 50 of which fail the receipt contract. ParcelFlow preserves the source, quarantines the invalid line, exposes 450 validated units and revises production from 400 to 225 parcels at two biscuit units per parcel.

> This project is inspired by public discussion of the Too Good To Go Parcels operating model. It does not claim to represent Too Good To Go's internal architecture, data, rules or systems.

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
pip install -e '.[dev]'
python scripts/run_flagship_demo.py
streamlit run streamlit/app.py
```

Run the automated checks:

```bash
pytest
dbt test --project-dir dbt --profiles-dir dbt
```

If the analytical dependencies have not yet been installed, validate the core contract, quarantine and planning behavior with the available Python 3.12 environment:

```bash
PYTHONPATH=src python3.12 scripts/run_core_demo.py
```

See [the MVP specification](.specify/specs/001-parcelflow-mvp/spec.md), [implementation plan](.specify/specs/001-parcelflow-mvp/plan.md), and [engineering decisions](docs/engineering-decisions.md).

