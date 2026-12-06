# Requirements: hybrid-retrieval

Phase 04 of the NRG Nexus Energy Intelligence Platform. Consumes the Phase 03
ChromaDB vector index, the SQLite indexing registry, and the sentence-
transformers/all-MiniLM-L6-v2 model already provisioned in Phase 03. Produces
ranked, traceable document evidence for future grounded generation (Phase 05).
CPU-only; no LLM, no paid runtime API, no answer generation.

References: docs/PRD.md, docs/SRS.md, docs/ARCHITECTURE.md §indexing,
.kiro/specs/03-embedding-and-indexing (upstream contract),
docs/handoffs/phase-03.md, docs/TRACEABILITY.md.

---

## Objective

When the Phase 03 index is healthy and a valid query string is submitted,
the system shall combine cosine-similarity dense retrieval (ChromaDB) and
Okapi BM25 sparse retrieval (custom SQLite inverted index) via Reciprocal
Rank Fusion, enforce active-version filtering, expand top candidates with
their parent context (up to 2000 tokenizer tokens), deduplicate overlapping
evidence, and return a typed, fully provenance-annotated evidence list —
ready for Phase 05 grounded generation — with reproducible, deterministic
results on a CPU.

---

## Scope

**In scope** (`src/nrg_nexus/retrieval`):
query validation and normalization, dense retrieval adapter (read-only
ChromaDB query, never creates or upserts), BM25 tokenizer and inverted
index (custom SQLite), sparse index incremental sync algorithm, BM25 scoring
(Okapi BM25, k1=1.5, b=0.75), RRF fusion (k=60, equal weights 1.0/1.0),
metadata filter allowlist and injection prevention, active-version filtering,
parent context expansion (SnapshotTokenizer from Phase 03,
budget = 2000 tokens), evidence deduplication (child_chunk_id), source
provenance annotation, retrieval observability (latency per stage, hit
counts, diagnostics), retrieval benchmarking CLI (B04-01..B04-04), and a
CLI command `python -m nrg_nexus.retrieval.cli search`.

**Out of scope** (phase boundary — AC-04-045):
answer generation, grounded prompts, Ollama integration, Phase 05 LLM
integration, GPU execution, paid APIs, knowledge-graph traversal
(Phase 08–09), agentic RAG tool routing (Phase 07), energy analytics
DuckDB queries (Phase 10), FastAPI or Streamlit UI (Phase 11),
re-implementation of Phase 03 chunking or embedding pipelines, writing to
the Phase 02 or Phase 03 registries.

---

## User stories

- As a RAG engineer, I want hybrid retrieval (dense + sparse) fused with
  RRF so that lexically exact queries and semantic paraphrases both surface
  relevant evidence.
- As a data steward, I want every returned evidence item to carry full
  provenance (document_id, version_id, source_type, source_uri,
  relative_path, section_titles, page_numbers, content_sha256) so that
  citations are always traceable to the exact indexed version.
- As an operator, I want active-version filtering so that Phase 04 never
  serves a chunk whose indexed version differs from the ingestion registry's
  current version.
- As an analyst, I want parent context expansion so that the evidence
  contains enough surrounding text for the generation phase to produce
  coherent answers.
- As a security engineer, I want all metadata filters validated against an
  allowlist before they reach the vector store so that filter injection
  cannot exfiltrate unrelated documents.
- As a QA engineer, I want benchmark comparisons (B04-01..B04-04) so that
  retrieval quality is measured and regression-protected before Phase 05.

---

## Functional requirements

EARS phrasing: "When/While <trigger>, the system shall <response>."
Every FR maps to at least one AC; ACs are enumerated in the acceptance
criteria section.

### Query processing

**FR-04-001** — Query validation: When a query string is submitted, the
system shall validate that it is a non-empty string, strip leading and
trailing whitespace, and reject queries that exceed 512 Unicode code points
after stripping; rejected queries shall raise `ERR-RET-001`.

