# Feature Specification: Inventory Intelligence and Reliability Evidence

**Status:** Implemented and verified on 2026-12-04  
**Branch:** `feature/002-inventory-intelligence`

## Purpose

Convert the senior-level design claims in ParcelFlow into executable evidence. Documentation may only claim behavior that is represented by implementation and automated tests.

## User stories

### US-001 Configuration-driven provider onboarding

As a data engineer, I can onboard a provider with different field names, units and date formats by adding a versioned contract and fixture, without adding provider-specific normalization code.

**Acceptance:** Spring GDS and Northstar receipt files pass through the same normalizer and produce the same canonical receipt model.

### US-002 Compatible schema evolution

As a platform owner, I can accept an additive v2 contract while rejecting unsupported or structurally incompatible contracts.

**Acceptance:** v1 and v2 are supported; v2 adds optional origin/storage attributes; an unsupported version fails before loading any business table.

### US-003 Correction and replay semantics

As an inventory operator, I can replay identical input safely and submit a corrected line without double counting.

**Acceptance:** exact replay creates no second history record; a changed payload with the same business key updates current state and retains both payload versions; the ledger records only the net correction.

### US-004 Complete inventory ledger

As an auditor, I can explain a balance from immutable movements rather than a mutable total.

**Acceptance:** receipts, receipt corrections, returns, production consumption, donations and physical adjustments use signed movements and satisfy inventory conservation.

### US-005 Packaging and FEFO

As a planner, I can compare pallets, cases and eaches in a canonical unit and allocate eligible batches by earliest best-before date.

**Acceptance:** effective-dated conversion rules convert CASE/PALLET to EACH; expired/cutoff-ineligible stock is excluded; earlier eligible batches receive lower allocation priority.

### US-006 Operational monitoring

As an on-call engineer, I can see freshness, volume, quarantine and reconciliation status and prevent bad data from reaching planning.

**Acceptance:** metrics are persisted; threshold breaches produce a failed quality gate with reason codes; healthy runs proceed.

### US-007 Failure recovery

As an operator, I can distinguish retryable infrastructure failures from deterministic data-contract failures.

**Acceptance:** transient failure is retried and succeeds; contract failure is fail-fast; failed quality gates prevent downstream publication; controlled replay remains idempotent.

### US-008 Quarantine state and history

As an inventory operator, I can see one unresolved quarantine state without losing prior rejected payloads or double counting them in receipt reconciliation.

**Acceptance:** exact replay creates neither a second current nor history row; a changed invalid payload updates current state and adds one history version; a valid correction clears current quarantine while preserving history; reconciliation uses current quarantine only.

## Non-functional guardrails

- All source examples are synthetic.
- Every event has deterministic identity and lineage to its source payload.
- Inventory cannot become negative without an explicit failed test.
- No quarantine record contributes to allocatable inventory.
- Monitoring failures block planning publication.
- Tests must run locally and in GitHub Actions.

