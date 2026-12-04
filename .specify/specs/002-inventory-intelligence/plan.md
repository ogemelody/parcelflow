# Implementation Plan

1. Extend the canonical receipt model with batch, category and schema-evolution metadata.
2. Add a second heterogeneous provider contract and prove code-free onboarding.
3. Persist payload history separately from current receipt state.
4. Derive a signed, immutable inventory ledger including correction deltas.
5. Normalize packaging units with effective-dated conversions.
6. Produce batch-level balances and FEFO eligibility/priority.
7. Add quality-gate metrics, failure classification and retry evidence.
8. Extend Airflow dependencies so failed gates block dbt and planning.
9. Add unit, dbt and acceptance scenarios for replay, correction and schema evolution.
10. Update architecture, guardrails and demo documentation with evidence links.

