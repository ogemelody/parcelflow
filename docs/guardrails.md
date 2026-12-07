# Guardrails and Executable Evidence

This document lists only implemented behavior. Each claim points to its enforcement layer and automated evidence.

| Guardrail | Enforcement | Automated evidence | Failure effect |
|---|---|---|---|
| Required source columns | `ProviderContract.assert_headers` | `test_unsupported_contract_version_fails_before_normalization` plus contract tests | Reject batch |
| Supported contract versions | `SUPPORTED_CONTRACT_VERSIONS` | `test_additive_v2_contract_accepts_correction_fields`; unsupported-version test | Reject batch |
| Additive compatibility | v2 compared mechanically with v1 | additive v2 contract test | Reject breaking/remapped v2 |
| Stale-version protection | Existing current contract version compared before merge | correction/schema-evolution acceptance test | Reject late v1 after v2 |
| Provider-independent normalization | YAML mapping/defaults/date formats | `test_second_provider_uses_same_normalizer_with_different_schema` | Cannot publish unmapped provider |
| Raw preservation | SHA-256 archive | `test_archiving_same_bytes_is_idempotent` | Preserve evidence before rules |
| Record quarantine | Normalizer reason codes plus current/history split | `test_flagship_receipt_is_partially_quarantined`; quarantine replay/resolution acceptance test | Isolate invalid row without double counting history |
| Quarantine resolution | Accepted business key removes matching open quarantine; rejected history remains immutable | `test_quarantine_current_history_replay_and_resolution` | Corrected stock becomes available without erasing evidence |
| Replay idempotency | File hash, record key, payload hash | `test_full_flagship_scenario_and_replay` | No duplicate state or history |
| Correction history | Current table by record key; history by payload hash | `test_replay_correction_and_additive_schema_evolution` | Retain both versions |
| Correction delta | `lag(quantity_eaches)` by record key | Same correction acceptance test | Ledger +10, not +460 again |
| Packaging conversion | Effective-dated product/UOM join | Provider/packaging acceptance test; `assert_packaging_conversion_complete.sql` | Block dbt build |
| Inventory conservation | Signed ledger and derived balances | `assert_inventory_conservation.sql` | Block dbt build |
| Non-negative inventory | Batch balance invariant | `assert_inventory_never_negative.sql` | Block dbt build |
| Reservation integrity | Separate on-hand/reserved deltas | `assert_inventory_reservations_valid.sql` | Block dbt build |
| Quarantine exclusion | Separate accepted and rejected history lineage | `assert_quarantine_excluded_from_ledger.sql`; `assert_open_quarantine_not_accepted.sql` | Block dbt build |
| Event semantics | Allowed types and sign rules | `assert_inventory_event_semantics.sql` | Block dbt build |
| FEFO | Cutoff eligibility then BBD priority | Provider/FEFO acceptance test | Ineligible batch not allocatable |
| Quality thresholds | `evaluate_ingestion_quality` | monitoring unit tests | Block publication |
| Retry classification | `classify_failure` | `test_transient_failure_recovers_on_retry`; fail-fast test | Retry transient only |
| Airflow dependency gate | `ingest → quality_gate → dbt → plan` | Failure-policy tests plus DAG wiring | No downstream publication on failure |
| Shared inventory | All parcel variables are solved in one constraint model | `test_dynamic_plan_protects_shared_inventory_and_reserves_fefo` | Reject infeasible solution |
| Request and line capacity | Hard upper bounds in both solver backends | Dynamic planning unit and acceptance tests | Reject infeasible solution |
| Minimum commitment | Hard lower bound per request | `test_dynamic_plan_rejects_infeasible_minimum_commitment` | No partial plan publication |
| Solver parity | Exact and CP-SAT backends share one domain contract | `test_ortools_and_exact_backends_produce_the_same_governed_plan` | CI failure on divergent recommendation |
| FEFO reservation | Solved demand allocated by ascending eligible batch priority | Dynamic planning unit and acceptance tests | Reject plan before persistence |
| Plan replay | Fingerprint of requests, BOM and available batches | `test_dynamic_plan_replay_versioning_and_fefo_reservations` | Return existing decision |
| Plan versioning | Changed fingerprint creates next version transactionally | Same acceptance test | Supersede prior active version |

## Executable scenarios

`python scripts/run_senior_scenarios.py` executes:

1. Spring GDS v1 initial intake.
2. Exact replay of the same file.
3. Spring GDS additive v2 correction from 450 to 460.
4. Rejection of a late v1 payload after v2 current state exists.
5. Northstar ingestion with different delimiter, field names, date formats and CASE units.
6. dbt packaging conversion, correction delta, reservation/consumption flow, complete ledger, batch balances and FEFO.
7. Quality-gate evaluation for both providers.
8. A simulated transient outage recovering on attempt two and a contract failure stopping after one attempt—the same policy imported by the Airflow DAG.

`python scripts/run_dynamic_planning_demo.py` additionally executes two parcel types against shared biscuit and snack inventory, verifies the solver result, and persists FEFO batch reservations without oversubscription.

The scenario uses a temporary DuckDB database so repeated demonstrations start clean and produce deterministic evidence.

