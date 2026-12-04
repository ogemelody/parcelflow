# ADR 0001: Local analytical stack

**Status:** Accepted

Use dlt, DuckDB, dbt, Airflow and Streamlit for the proof of concept. Preserve boundaries that map to object storage, Redshift, managed orchestration and an operational UI in production.

The alternative of simulating everything in Streamlit was rejected because it would hide ingestion, state, quality and lineage concerns. A full AWS deployment was rejected for the interview MVP because infrastructure would consume time without improving the core business demonstration.