**FR-04-002** — Query normalization: When a valid query string is submitted,
the system shall lower-case it and collapse internal whitespace runs to
single spaces before passing it to the BM25 tokenizer and the embedding
provider; the original query text is preserved in diagnostics.

**FR-04-003** — Retrieval configuration: When a retrieval request is
submitted, the system shall accept `top_k` (integer, 1–50, default 10),
`rrf_k` (integer, 10–200, default 60), `dense_weight` (float, 0.0–1.0,
default 1.0), `sparse_weight` (float, 0.0–1.0, default 1.0), and
`parent_budget_tokens` (integer, 100–4000, default 2000); out-of-range
values shall raise `ERR-RET-002`.

### Dense retrieval

**FR-04-004** — Active collection: When issuing a dense query, the system
shall read the active generation ID and collection name from
`indexing_meta` (key `active_generation_id`) in the Phase 03 SQLite
indexing registry; if no active generation exists, the system shall raise
`ERR-RET-003`.

**FR-04-005** — Query embedding: When issuing a dense query, the system
shall embed the normalized query using `SentenceTransformerProvider` with
the same pinned model, revision, dimension (384), and normalization policy
as Phase 03 (all-MiniLM-L6-v2 @ 1110a243, CPU, L2-normalized); any other
model or revision shall be rejected.

**FR-04-006** — ChromaDB query: When a valid query embedding exists, the
system shall call `collection.query(query_embeddings, n_results, include=
["metadatas","documents","distances"])` on the active collection using the
read-only ChromaDB PersistentClient; the system shall never call
`upsert`, `delete`, `get_or_create_collection`, or `create_collection` on
any collection.

**FR-04-007** — Active-vector filtering: When processing dense query
results, the system shall join each returned `child_chunk_id` against
`index_entries` (status = 'active') and `indexed_document_versions`
(status = 'active') in the Phase 03 indexing registry; results not in
both active sets shall be discarded.

**FR-04-008** — Stale-version exclusion: When an active indexed document
version differs from the ingestion registry's current version for that
document, the system shall exclude all chunks belonging to that document
from results and record an `ERR-RET-004` diagnostic per excluded document.

**FR-04-009** — Dense candidate list: When dense filtering is complete, the
system shall produce an ordered list of (child_chunk_id, cosine_distance)
pairs, with cosine_distance in [0.0, 2.0]; the dense rank of item i is
i+1 (1-indexed).

### Sparse retrieval (BM25)

**FR-04-010** — Sparse index storage: The system shall maintain a custom
inverted index in a dedicated SQLite database (`data/databases/sparse.sqlite3`,
gitignored) with tables `sparse_meta`, `sparse_documents`, `sparse_terms`,
`sparse_postings`, `sparse_statistics`, and `sparse_sync_runs` as specified
in the design; the ingestion and indexing registries shall not be modified.

**FR-04-011** — BM25 tokenization: When tokenizing text for the sparse
index, the system shall lower-case the text, strip punctuation (keeping
hyphens between alphanumeric characters), split on whitespace, and discard
tokens with length < 2 or length > 64; stopword removal is not applied
(IDF naturally down-weights high-frequency terms); identical tokenization
is applied to documents at index-build time and to queries at search time.

**FR-04-012** — Sparse index sync: When the Phase 03 indexing registry
contains active child chunks whose `child_chunk_id` is not yet present in
`sparse_documents`, or whose `index_entries.status` has changed to
`retired`, the system shall perform an incremental sync: insert new
documents, build/update term postings, and remove retired documents from
all sparse tables in a single SQLite transaction; the sync shall record
each run in `sparse_sync_runs` with start time, documents added, documents
removed, and status.

