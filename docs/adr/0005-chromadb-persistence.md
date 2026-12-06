# ADR 0005 — ChromaDB persistent local vector store

Status: Accepted (Phase 03)

## Context

Phase 03 must persist child-chunk vectors locally, with cosine similarity
for later semantic retrieval, without exposing a network service or paying
for an API, and without Chroma's default embedding function.

## Decision

ChromaDB PersistentClient at `data/indexes/chroma` (gitignored), collection
`nrg_nexus_child_v1` with HNSW cosine space, explicit embeddings supplied by
the local provider, telemetry disabled where the installed version (1.5.9)
supports it. Collection metadata records index schema version, model name
and fingerprint, dimension (384), metric, chunking and indexing config
fingerprints, and generation ID; incompatible existing collections are
rejected (COLLECTION_INCOMPATIBLE), never silently reconfigured. Vector IDs
are deterministic child_chunk_ids; upserts are idempotent in bounded
batches. Flat scalar metadata only in Chroma; the authoritative full record
lives in the SQLite chunk registry. Phase 03 implements storage and
validation only — no user-facing search.

## Consequences

- Offline, local-first, restart-persistent vector storage.
- Chroma is follower state; SQLite is the publication authority (ADR 0007).
- Metadata shape is limited to scalars, which the chunk registry compensates
  for as the source of truth.
- Vector count checks support reconciliation and idempotent re-runs.
