# ADR 0008 — BM25 implementation and persistence choice

Status: Accepted (Phase 04)

## Context

Phase 04 requires a sparse retrieval path alongside ChromaDB dense retrieval.
The options considered were:
1. Use an off-the-shelf BM25 library (rank_bm25, whoosh, elasticsearch-py).
2. Implement Okapi BM25 from first principles with a custom SQLite inverted index.

The BM25 index must persist across process restarts, support incremental sync
from the Phase 03 registry (add new active chunks, remove retired ones), and
be independently testable without the full Phase 03 stack.

## Decision

Implement Okapi BM25 from first principles with a custom SQLite inverted index
at `data/databases/sparse_index.sqlite3`. No external BM25 library is used.

The schema consists of six tables: `sparse_meta` (key-value metadata including
last_sync_generation_id), `sparse_documents` (one row per active child chunk),
`sparse_terms` (vocabulary with document frequency), `sparse_postings` (inverted
index: term × document → term frequency), `sparse_statistics` (single-row corpus
statistics: total_docs, total_tokens, avgdl), and `sparse_sync_runs` (audit log).

BM25 parameters are module-level constants: k1=1.5, b=0.75 (Okapi standard
recommended defaults). They are not exposed in `RetrievalConfig`.

The sync algorithm runs in a single SQLite `BEGIN IMMEDIATE ... COMMIT`
transaction: identify chunks to remove and chunks to add by comparing
`sparse_documents` against `index_entries WHERE status='active'`; update
postings, term frequencies, and statistics atomically.

## Rationale

- **No new dependency:** rank_bm25 and similar packages add an unpinned
  dependency; BM25 is simple enough to implement correctly from the formula.
  Phase 04 requirements explicitly exclude rank_bm25 and similar.
- **Persistence and incremental sync:** SQLite provides durable, transactional
  storage that survives process restarts and supports partial updates without
  full rebuild.
- **Auditability:** The schema is explicit; every document, term and posting is
  readable with standard SQLite tools. Sync runs are logged in `sparse_sync_runs`.
- **Testability:** In-memory SQLite (`:memory:`) enables isolated unit tests
  without touching the filesystem.
- **Consistency with Phase 03 pattern:** Phase 03 uses SQLite for the indexing
  registry; Phase 04 follows the same pattern.

## Consequences

- BM25 formula correctness is verified by a unit test (AC-04-017) to within 1e-9.
- Sync is idempotent: repeating on unchanged state produces 0 added / 0 removed
  (AC-04-016, NFR-04-004).
- The sparse index is fully reconstructable from `indexing.sqlite3` by re-running
  `python -m nrg_nexus.retrieval.cli sync`; it is therefore gitignored.
- k1 and b are fixed constants; changing them requires a full sync rebuild.
- Corpus-relative BM25 scores are not comparable across different index states.