**FR-04-013** — BM25 scoring: When computing a BM25 score for query term t
in document d, the system shall use Okapi BM25 with k1=1.5, b=0.75:
  TF(t,d)   = (freq(t,d) * (k1+1)) / (freq(t,d) + k1*(1 - b + b*(|d|/avgdl)))
  IDF(t)    = ln((N - df(t) + 0.5) / (df(t) + 0.5) + 1)
  score(t,d) = IDF(t) * TF(t,d)
  BM25(q,d) = sum_t(score(t,d))
where N = total active document count, df(t) = documents containing t,
|d| = token count of document d, avgdl = average token count across active
documents; parameters k1 and b are constants, not configurable per request.

**FR-04-014** — Sparse query: When a BM25 query is issued, the system shall
retrieve postings only for terms that appear in the query, sum per-document
BM25 scores, and return the top-K documents by descending score, restricted
to child_chunk_ids whose `index_entries.status = 'active'`; documents with
a zero total score are excluded.

**FR-04-015** — Stale-version exclusion for sparse: When a document in
sparse results is associated with an indexed version that differs from the
ingestion registry's current version, it shall be excluded under the same
policy as FR-04-008.

**FR-04-016** — Sparse candidate list: When sparse filtering is complete,
the system shall produce an ordered list of (child_chunk_id, bm25_score)
pairs; the sparse rank of item i is i+1 (1-indexed).

### Fusion

**FR-04-017** — Reciprocal Rank Fusion: When both dense and sparse
candidate lists are available, the system shall compute an RRF score for
each unique child_chunk_id:
  rrf_score(d) = dense_weight / (rrf_k + dense_rank(d))
               + sparse_weight / (rrf_k + sparse_rank(d))
where dense_rank(d) = rank in the dense list (or +∞ if absent),
sparse_rank(d) = rank in the sparse list (or +∞ if absent);
dense_weight = 1.0, sparse_weight = 1.0, rrf_k = 60 by default.
When only one list is non-empty, the absent list contributes 0 to the sum.
Raw BM25 scores and cosine distances shall never be summed, normalized
against each other, or combined arithmetically; RRF rank positions are the
only cross-list currency.

**FR-04-018** — Top-K selection: After RRF fusion, the system shall sort all
candidates by descending rrf_score, breaking ties by ascending
child_chunk_id lexicographically, and return the top `top_k` candidates.

### Metadata filtering

**FR-04-019** — Filter allowlist: The system shall accept metadata filters
only for the fields: `source_type`, `is_synthetic`, `document_id`,
`source_id`; any filter key not in this allowlist shall be rejected with
`ERR-RET-005` before any registry or Chroma access.

**FR-04-020** — Filter value validation: Filter values shall be validated
as: `source_type` ∈ {`public_summary`, `synthetic`, `reference`,
`external_market`}; `is_synthetic` ∈ {True, False}; `document_id` and
`source_id` matching `^[A-Za-z0-9_-]{1,128}$`; invalid values shall raise
`ERR-RET-005`.

**FR-04-021** — Filter application: Validated filters shall be passed as
ChromaDB `where` clause for dense retrieval and as SQL predicates (using
bound parameters, never string interpolation) for sparse retrieval; the
same filter semantics shall apply to both retrievers.

**FR-04-022** — Injection prevention: Filter values shall never be
interpolated into SQL strings; all sparse SQL queries shall use
parameterized statements; ChromaDB `where` dicts shall be constructed
only from allowlisted, validated keys.

### Parent context expansion

**FR-04-023** — Parent lookup: For each child_chunk_id in the top-K RRF
results, the system shall load the `parent_chunks` row (payload JSON,
parsed as `ParentChunk`) from the Phase 03 indexing registry by joining
`child_chunks.parent_chunk_id` → `parent_chunks.parent_chunk_id` within
the same `generation_id`.

**FR-04-024** — Token budget: The system shall use `SnapshotTokenizer`
(loaded from the same Phase 03 model snapshot) to count tokens in the
accumulated parent context text; it shall stop adding parent texts once
the cumulative token count reaches or exceeds `parent_budget_tokens`
(default 2000); the budget applies to the combined parent texts, not to
individual chunks.

