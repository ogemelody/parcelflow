# ADR 0005: Ledger-derived batch inventory with canonical eaches and FEFO

**Status:** Accepted

Derive inventory from signed immutable movements. Preserve provider units, normalize them to eaches using effective-dated product rules, maintain balances at product/batch/warehouse grain, and apply category cutoff eligibility before FEFO priority.

Mutable balance overwrites were rejected because they cannot explain corrections, returns, donations or physical-count adjustments.

