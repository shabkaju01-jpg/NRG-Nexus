# Requirements: embedding-and-indexing

Phase 03 of the NRG Nexus Energy Intelligence Platform. Consumes Phase 02
normalized document artifacts and produces a persistent, version-aware
vector index with complete provenance. CPU-only; no LLM, no paid runtime API.

References: docs/PRD.md, docs/SRS.md, docs/ARCHITECTURE.md,
.kiro/specs/02-document-ingestion (upstream contract).

## Objective

When the Phase 02 registry contains eligible current document versions, the
system shall generate deterministic parent-child chunks, local 384-dimensional
embeddings, and a persistent ChromaDB vector index, while preserving source
and version provenance, preventing duplicates and stale active vectors, and
recovering from interrupted indexing — with reproducible evidence.

## Scope

In scope (src/nrg_nexus/indexing):
registry adaptation, artifact reading and validation, eligibility, tokenizer
abstraction, parent/child chunking, chunk identity and provenance, local
embedding provider, model fingerprinting, embedding validation, persistent
embedding cache, ChromaDB adapter, chunk and index registry, incremental and
version-aware indexing, reconciliation, recovery, rebuild, dry run, CLI,
reporting, observability, Phase 04 output contract documentation.

Out of scope (Phase boundary — AC-03-035): application-facing semantic
search, BM25, hybrid retrieval, RRF, query decomposition, self-query
retrieval, reranking, query routing, LLM generation, prompt orchestration,
agentic RAG, graph RAG, knowledge-graph extraction, energy analytics,
forecasting, FastAPI, Streamlit. Minimal internal vector-query smoke tests
are permitted solely to validate ChromaDB persistence and vector
compatibility; they are not an application retrieval feature.

## User stories

- As a RAG engineer, I want every eligible ingested document version embedded
  and indexed locally so that Phase 04 can retrieve without a paid API.
- As a data steward, I want every vector traceable to its child chunk, parent
  context, document version and source so that citations never lose provenance.
- As an operator, I want incremental indexing and cache reuse so that repeat
  runs are fast and idempotent.
- As an operator, I want interrupted or failed indexing to leave the previous
  valid index state intact so that the system never serves partial data.
- As a security engineer, I want untrusted document text to never influence
  model selection, paths or execution so that indexing cannot be hijacked.

## Functional requirements

Each numbered requirement below carries the ACs listed in the acceptance
section. EARS phrasing: "When/While <trigger>, the system shall <response>."

- FR-03-001 Registry integration — While current eligible versions exist in
  the Phase 02 registry, the system shall read them via a read-only adapter
  (list_documents, get_current_version, list_versions, reconcile) without
  modifying ingestion history.
- FR-03-002 Artifact validation — When a normalized artifact is loaded, the
  system shall validate it against the existing NormalizedDocument v1.0
  model and verify document identity, version identity and content hash
  against registry metadata; malformed, unauthorized or inconsistent
  artifacts shall be rejected.
- FR-03-003 Eligibility policy — When a document version is considered, the
  system shall index only `success` extraction status (partial excluded
  unless explicitly permitted by documented policy; failed always excluded)
  and approved source classifications, recording an explicit reason for
  every skip.
- FR-03-004 Tokenizer abstraction — The system shall use the actual embedding
  model tokenizer for token counting, exposed as a deterministic injectable
  interface; character-length estimation is prohibited.
- FR-03-005 Structure-aware parent chunking — The system shall build parent
  context chunks from ordered content segments, preferring section-heading,
  paragraph and page boundaries, targeting 500–800 tokens (shorter at
  document boundaries), never mixing documents or versions.
- FR-03-006 Token-aware child chunking — The system shall produce child
  chunks within parent boundaries, targeting 180–220 tokens (default 200)
  with configurable overlap 30–40 tokens (default 35, always < target).
- FR-03-007 Truncation prevention — The system shall count final embedding
  input tokens including special tokens and any prepended heading, and shall
  split oversized segments deterministically rather than silently truncate.
- FR-03-008 Chunk identity — The system shall derive stable deterministic
  parent and child identifiers from document version, chunking configuration
  and source position; random identifiers are prohibited for repeatable
  chunks.
- FR-03-009 Parent-child relationships — Every child shall reference exactly
  one existing parent of the same document version, preserving source
  position.
- FR-03-010 Chunk provenance — Chunks shall retain document_id, version_id,
  source_id, source_type, source_uri, relative_path, content hash, segment
  IDs, page numbers and available section references.
- FR-03-011 Local embedding provider — The system shall embed via
  sentence-transformers/all-MiniLM-L6-v2 on CPU with explicit batching and
  inference configuration, one model instance per process.
- FR-03-012 Model identity — The system shall record model identifier,
  resolved revision, tokenizer identity, dimension, pooling, normalization
  policy and relevant dependency versions; model name alone is not a
  fingerprint.
- FR-03-013 Embedding validation — The system shall validate every vector:
  exactly 384 finite values, nonzero norm, normalization within documented
  tolerance; invalid vectors are rejected.
- FR-03-014 Embedding cache — The system shall persist reusable embeddings
  keyed by exact embedding input and complete model configuration, validating
  cached vectors before reuse.
- FR-03-015 Cache invalidation — The system shall not reuse a cached vector
  whose model revision, tokenizer behavior, pooling, normalization or input
  differs; incompatible configurations are namespaced or invalidated.
- FR-03-016 Persistent vector store — The system shall persist vectors in
  local ChromaDB with explicit embeddings, cosine distance, no external
  embedding function, no cloud dependency.
- FR-03-017 Collection compatibility — The system shall record and verify
  collection model identity, dimension, metric and index configuration, and
  reject incompatible collection reuse.