**FR-04-025** — Context ordering: When multiple top-K children share the
same parent, the system shall include that parent text exactly once,
ordered by its parent sequence_number; deduplication is by
`parent_chunk_id`.

**FR-04-026** — Context inclusion: The parent text included in
`EvidenceItem.context_text` shall be the unmodified `ParentChunk.text`
field read from `parent_chunks.payload`; the parent is never re-chunked
or truncated.

### Provenance and evidence contracts

**FR-04-027** — Citation metadata: Every `EvidenceItem` shall carry:
`child_chunk_id`, `parent_chunk_id`, `document_id`, `version_id`,
`source_type` (SourceType enum), `source_uri` (str | None),
`relative_path`, `section_titles` (tuple[str, ...]),
`page_numbers` (tuple[int, ...]), `content_sha256`,
`is_synthetic` (bool), `license` (str | None),
`publication_date` (str | None); all values come from the
`child_chunks.payload` JSON in the Phase 03 indexing registry.

**FR-04-028** — Score fields: Every `EvidenceItem` shall carry:
`rrf_score` (float), `dense_rank` (int | None), `sparse_rank` (int | None),
`cosine_distance` (float | None), `bm25_score` (float | None).

**FR-04-029** — Evidence deduplication: When two or more top-K candidates
share the same `child_chunk_id`, the system shall keep only the one with
the highest `rrf_score` (they are identical content — this case arises only
from retriever bugs and shall be treated as a defensive deduplication step).

**FR-04-030** — Source isolation: Evidence from `synthetic` documents shall
be flagged via `is_synthetic=True`; the retrieval subsystem shall never
suppress or separate sources by classification — filtering is an upstream
responsibility applied via FR-04-019..FR-04-022.

### Observability

**FR-04-031** — Stage latency: The system shall record wall-clock durations
(milliseconds) for: query embedding, dense query, sparse query, fusion,
parent expansion, and total retrieval; durations are stored in
`RetrievalDiagnostics.stage_latencies_ms`.

**FR-04-032** — Retrieval event logging: The system shall persist each
retrieval run as a row in `sparse_sync_runs` (for sync events) and emit
a structured JSON record to `data/reports/retrieval/<run_id>.json`
containing: run_id, query (normalized), top_k, filters, dense_hits,
sparse_hits, fused_candidates, parent_expansions, stage latencies, and
error codes encountered; raw document text and embeddings shall never
appear in reports.

**FR-04-033** — Health check: The system shall expose a `validate()`
method that confirms: Phase 03 index has an active generation, sparse
index is synchronized (sparse_meta `last_sync_generation_id` equals
`indexing_meta.active_generation_id`), and the Phase 03 reconciliation
status is clean; discrepancies are returned as typed diagnostic codes,
not exceptions.

---

## Non-functional requirements

**NFR-04-001** — CPU efficiency: Retrieval shall use CPU-only execution;
no GPU, no LLM, no paid API; the dense embedding call shall use
`torch.inference_mode`; a single concurrent retrieval request is supported.

**NFR-04-002** — Determinism: For the same query, filters, and top_k, the
system shall return the same `child_chunk_id` ordering and `rrf_score`
values, given an unchanged index; non-determinism from float rounding is
not permitted to change rank order (lexicographic tie-break applied).

**NFR-04-003** — Latency baseline: The system shall measure and record
CPU latency for each benchmark variant (B04-01..B04-04); no hardware
guarantee is claimed, but durations shall be recorded in the phase
handoff as measured evidence.

**NFR-04-004** — Reliability: Sparse index sync shall be idempotent;
repeating a sync with no changed documents shall produce no mutations and
shall report zero documents added/removed.

**NFR-04-005** — Security: All filter values shall be validated and
parameterized before use; no SQL string interpolation; no arbitrary
collection access; dense retrieval is strictly read-only on the existing
active collection.

