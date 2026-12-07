# Key Engineering Decisions

## 1. Plan from confirmed, validated inventory

Expected delivery is useful for provisional planning, but it is not stock. The executable production recommendation uses validated physical intake so it cannot promise inventory that never arrived.

## 2. Preserve evidence before applying rules

The original file is archived before parsing. This supports audit, incident investigation, rule corrections and deterministic replay.

## 3. Separate row quarantine from batch rejection

A structurally unusable file or unsupported contract version rejects the batch. A valid file containing a bad receipt line quarantines that line while allowing independent valid lines to progress.

## 4. Use two identities

- `record_key` identifies the logical warehouse receipt line from the composite business key.
- `source_record_hash` identifies the exact canonical payload.

This distinguishes a replay from a legitimate correction to an existing receipt line.

## 5. Keep orchestration thin

Airflow owns dependencies, retries, timeouts and observability. It calls ordinary Python services and dbt commands; it does not contain core inventory calculations.

## 6. Delay optimization until constraints justify it

One parcel type and one component require transparent arithmetic, not a solver. OR-Tools becomes justified when multiple parcel types compete for shared inventory, production time or commercial priorities.

## 7. Make plans versioned decisions

A plan is an auditable decision produced from specific inventory, BOM and capacity inputs. New information creates a new plan version rather than silently rewriting the previous recommendation.

## 8. Separate current state from immutable payload history

`raw.warehouse_receipts` is the latest accepted state per composite business key. `raw.receipt_record_history` is deduplicated by payload hash and retains every distinct accepted version. The same separation governs rejected records: `raw.receipt_quarantine_current` contains one unresolved state per logical line, while `raw.receipt_quarantine_history` retains every distinct rejected payload. Exact replay changes no business state or payload history. A changed invalid payload updates current quarantine and adds history; a later valid payload clears current quarantine without deleting the rejected evidence.

## 9. Represent corrections as ledger deltas

When 450 units are corrected to 460, the ledger records `RECEIPT +450` and `RECEIPT_CORRECTION +10`, not two receipts totaling 910. Batch balances remain explainable by summing immutable movements.

A reservation changes `reserved_eaches` but not `on_hand_eaches`. Production consumption reduces on-hand and releases the matching reservation. Therefore allocatable balance is `on_hand_eaches - reserved_eaches`, preventing both oversubscription and premature physical consumption.

## 10. Normalize packaging with effective-dated reference data

Provider quantity and unit are preserved. A governed product conversion converts CASE or PALLET to the canonical EACH unit only when the receipt date falls inside the rule's effective interval. Missing conversion is a blocking dbt test.

## 11. Use FEFO eligibility, not best-before sorting alone

A category cutoff first decides whether stock remains sellable. Only positive, cutoff-eligible batches receive FEFO priority, ordered by earliest best-before date and deterministic batch tie-breaker.

## 12. Monitor business correctness separately from task success

The ingestion audit captures volume, freshness, quarantine, replay and correction metrics. Threshold evaluation can block publication even when ingestion technically succeeded.

## 13. Retry only failures that may recover

Timeouts and temporary dependency failures receive bounded retries. Contract violations and threshold failures are deterministic and fail immediately. Airflow uses `AirflowFailException` for fail-fast outcomes so retries do not waste time or hide ownership.

## 14. Pin a reproducible local dbt toolchain

The project pins dbt Core and dbt DuckDB to compatible 1.9 releases after a newer experimental parser required a direct GitHub wheel that failed certificate verification. This is a local reproducibility decision; a production upgrade would be validated separately rather than silently floating versions.

## 15. Solve competing parcel requests as one decision

Independent per-parcel calculations can each observe the same inventory and oversubscribe shared components. Dynamic requests are therefore solved together against BOM, minimum, request-capacity, shared line-capacity and component constraints. The objective maximizes total rescued parcels first and applies request priority only as a deterministic tie-breaker.

The proof of concept exposes one solver-neutral contract. Exact enumeration keeps the small scenario transparent and locally executable; OR-Tools CP-SAT provides the scalable optimization boundary and is tested for recommendation parity. A solved component total is not publishable until FEFO batch reservations reproduce it exactly.

