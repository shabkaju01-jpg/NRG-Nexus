# ADR 0006 — Embedding cache identity

Status: Accepted (Phase 03)

## Context

Embedding is the CPU cost center of indexing; identical inputs across runs
and documents should not re-run the model, but any semantic-affecting
change must invalidate reuse. Caches hold derived, potentially sensitive
vectors and must not corrupt index state.

## Decision

Persistent SQLite cache at `data/databases/embedding_cache.sqlite3`.
cache_key = SHA-256(exact embedding input SHA-256 | model fingerprint),
where the fingerprint covers model name, resolved revision, tokenizer
behavior, pooling, normalization, dimension and embedding implementation
versions, canonically serialized before hashing. Vectors stored as
little-endian float32 blobs with a checksum — never pickle. A hit requires
fingerprint match, shape (N, 384), finite values, norm tolerance and
checksum match. Source, chunk and classification identity never enter the
cache: the cache is keyed purely by input text and model configuration, so
distinct sources sharing text reuse a vector while their identities stay in
the chunk registry (provenance isolation by construction). Cache inspection
and cleanup are explicit CLI operations and never delete active index
records. Changing chunking configuration reuses a vector only when the
exact embedding input and complete fingerprint are unchanged.

## Consequences

- Warm runs skip model execution; cache hit rate is a first-class metric.
- Model/config changes produce new keys — no incompatible reuse, orphan
  entries are cleaned by the documented cleanup operation.
- The cache is a derived artifact: gitignored, safely deletable, and its
  absence only costs regeneration.