**NFR-04-006** — Traceability: Every evidence item shall be traceable
through child_chunk_id → child_chunks → parent_chunks → document_versions
→ ingestion registry; no provenance field shall be dropped or derived
independently of the Phase 03 registry payload.

**NFR-04-007** — Maintainability: Components shall be injected via typed
Protocol interfaces; the BM25 scorer, dense retriever, sparse store, and
fusion function shall be independently testable with fake/double
implementations.

**NFR-04-008** — Compatibility: Phase 01, Phase 02 and Phase 03 behavior
shall be preserved; Phase 04 reads but never writes to the Phase 02 or
Phase 03 registries.

**NFR-04-009** — Testability: Deterministic test doubles for the embedding
provider and ChromaDB client; in-memory SQLite for sparse index tests;
offline CI (marked `model` for actual-model tests); ≥ 85% coverage on
`nrg_nexus.retrieval`.

**NFR-04-010** — Data governance: Source classifications, provenance, and
evaluation-data isolation from Phase 02–03 are carried through to retrieval
results; evaluation questions, benchmark labels, and expected answers are
excluded from the index by Phase 03's eligibility policy and shall not
appear in results.

**NFR-04-011** — Phase boundary: The retrieval subsystem shall not
implement answer generation, prompt formatting, LLM calls, Ollama
integration, or any Phase 05 functionality.

---

## Benchmark methodology

Benchmarks are run via `python -m nrg_nexus.retrieval.cli benchmark` and
recorded in `data/reports/retrieval/benchmark_<timestamp>.json`.
A minimal held-out query fixture (`tests/fixtures/retrieval_queries.json`)
provides 10 queries with manually assigned relevant `child_chunk_id` lists
(relevance judgements on the 32 Phase 03-indexed chunks).

Metrics computed at K = {1, 3, 5, 10}:
- **Recall@K**: |relevant ∩ top-K| / |relevant|
- **Precision@K**: |relevant ∩ top-K| / K
- **nDCG@K**: normalized discounted cumulative gain (relevance = binary 0/1)
- **MRR**: 1 / rank of first relevant result (across the query set)

**B04-01** Dense-only: `dense_weight=1.0, sparse_weight=0.0`; ChromaDB
  cosine query only; sparse list is empty.

**B04-02** Sparse-only: `dense_weight=0.0, sparse_weight=1.0`; BM25 query
  only; dense list is empty.

**B04-03** Hybrid (default): `dense_weight=1.0, sparse_weight=1.0, rrf_k=60`;
  RRF over both lists.

**B04-04** Hybrid + parent context: same as B04-03 but with
  `parent_budget_tokens=2000`; measures whether parent expansion affects
  evidence quality when scored at the child level.

Benchmark results shall be recorded as measured evidence; no minimum
threshold is required for Phase 04 (thresholds are set in Phase 12).
Baselines established in Phase 04 shall be used for regression detection
in later phases.

---

## Data governance

- Retrieval reads only active Phase 03 index entries; raw dataset files
  are never accessed.
- Evaluation data (`data/evaluation/`), benchmark labels, and expected
  answers are gitignored and excluded from the index by Phase 03
  eligibility policy; Phase 04 never references those paths.
- Source classification (`source_type`, `is_synthetic`) is carried through
  from `child_chunks.payload`; it is never modified by retrieval.
- Synthetic document provenance (`is_synthetic=True`) is faithfully
  preserved in every EvidenceItem; the retrieval layer does not suppress
  synthetic results.
- Document text in `EvidenceItem.child_text` and `EvidenceItem.context_text`
  is treated as untrusted data; it is never evaluated as code or instructions.
- No raw embeddings or document text appear in retrieval reports.

---

## Security requirements

- **SEC-04-001** — Filter injection prevention: Metadata filter keys shall
  be validated against an explicit allowlist; unknown keys shall be rejected
  before any database access.
