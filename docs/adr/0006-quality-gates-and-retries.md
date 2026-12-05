# ADR 0006: Business quality gates and failure-aware retries

**Status:** Accepted

Treat task completion and data correctness as separate signals. Volume, freshness, quarantine and reconciliation thresholds may block publication after a technically successful ingestion. Retry temporary dependencies, but fail fast for deterministic contract and quality errors.

