# ADR 0007 — Index consistency and recovery protocol

Status: Accepted (Phase 03)

## Context

Vectors live in ChromaDB while publication state lives in SQLite; the two
share no atomic transaction. Indexing must be idempotent, incremental and
safe against crashes and partial writes.

## Decision

Staged-write protocol with an explicit lifecycle (pending → staging →
validated → active → retired; failed from any pre-active state). SQLite
`indexing_meta.active_generation_id` is the authoritative publication
marker; ChromaDB is follower state. A new document version is staged under
a generation, chunk and vector counts are validated, the upstream current
version is re-checked, and publication (activate new, retire old, update
manifest) commits in a single SQLite transaction. Failure before activation
leaves the previous valid state untouched and marks the document as
requiring reindexing, recording the ingestion-vs-indexed version mismatch
so retrieval can never silently serve an older indexed version as latest.
Startup and explicit reconciliation verify active entries against Chroma
(missing vectors repaired, orphans retired, duplicates deduplicated), fail
stale staging generations, and use a lock row to prevent concurrent
writers. Stale-vector retirement happens only after successful
replacement; withdrawals are applied via explicit registry-driven
synchronization, never inferred from file-access errors. Explicit rebuild
stages a new generation and never automatically deletes a functioning
index.

## Consequences

- At-least-once Chroma writes with idempotent upserts; exactly-once
  publication semantics via the SQLite manifest.
- Crash windows converge to a consistent state at startup or `reconcile`.
- Slight complexity in the index manager, traded for never serving
  partial or stale-active state.
