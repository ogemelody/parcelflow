# ADR 0004: Separate current receipt state and payload history

**Status:** Accepted

Maintain a current-state receipt table keyed by provider, delivery and line, plus a payload-history table keyed by canonical payload hash. This supports efficient operational queries, exact replay idempotency and auditable corrections without treating every correction as new inventory.

