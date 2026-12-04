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