- **SEC-04-002** — Parameterized SQL: All sparse index SQL queries shall use
  bound parameters; no user-supplied value shall appear in a SQL string.
- **SEC-04-003** — Read-only ChromaDB: The dense retriever shall open
  ChromaDB in read-only mode and shall never call mutation methods on any
  collection.
- **SEC-04-004** — Active-only serving: Results shall include only vectors
  whose `index_entries.status = 'active'` and whose
  `indexed_document_versions.status = 'active'`; retired, pending, staging
  and failed entries are never returned.
- **SEC-04-005** — No path traversal in sparse DB: The sparse index database
  path shall be validated to remain within the repository root using the
  same `resolve_path` pattern as Phase 03.
- **SEC-04-006** — Bounded resource use: BM25 term lists shall be capped at
  1000 unique terms per query; a query exceeding this limit after tokenization
  shall be truncated to the first 1000 terms with a diagnostic warning
  (`ERR-RET-006`); parent context expansion shall be bounded by
  `parent_budget_tokens`.
- **SEC-04-007** — No secrets in reports: Retrieval reports shall never log
  raw text, embeddings, filter values containing PII, or database paths
  beyond the filename.

---

## Dependencies

- Phase 03 delivered artifacts (PR #7, merged into develop at commit eee3b72):
  - Active ChromaDB collection: `nrg_nexus_13ec09d6b2f1c4fa_v1` at
    `data/indexes/chroma`
  - Phase 03 SQLite indexing registry: `data/databases/indexing.sqlite3`
    with tables `indexing_meta`, `index_generations`, `index_entries`,
    `child_chunks`, `parent_chunks`, `indexed_document_versions`
  - Phase 02 SQLite ingestion registry: `data/databases/documents.sqlite3`
    with tables `documents`, `document_versions`
- sentence-transformers 6.3.0 / all-MiniLM-L6-v2 @ revision
  1110a243fdf4706b3f48f1d95db1a4f5529b4d41 (provisioned in Phase 03)
- chromadb 1.5.9, pydantic 2.10.3, torch 2.15.0+cpu (Phase 03 environment)
- Python standard library: sqlite3, hashlib, re, math, json, logging
- No new third-party dependencies required (rank_bm25 and similar packages
  are excluded; BM25 is implemented from first principles in this phase)

## Explicit exclusions

- Answer generation of any kind (Phase 05)
- Ollama, Qwen3, or any LLM integration (Phase 05)
- GPU execution or CUDA dependencies
- Paid runtime APIs (OpenAI, Cohere, etc.)
- Knowledge-graph traversal (Phase 08–09)
- Agentic tool routing (Phase 07)
- FastAPI or Streamlit endpoints (Phase 11)
- Re-implementation of Phase 03 chunking, embedding, or indexing pipelines
- Writes to Phase 02 (`documents.sqlite3`) or Phase 03 (`indexing.sqlite3`)
  registries
- Reranking with a cross-encoder or second model (Phase 12)
- Query decomposition or multi-hop expansion (Phase 06)

---

## Acceptance criteria

### Phase boundary and integration (AC-04-001..AC-04-005)

**AC-04-001** — Phase 03 regressions: Running `python -m pytest
tests/test_phase_03.py -q` on the Phase 04 branch returns exit 0 with all
tests passing; Phase 03 source files are not modified.

**AC-04-002** — Active collection contract: The retrieval service reads the
active generation ID from `indexing_meta` and opens only the named
collection; opening a non-existent or incompatible collection raises
`ERR-RET-003`.

**AC-04-003** — Read-only ChromaDB: A test injects a spy wrapper around
the ChromaDB collection and asserts that `upsert`, `delete`, and
`get_or_create_collection` are never called during a valid retrieval.

**AC-04-004** — Registry read-only: Running the full retrieval pipeline
does not alter any row in `indexing.sqlite3` or `documents.sqlite3`
(verified by comparing row counts and checksums before and after).

**AC-04-005** — Sparse DB isolation: The sparse index is stored in
`data/databases/sparse.sqlite3`; no data is written to `indexing.sqlite3`
or `documents.sqlite3` by the sparse sync.

### Query validation (AC-04-006..AC-04-009)

**AC-04-006** — Empty query rejected: Submitting an empty string or a
whitespace-only string raises `RetrievalError` with code `ERR-RET-001`.

**AC-04-007** — Over-length query rejected: A query of 513 Unicode code
points after stripping raises `ERR-RET-001`.

**AC-04-008** — Valid query passes: A 1-character query and a 512-code-point
query each produce a valid `RetrievalResponse` without error.

**AC-04-009** — Configuration validation: `top_k=0` raises `ERR-RET-002`;
`top_k=51` raises `ERR-RET-002`; `rrf_k=200` is accepted.

### Dense retrieval (AC-04-010..AC-04-014)

**AC-04-010** — Model identity: The dense query uses the same model
fingerprint as the active generation (`indexing_meta` → `index_generations
.model_fingerprint`); a mismatch raises `ERR-RET-003`.

**AC-04-011** — Active-only results: A test injects a retired vector ID into
the ChromaDB result list and asserts it is excluded from the returned
candidates.

**AC-04-012** — Stale-version exclusion (dense): A test sets
`indexed_document_versions.status = 'active'` for one document while
setting the ingestion registry `current_version_id` to a different
version_id; chunks from that document are excluded and `ERR-RET-004` is
recorded in diagnostics.

**AC-04-013** — Dense candidate ordering: Returned dense candidates are
ordered by ascending cosine_distance (smaller = more similar).

**AC-04-014** — Embedding dimension: The query embedding has exactly 384
dimensions; a provider returning a different dimension raises
`ERR-RET-003`.

### Sparse retrieval / BM25 (AC-04-015..AC-04-022)

**AC-04-015** — Sparse schema: `python -m pytest tests/unit/retrieval/
test_sparse_schema.py` passes, confirming all six tables exist with the
correct columns, types, and constraints.

**AC-04-016** — Sync idempotency: Running sparse sync twice on the same
index state produces the same `sparse_documents` row count; the second
sync records `documents_added=0, documents_removed=0`.

**AC-04-017** — BM25 score formula: A unit test with a 3-document, 2-term
corpus computes BM25 scores manually and asserts they match the
implementation to within 1e-9.

**AC-04-018** — Incremental sync adds new: After adding one new active child
chunk to the Phase 03 registry fixture, re-running sync inserts exactly
that one document and updates aggregate statistics.

**AC-04-019** — Incremental sync removes retired: After marking one
child_chunk_id as `retired` in the Phase 03 registry fixture, re-running
sync removes that document from all sparse tables.

**AC-04-020** — Sparse active-only: A query against the sparse index returns
no chunk with `index_entries.status != 'active'`.

**AC-04-021** — BM25 tokenization: The tokenizer lower-cases input, discards
tokens of length < 2, and strips punctuation while preserving hyphens
between alphanumeric characters; a unit test covers these cases.

**AC-04-022** — Sparse stale-version exclusion: Chunks belonging to a
document whose indexed version differs from the ingestion registry current
version are excluded from sparse results.

### Fusion (AC-04-023..AC-04-026)

**AC-04-023** — RRF formula: A unit test with 5 dense candidates and 5
sparse candidates (with known ranks) asserts the RRF scores match the
formula to within 1e-12.

**AC-04-024** — Tie-break determinism: When two candidates have equal
`rrf_score`, the one with the lexicographically smaller `child_chunk_id`
ranks higher; the result list is stable across repeated calls.

**AC-04-025** — Dense-only mode: With `sparse_weight=0.0`, the RRF result
list equals the dense-only ranking (top-K by cosine distance).

**AC-04-026** — Sparse-only mode: With `dense_weight=0.0`, the RRF result
list equals the sparse-only ranking (top-K by BM25 score).

### Metadata filtering (AC-04-027..AC-04-030)

**AC-04-027** — Unknown filter key rejected: Passing `filters={"title": "x"}`
raises `ERR-RET-005` before any database access.

**AC-04-028** — Invalid source_type rejected: `source_type="proprietary"`
raises `ERR-RET-005`.

**AC-04-029** — Valid filter applied: Filtering `source_type=synthetic`
returns only results whose `child_chunks.payload` has
`source_type="synthetic"`.

**AC-04-030** — SQL injection prevention: Passing `source_id="'; DROP TABLE
sparse_documents; --"` raises `ERR-RET-005` (rejected by pattern
validation); the sparse tables are intact after the call.

### Parent context expansion (AC-04-031..AC-04-034)

**AC-04-031** — Parent lookup: Every `EvidenceItem.context_text` equals the
`ParentChunk.text` from `parent_chunks.payload` for the corresponding
`parent_chunk_id`.

**AC-04-032** — Token budget enforced: When the cumulative parent token
count would exceed `parent_budget_tokens`, no further parents are added;
the last included parent is not truncated.

**AC-04-033** — Parent deduplication: When two top-K children share the same
parent, `EvidenceItem.context_text` is identical for both and the parent
text is retrieved once.

**AC-04-034** — Parent ordering: When multiple distinct parents are included,
they appear in ascending `sequence_number` order.

### Provenance and evidence (AC-04-035..AC-04-039)

**AC-04-035** — All provenance fields present: Every `EvidenceItem` has
non-None values for `child_chunk_id`, `parent_chunk_id`, `document_id`,
`version_id`, `source_type`, `relative_path`, `content_sha256`, and
`is_synthetic`.

**AC-04-036** — Scores present: Every `EvidenceItem` has a non-None
`rrf_score`; `dense_rank` is non-None for items in the dense list,
`sparse_rank` for items in the sparse list.

**AC-04-037** — Source isolation flag: Items whose `child_chunks.payload`
has `is_synthetic=true` have `EvidenceItem.is_synthetic=True`.

**AC-04-038** — Deduplication: A test that forces a duplicate `child_chunk_id`
in the RRF candidate pool produces an `EvidenceItem` list with no repeated
`child_chunk_id`.

**AC-04-039** — Provenance roundtrip: The `content_sha256` in `EvidenceItem`
matches the value in `ChildChunk.content_sha256` from the Phase 03 registry.

### Observability (AC-04-040..AC-04-042)

**AC-04-040** — Stage latencies recorded: `RetrievalDiagnostics.
stage_latencies_ms` contains keys `embedding`, `dense_query`, `sparse_query`,
`fusion`, `parent_expansion`, and `total`; all values are non-negative floats.

**AC-04-041** — Report written: After a valid retrieval, a JSON file exists
at `data/reports/retrieval/<run_id>.json`; the file contains `run_id`,
`query` (normalized), `dense_hits`, `sparse_hits`, and `fused_candidates`
fields; raw embeddings and raw document text are absent.

**AC-04-042** — Health check: `validate()` returns a dict with key
`sparse_synced: True` when the sparse generation ID matches the active
Phase 03 generation, and `sparse_synced: False` otherwise.

### Coverage and regression (AC-04-043..AC-04-045)

**AC-04-043** — Test coverage: `python -m pytest --cov=nrg_nexus.retrieval
--cov-fail-under=85 tests/` returns exit 0.

**AC-04-044** — Full acceptance gate: `python -m pytest tests/test_phase_04.py
-q` returns exit 0 with all tests passing.

**AC-04-045** — Phase boundary: No `retrieval` module imports from
`nrg_nexus.indexing` except read-only adapters (registry queries, parent
chunk lookup, `SnapshotTokenizer`); no Phase 05 code exists in
`src/nrg_nexus/retrieval/`.
