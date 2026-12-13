# EVO 0.8 — Append-only evidence memory

Introduces a local SQLite evidence ledger with canonical JSON payloads, SHA-256 payload digests, a previous-record hash link, and a per-record chain hash. Transactions serialize concurrent appends. SQLite triggers reject ordinary UPDATE and DELETE operations; `verify()` checks sequence continuity, payload digests, and chain links.

This is tamper-evident, not tamper-proof: a database owner can remove triggers or rewrite the entire file and recompute the chain. Keep independent backups if evidence must be retained. The ledger stores research findings and provenance tags; it does not automatically treat stored content as trusted instructions.