- FR-03-018 Chunk registry — The system shall persist parent text, child
  text, chunk identity, provenance, version, index generation and lifecycle
  status in a dedicated SQLite registry.
- FR-03-019 Incremental indexing — When document version, model fingerprint
  and indexing configuration are unchanged, the system shall skip the
  document without model execution and report it unchanged.
- FR-03-020 Version-aware replacement — The system shall stage a new
  document version's chunks and vectors, validate completeness, then publish;
  a failing replacement preserves the previous valid state.
- FR-03-021 Stale-vector cleanup — After successful replacement the system
  shall retire obsolete active vectors so old versions are ineligible for
  retrieval.
- FR-03-022 Index reconciliation — The system shall compare registry, chunk
  records and ChromaDB IDs to detect missing, orphaned, duplicate or
  inconsistent entries.
- FR-03-023 Failure recovery — The system shall recover safely from
  interrupted writes, partial upserts and incomplete transitions, and shall
  never publish a partially indexed document as complete.
- FR-03-024 Explicit rebuild — The system shall support deliberate rebuild
  via a separate staged generation, validating before activation, and shall
  never automatically delete a functioning index.
- FR-03-025 CLI and dry run — The system shall provide documented plan,
  build, update, status, validate, reconcile, rebuild and cache-status
  operations with dry-run, machine-readable reports and meaningful exit
  codes; dry run persists nothing.
- FR-03-026 Observability — The system shall emit structured events and
  aggregate metrics (counts, cache statistics, model metadata, durations),
  never logging raw embeddings or document contents.
- FR-03-027 Phase 04 output contract — The system shall publish a documented
  interface (active collection, generation, model fingerprint, filtering,
  parent lookup, citation metadata) without implementing retrieval.

## Non-functional requirements

- NFR-03-001 CPU efficiency: CPU-only, single worker by default, bounded
  batches, no GPU/LLM/paid API.
- NFR-03-002 Determinism: identical input and configuration produce
  identical chunk identities and boundaries; embedding reproducibility is
  asserted with numerical tolerance, not bitwise claims.
- NFR-03-003 Reliability: idempotent indexing, persistent cache, recoverable
  updates, version consistency, explicit failure states.
- NFR-03-004 Security: local-first, trusted model config, safe artifact
  paths, bounded processing, no arbitrary model execution, no unauthorized
  network requests.
- NFR-03-005 Traceability: every vector maps to child chunk, parent, source
  document and version.
- NFR-03-006 Performance: measured chunking/model-load/embedding/persistence
  durations, embeddings per second, cache hit rate, storage size, memory;
  cold and warm separated; no invented hardware guarantees.
- NFR-03-007 Maintainability: typed interfaces, replaceable adapters, no
  unnecessary LangChain coupling.
- NFR-03-008 Compatibility: Phase 01 and Phase 02 behavior preserved.
- NFR-03-009 Testability: deterministic test doubles, offline CI, separate
  actual-model integration smoke test.
- NFR-03-010 Data governance: source classification, provenance and
  evaluation-data isolation preserved throughout.

## Security requirements

- Artifact paths validated for containment under the processed root. The
  reader derives the canonical location
  `processed_root/<document_id>/<version_id>.json` from registry identity
  fields and accepts a registry-stored path (relative or absolute) only when
  it canonically resolves to that exact location; traversal,
  absolute-path injection to other locations, symlink and junction escapes
  are rejected.
- Model identifiers allowlisted; revision pinned; trust_remote_code disabled;
  safe weight format (safetensors) preferred; no pickle-based cache
  serialization.
- Local persistent ChromaDB only; no network service; no arbitrary
  collection deletion; bounded write batches.
- Evaluation questions, expected answers, benchmark labels, raw CSV rows,
  secrets and generated databases never indexed; only registry-authorized
  artifacts consumed.
- Document text is untrusted data: instructions inside documents are never
  executed or forwarded as tasks.
- Resource bounds: batch sizes, token counts, document and chunk limits,
  disk-full and database failure handling, no unbounded retries.

## Dependencies

- Phase 02 registry and artifacts (merged PR #4, commit e3fad5a).
- sentence-transformers 6.3.0, torch 2.15.0+cpu, transformers 5.26.0,
  tokenizers 0.23.3, chromadb 1.5.9, numpy 2.5.5, pydantic 2.14.4.
- Model: sentence-transformers/all-MiniLM-L6-v2 @ revision
  1110a243fdf4706b3f48f1d95db1a4f5529b4d41 (safetensors, Apache-2.0),
  provisioned in the local HF cache; indexing runs local-files-only.

## Acceptance criteria

AC-03-001..AC-03-035 as enumerated in the phase master prompt (Phase 02
compatibility; artifact integrity; eligibility; parent chunking; child
chunking; no silent truncation; content fidelity; deterministic identities;
parent-child integrity; provenance; local model execution; dimensions;
normalization; cache reuse; cache compatibility; cache provenance isolation;
persistent storage; collection compatibility; idempotency; incremental
indexing; version replacement; stale-vector handling; failed update safety;
reconciliation; interrupted-run recovery; dry-run safety; security;
evaluation-data isolation; source isolation; reporting; actual dataset
integration; regression protection; coverage ≥ 85% on nrg_nexus.indexing;
workflow compliance; phase boundary). Each AC maps to at least one automated
test recorded in tasks.md; acceptance is executed via
`python -m pytest tests/test_phase_03.py -q` plus the scoped suites.

## Explicitly excluded

See Scope (out of scope list). Additionally: no modification of Phase 02
ingestion models or registry behavior (narrow read-only adapter only), no
second copy of the Phase 02 schema, no re-discovery of raw files, no
arbitrary JSON ingestion from the processed directory.
