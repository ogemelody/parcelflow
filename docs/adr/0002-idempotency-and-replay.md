# ADR 0002: Idempotency and replay

**Status:** Accepted

Archive source files by SHA-256 and merge accepted records by a deterministic composite business key. Merge quarantined records by source payload hash.

File checksum alone is insufficient because a corrected file can contain the same logical receipt line. Business key alone is insufficient because it cannot distinguish unchanged replay from corrected content. Both identities are retained.

