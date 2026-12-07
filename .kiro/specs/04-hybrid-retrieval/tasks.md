# Tasks: hybrid-retrieval

Dependency-ordered implementation tasks for Codex. Each task lists its ID,
requirement refs, dependencies, skills, expected output files, acceptance
criteria, and test requirements. Tests are written alongside each task and
must pass before the next task starts. All deviations are recorded in the
phase handoff with evidence. Codex must not commit or push; Kiro handles
all git operations.

---

- [ ] T04-01 Package scaffold, config, exceptions, and data contracts
  Refs: FR-04-001, FR-04-002, FR-04-003, NFR-04-007, NFR-04-009.
  Deps: none.
  Skills: python-engineering, spec-driven-development.

  Create the `src/nrg_nexus/retrieval/` package with:
  - `__init__.py` — public API surface; re-exports `RetrievalService`,
    `RetrievalRequest`, `RetrievalResponse`, `EvidenceItem`.
  - `exceptions.py` — `ErrorCode` StrEnum (ERR-RET-001..ERR-RET-010) and
    `RetrievalError(Exception)` with `.code` attribute, identical pattern
    to `nrg_nexus.indexing.exceptions`.
  - `config.py` — `RetrievalConfig` frozen pydantic model: `enabled`,
    `top_k` (1–50, default 10), `rrf_k` (10–200, default 60),
    `dense_weight` (0.0–1.0, default 1.0), `sparse_weight` (0.0–1.0,
    default 1.0), `parent_budget_tokens` (100–4000, default 2000),
    `sparse_db_path` (Path, default `data/databases/sparse.sqlite3`),
    `report_dir` (Path, default `data/reports/retrieval`), and an embedded
    `IndexingConfig` field (from `nrg_nexus.indexing.config`) for path
    resolution; `extra="forbid"`.
  - `models.py` — frozen pydantic models as specified in design §14:
    `RetrievalFilters`, `RetrievalRequest`, `SourceReference`,
    `RetrievalCandidate`, `EvidenceItem`, `RetrievalDiagnostics`,
    `RetrievalResponse`; import `SourceType` and `SHA256` from
    `nrg_nexus.ingestion.models`; import `ChildChunk`, `ParentChunk` from
    `nrg_nexus.indexing.models`.

  Expected output files:
    `src/nrg_nexus/retrieval/__init__.py`
    `src/nrg_nexus/retrieval/exceptions.py`
    `src/nrg_nexus/retrieval/config.py`
    `src/nrg_nexus/retrieval/models.py`

  Acceptance criteria: AC-04-009 (config validation rejects out-of-range).
  Tests: `tests/unit/retrieval/test_config.py` — verify range validation;
         `tests/unit/retrieval/test_models.py` — verify field presence and
         frozen enforcement on `EvidenceItem` and `RetrievalRequest`.

---

- [ ] T04-02 Query validator and normalizer
  Refs: FR-04-001, FR-04-002; AC-04-006, AC-04-007, AC-04-008.
  Deps: T04-01.
  Skills: python-engineering, security-engineering.

  Create `src/nrg_nexus/retrieval/query.py`:
  - `QueryValidator.validate(query: str) → str` — strips whitespace,
    rejects empty/whitespace-only (ERR-RET-001), rejects
    `len(stripped) > 512` (ERR-RET-001), returns stripped text.
  - `QueryNormalizer.normalize(query: str) → str` — lower-case,
    collapse `\s+` to single space; preserves original in diagnostics.

  Expected output files:
    `src/nrg_nexus/retrieval/query.py`

  Acceptance criteria: AC-04-006, AC-04-007, AC-04-008.
  Tests: `tests/unit/retrieval/test_query.py` — empty string, whitespace,
         513-code-point string, 1-char string, 512-code-point string,
         normalization of mixed case and multi-space.

---

- [ ] T04-03 Metadata filter allowlist and injection prevention
  Refs: FR-04-019, FR-04-020, FR-04-021, FR-04-022; AC-04-027, AC-04-028,
        AC-04-029, AC-04-030.
  Deps: T04-01.
  Skills: security-engineering, python-engineering.

  Create `src/nrg_nexus/retrieval/filters.py`:
  - `FILTER_ALLOWLIST` dict as specified in design §11.
  - `FilterValidator.validate(filters: dict) → None` — raises ERR-RET-005
    on unknown key or invalid value; called before any database access.
  - `filter_to_chroma_where(filters: RetrievalFilters) → dict | None` —
    builds ChromaDB `where` clause with `{"$eq": ...}` entries for each
    non-None filter; returns `None` if all filters are None.
  - `filter_to_sql_clause(filters: RetrievalFilters) → tuple[str, list]` —
    builds SQL `AND ...` fragment and bound parameter list;
    never interpolates values into the SQL string.

  Expected output files:
    `src/nrg_nexus/retrieval/filters.py`

  Acceptance criteria: AC-04-027, AC-04-028, AC-04-029, AC-04-030.
  Tests: `tests/unit/retrieval/test_filters.py` — unknown key, invalid
         source_type, SQL injection-looking source_id rejected; valid filter
         produces correct Chroma dict and SQL clause (parameters verified).
  Security tests: `tests/security/retrieval/test_filter_injection.py` —
         confirm ERR-RET-005 raised for SQL-injection-looking source_id before
         any database access; `tests/security/retrieval/
         test_sql_parameterization.py` — confirm all SQL strings contain only
         `?` placeholders, no f-strings.

---

- [ ] T04-04 Phase 03 registry readers (read-only adapters)
  Refs: FR-04-004, FR-04-007, FR-04-008, FR-04-023, FR-04-027; AC-04-002,
        AC-04-004, AC-04-005.
  Deps: T04-01.
  Skills: python-engineering, safe-sql.

  Create `src/nrg_nexus/retrieval/registry.py`:
  - `IndexingRegistryReader(db_path: Path)` — opens `indexing.sqlite3`
    read-only (URI mode `?mode=ro`); never opens in write mode.
    Methods:
      `get_active_generation() → dict | None` — reads `indexing_meta`
        key `active_generation_id`, then fetches the matching row from
        `index_generations`; returns `None` if absent.
      `get_active_child_chunk_ids(generation_id: str) → frozenset[str]` —
        SELECT child_chunk_id FROM index_entries WHERE status='active' AND
        generation_id=? (parameterized).
      `get_active_document_versions(generation_id: str) → dict[str, str]` —
        maps document_id → version_id for active indexed_document_versions.
      `get_child_chunk_payload(generation_id: str, child_chunk_id: str) → str`
        — returns payload JSON string from child_chunks.
      `get_parent_chunk_payload(generation_id: str, parent_chunk_id: str) → str`
        — returns payload JSON string from parent_chunks.
  - `IngestionRegistryReader(db_path: Path)` — wraps `IngestionRegistryAdapter`
    from `nrg_nexus.indexing.registry_adapter` (reuse Phase 03 adapter);
    exposes `get_current_version(document_id: str) → dict | None`.
  - `ActiveVersionValidator` — takes both readers; exposes
    `validate(generation_id: str, candidate_chunk_ids: Iterable[str],
              diagnostics_warnings: list[str]) → frozenset[str]`
    applying both active-entry and stale-version checks (design §12).

  Expected output files:
    `src/nrg_nexus/retrieval/registry.py`

  Acceptance criteria: AC-04-002, AC-04-004, AC-04-011, AC-04-012.
  Tests: `tests/unit/retrieval/test_registry.py` — in-memory SQLite fixture
         populated with minimal indexing registry schema; test active gen
         lookup, active chunk filter, stale-version exclusion, ERR-RET-004
         diagnostic recorded.

---

- [ ] T04-05 Dense retrieval adapter
  Refs: FR-04-004, FR-04-005, FR-04-006, FR-04-007, FR-04-008, FR-04-009;
        AC-04-003, AC-04-010, AC-04-011, AC-04-012, AC-04-013, AC-04-014.
  Deps: T04-03, T04-04.
  Skills: python-engineering, embedding-engineering.

  Create `src/nrg_nexus/retrieval/dense.py`:
  - `DenseRetriever(chroma_path: Path, collection_name: str,
                    expected_fingerprint: str)` — opens the ChromaDB
    collection via `client.get_collection(name=..., embedding_function=None)`;
    never calls `get_or_create_collection`, `upsert`, `delete`, or `modify`.
    Verifies collection metadata `model_fingerprint` matches
    `expected_fingerprint`; mismatch raises ERR-RET-009.
    Method `query(query_embedding: tuple[float, ...], n_results: int,
                  where: dict | None) → list[tuple[str, float]]` — calls
    `collection.query(query_embeddings=[list(query_embedding)],
    n_results=n_results, include=["metadatas","documents","distances"],
    where=where)`; extracts `child_chunk_id` from vector_id by splitting on
    first `:` (format `"{gen}:{child_chunk_id}"`); returns list of
    (child_chunk_id, cosine_distance) ordered by ascending distance.

  Query embedding: phase 04 retrieves query embedding by calling
  `SentenceTransformerProvider(EmbeddingConfig()).embed([normalized_query])[0]`;
  the fingerprint from `SentenceTransformerProvider.fingerprint` is compared
  to the active generation's `model_fingerprint`; mismatch raises ERR-RET-003.
  Dimension validated to be 384; raises ERR-RET-003 on mismatch.

  Expected output files:
    `src/nrg_nexus/retrieval/dense.py`

  Acceptance criteria: AC-04-003, AC-04-010, AC-04-011, AC-04-013,
                       AC-04-014.
  Tests: `tests/unit/retrieval/test_dense.py` — mock ChromaDB client
         verifies no mutation methods called; ordering by ascending distance;
         dimension mismatch raises ERR-RET-003.
  Security tests: `tests/security/retrieval/test_readonly_chroma.py` —
         spy on collection object asserts `upsert`, `delete`,
         `get_or_create_collection` are never called.

---

- [ ] T04-06 BM25 tokenizer and scorer
  Refs: FR-04-011, FR-04-013; AC-04-017, AC-04-021.
  Deps: T04-01.
  Skills: python-engineering, hybrid-retrieval.

  Create `src/nrg_nexus/retrieval/sparse/tokenizer.py`:
  - `BM25Tokenizer` per design §6: lower-case, strip punct (keep hyphens
    between alphanumeric), split, discard len < 2 or > 64.

  Create `src/nrg_nexus/retrieval/sparse/scorer.py`:
  - `BM25Scorer(k1=1.5, b=0.75)` per design §7:
    `idf(N, df) → float`: `math.log((N - df + 0.5) / (df + 0.5) + 1)`
    `tf(freq, doc_len, avgdl) → float`: Okapi TF formula
    `score(query_terms, postings, doc_lengths, N, avgdl) → dict[int, float]`

  Expected output files:
    `src/nrg_nexus/retrieval/sparse/__init__.py`
    `src/nrg_nexus/retrieval/sparse/tokenizer.py`
    `src/nrg_nexus/retrieval/sparse/scorer.py`

  Acceptance criteria: AC-04-017, AC-04-021.
  Tests:
    `tests/unit/retrieval/test_bm25_tokenizer.py` — lower-case, punct,
      hyphen between alnum preserved, hyphen at start/end stripped,
      min-len, max-len.
    `tests/unit/retrieval/test_bm25_scorer.py` — 3-document 2-term corpus:
      hand-computed IDF and TF to 1e-9; score for 0-matching-term doc = 0.

---

- [ ] T04-07 Sparse index schema and store
  Refs: FR-04-010; AC-04-015, AC-04-005.
  Deps: T04-06.
  Skills: python-engineering, safe-sql.

  Create `src/nrg_nexus/retrieval/sparse/schema.py`:
  - DDL strings for all six tables and all indexes as specified in design §8.
  - `SCHEMA_VERSION = 1`.
  - `create_schema(connection: sqlite3.Connection) → None` — executes all DDL
    plus `PRAGMA user_version = 1` and `INSERT OR IGNORE` into `sparse_meta`.

  Create `src/nrg_nexus/retrieval/sparse/store.py`:
  - `SparseStore(path: Path)` — context manager;
    `connect(*, write: bool = False)` opens the database in URI mode
    (`?mode=ro` or `?mode=rwc`), verifying `PRAGMA user_version = 1`
    (or creating schema on first write); raises `ERR-RET-007` on
    `sqlite3.Error` or OS error; uses WAL mode on write connections.
    Path resolved via `IndexingConfig.resolve_path()` pattern.

  Expected output files:
    `src/nrg_nexus/retrieval/sparse/schema.py`
    `src/nrg_nexus/retrieval/sparse/store.py`

  Acceptance criteria: AC-04-015, AC-04-005.
  Tests: `tests/unit/retrieval/test_sparse_schema.py` — creates schema in
         in-memory SQLite; confirms all six tables exist with correct column
         names, types, CHECK constraints, and UNIQUE constraints; confirms
         `sparse_statistics` has exactly one row (stat_id=1).

---

- [ ] T04-08 Sparse index sync
  Refs: FR-04-012, FR-04-014, FR-04-015, FR-04-016; AC-04-016, AC-04-018,
        AC-04-019, AC-04-020, AC-04-022.
  Deps: T04-07, T04-04.
  Skills: python-engineering, hybrid-retrieval, safe-sql.

  Create `src/nrg_nexus/retrieval/sparse/sync.py`:
  - `SparseSyncService(sparse_store: SparseStore,
                       indexing_registry: IndexingRegistryReader,
                       ingestion_registry: IngestionRegistryReader,
                       tokenizer: BM25Tokenizer)` — implements the
    incremental sync algorithm from design §9 exactly; uses
    `ChildChunk.model_validate_json(payload)` to get `token_count` and `text`
    for tokenization; records each run in `sparse_sync_runs`;
    executes all mutations in a single `BEGIN IMMEDIATE ... COMMIT`;
    raises `ERR-RET-007` on database error and updates `sparse_sync_runs`
    with `status='failed'` in a separate transaction.
    `sync() → dict[str, int]` — returns `{"documents_added": N,
    "documents_removed": N, "generation_id": str, "status": str}`.

  Apply stale-version filter (FR-04-015): after identifying active chunks
  to add, exclude any whose `indexed_document_versions.version_id` differs
  from `documents.current_version_id` via `IngestionRegistryReader`.

  Expected output files:
    `src/nrg_nexus/retrieval/sparse/sync.py`

  Acceptance criteria: AC-04-016, AC-04-018, AC-04-019, AC-04-020,
                       AC-04-022.
  Tests: `tests/unit/retrieval/test_sync.py` — in-memory sparse + indexing
         registry SQLite fixtures; test: initial sync adds correct count;
         second sync idempotent (0 added, 0 removed); sync after one new
         active chunk adds exactly 1; sync after one chunk retired removes
         exactly 1; statistics (total_docs, avgdl) updated correctly.

---

- [ ] T04-09 BM25 sparse query
  Refs: FR-04-013, FR-04-014, FR-04-015, FR-04-016; AC-04-020, AC-04-022.
  Deps: T04-07, T04-08.
  Skills: python-engineering, hybrid-retrieval, safe-sql.

  Extend `src/nrg_nexus/retrieval/sparse/store.py` with:
  - `SparseStore.query(query_terms: list[str], top_k: int,
                       where_clause: str, params: list) → list[tuple[str, float]]`:
    - Retrieves postings only for terms present in both `query_terms` and
      `sparse_terms` (single parameterized `IN (?, ?, ...)` or via a temp
      table for large term sets; never string interpolation).
    - Sums per-document BM25 scores using `BM25Scorer`.
    - Returns list of (child_chunk_id, bm25_score) ordered by descending
      score, restricted to `index_entries.status='active'` via join.
    - Excludes documents with zero total score.
    - Applies `where_clause` and `params` for metadata filtering.
    - Query term list truncated to 1000 terms (ERR-RET-006 diagnostic).

  Expected output files: extends `src/nrg_nexus/retrieval/sparse/store.py`.

  Acceptance criteria: AC-04-020, AC-04-022, AC-04-023 (partial —
                       sparse list accuracy).
  Tests: `tests/unit/retrieval/test_sync.py` extended with query tests;
         confirm zero-score docs excluded; confirm active-only filtering.

---

- [ ] T04-10 RRF fusion
  Refs: FR-04-017, FR-04-018; AC-04-023, AC-04-024, AC-04-025, AC-04-026.
  Deps: T04-05, T04-09.
  Skills: hybrid-retrieval, python-engineering.

  Create `src/nrg_nexus/retrieval/fusion.py`:
  - `rrf(dense_candidates, sparse_candidates, *, k, dense_weight,
        sparse_weight, top_k) → list[tuple[str, float, int|None, int|None]]`
    — exact formula from design §10:
      `score(d) = dense_weight / (k + dense_rank(d))
                + sparse_weight / (k + sparse_rank(d))`
    Missing list contributes 0. Sort by descending score, ties by ascending
    `child_chunk_id`. Return top_k.

  Expected output files:
    `src/nrg_nexus/retrieval/fusion.py`

  Acceptance criteria: AC-04-023, AC-04-024, AC-04-025, AC-04-026.
  Tests: `tests/unit/retrieval/test_fusion.py`:
    - 5 dense + 5 sparse candidates with known ranks → assert RRF scores
      to 1e-12.
    - Both same candidate → scores sum correctly.
    - dense_weight=0.0 → sparse-only ordering.
    - sparse_weight=0.0 → dense-only ordering.
    - Tie-break: equal score → lexicographic child_chunk_id ascending.
    - top_k=3 from 10 candidates → exactly 3 returned.

---

- [ ] T04-11 Parent context expansion
  Refs: FR-04-023, FR-04-024, FR-04-025, FR-04-026; AC-04-031, AC-04-032,
        AC-04-033, AC-04-034.
  Deps: T04-04, T04-10.
  Skills: python-engineering, embedding-engineering.

  Create `src/nrg_nexus/retrieval/context.py`:
  - `ParentContextExpander(registry: IndexingRegistryReader,
                           tokenizer: SnapshotTokenizer,
                           budget: int = 2000)` per design §13.
    `expand(fused, generation_id) → list[tuple[str, str, str]]`:
      - process candidates in descending `rrf_score` order
      - for each `child_chunk_id`, load `child_chunks.parent_chunk_id` from
        registry (single query JOIN child_chunks)
      - deduplicate by `parent_chunk_id` (track seen set)
      - for each unique parent: load `parent_chunks.payload`, parse as
        `ParentChunk`, count tokens via `tokenizer.count(parent.text)`
      - if `cumulative_tokens + count > budget`: stop (do not truncate)
      - add to result; cumulative_tokens += count
      Returns list sorted by parent `sequence_number` ascending
      (not by processing order), with the original child_chunk_id mapped.

  Expected output files:
    `src/nrg_nexus/retrieval/context.py`

  Acceptance criteria: AC-04-031, AC-04-032, AC-04-033, AC-04-034.
  Tests: `tests/unit/retrieval/test_context.py`:
    - single child → parent text equals ParentChunk.text from payload.
    - two children same parent → parent retrieved once.
    - budget exceeded on 3rd parent → only 2 included, 3rd not truncated.
    - ordering by sequence_number ascending.

---

- [ ] T04-12 Evidence builder and deduplication
  Refs: FR-04-027, FR-04-028, FR-04-029, FR-04-030; AC-04-035, AC-04-036,
        AC-04-037, AC-04-038, AC-04-039.
  Deps: T04-04, T04-11.
  Skills: python-engineering, data-provenance.

  Create `src/nrg_nexus/retrieval/evidence.py`:
  - `EvidenceBuilder(registry: IndexingRegistryReader)`:
    `build(fused_top_k, dense_map, sparse_map, context_map,
           generation_id) → list[EvidenceItem]`:
      - For each (child_chunk_id, rrf_score, dense_rank, sparse_rank):
          1. Load `child_chunks.payload` → `ChildChunk.model_validate_json`
          2. Retrieve `context_text` from `context_map[child_chunk_id]`
             (parent text); if not found, use `ChildChunk.text` as fallback.
          3. Retrieve `cosine_distance` from `dense_map.get(child_chunk_id)`.
          4. Retrieve `bm25_score` from `sparse_map.get(child_chunk_id)`.
          5. Build `EvidenceItem` from all ChildChunk fields + scores.
      - Deduplicate by `child_chunk_id` (keep highest `rrf_score`).
      - Return list ordered by descending `rrf_score`.

  Expected output files:
    `src/nrg_nexus/retrieval/evidence.py`

  Acceptance criteria: AC-04-035, AC-04-036, AC-04-037, AC-04-038,
                       AC-04-039.
  Tests: `tests/unit/retrieval/test_evidence.py`:
    - all required fields present and non-None for required ones.
    - is_synthetic=True propagated correctly.
    - duplicate child_chunk_id → deduplicated to highest rrf_score.
    - content_sha256 matches ChildChunk field from payload.

---

- [ ] T04-13 Observability: stage latency and report writer
  Refs: FR-04-031, FR-04-032, FR-04-033; AC-04-040, AC-04-041, AC-04-042.
  Deps: T04-12.
  Skills: rag-observability, python-engineering.

  Create `src/nrg_nexus/retrieval/observability.py`:
  - `RetrievalObserver(report_dir: Path)`:
    `record(response: RetrievalResponse) → None` — writes JSON to
    `report_dir/<run_id>.json`; JSON keys: `run_id`, `query` (normalized
    only), `top_k`, `filters` (field names only, not values for id fields),
    `dense_hits`, `sparse_hits`, `fused_candidates`, `parent_expansions`,
    `stage_latencies_ms`, `warnings`; never includes raw text or embeddings.

  Stage latency is measured in `RetrievalService` using `perf_counter()`
  (not in this module); `RetrievalObserver` only writes the final report.

  `validate()` method in `RetrievalService`: confirms active generation
  exists, sparse `last_sync_generation_id` equals active gen, reconciliation
  status (read from indexing registry reporting tables); returns
  `{"generation_ok": bool, "sparse_synced": bool, "reconciliation_ok": bool}`.

  Expected output files:
    `src/nrg_nexus/retrieval/observability.py`

  Acceptance criteria: AC-04-040, AC-04-041, AC-04-042.
  Tests: `tests/unit/retrieval/test_observability.py`:
    - report file written with correct keys.
    - raw text absent from report JSON.
    - validate() returns sparse_synced=True when gen IDs match.

---

- [ ] T04-14 Retrieval service (top-level orchestrator)
  Refs: FR-04-001..FR-04-033, all NFRs; AC-04-001..AC-04-044.
  Deps: T04-02, T04-03, T04-04, T04-05, T04-09, T04-10, T04-11, T04-12,
        T04-13.
  Skills: python-engineering, hybrid-retrieval, reranking.

  Create `src/nrg_nexus/retrieval/service.py`:
  - `RetrievalService(root: Path, config: RetrievalConfig,
                      embedding_provider: EmbeddingProvider | None = None)`:
    Constructor: load `SentenceTransformerProvider(config.indexing.embedding)`
    if no provider injected; resolve all paths via `config.indexing.
    resolve_path(root, ...)`; instantiate `IndexingRegistryReader`,
    `IngestionRegistryReader`, `SparseStore`, `BM25Tokenizer`,
    `BM25Scorer`, `FilterValidator`, `QueryValidator`, `QueryNormalizer`,
    `DenseRetriever`, `ActiveVersionValidator`, `SparseSyncService`,
    `ParentContextExpander` (using `SnapshotTokenizer` from same snapshot),
    `EvidenceBuilder`, `RetrievalObserver`.

    `retrieve(request: RetrievalRequest) → RetrievalResponse`:
      Measure stage latencies with `perf_counter()`. Full pipeline:
      1. Validate query and config → ERR-RET-001, ERR-RET-002.
      2. Normalize query.
      3. Validate filters → ERR-RET-005.
      4. Load active generation → ERR-RET-003.
      5. [embedding stage] Embed normalized query.
      6. [dense_query stage] Query ChromaDB; apply active-version filter.
      7. [sparse_query stage] Tokenize; query sparse store; apply active-version filter.
      8. [fusion stage] RRF.
      9. [parent_expansion stage] Expand parents up to budget.
      10. Build evidence items.
      11. Write report (RetrievalObserver).
      12. Return RetrievalResponse.

    `validate() → dict[str, bool]` — health check per design §16.
    `sync() → dict[str, int]` — delegates to `SparseSyncService.sync()`.

  Expected output files:
    `src/nrg_nexus/retrieval/service.py`

  Acceptance criteria: AC-04-001..AC-04-044 (all full-pipeline ACs).
  Tests:
    `tests/integration/retrieval/test_lifecycle.py` — full pipeline with
    fake embedding provider, real in-memory ChromaDB under `tmp_path`,
    in-memory sparse SQLite; test: valid query returns evidence; empty index
    returns empty evidence; stale version document excluded from results;
    report file written.

---

- [ ] T04-15 CLI
  Refs: FR-04-033, NFR-04-003; AC-04-044.
  Deps: T04-14.
  Skills: python-engineering.

  Create `src/nrg_nexus/retrieval/cli.py`:
  - `python -m nrg_nexus.retrieval.cli search <query>` — run one retrieval,
    print `RetrievalResponse.model_dump_json(indent=2)` to stdout.
  - `python -m nrg_nexus.retrieval.cli sync` — call `service.sync()`,
    print counts.
  - `python -m nrg_nexus.retrieval.cli validate` — print health dict;
    exit 3 if `sparse_synced=False` or `generation_ok=False`.
  - `python -m nrg_nexus.retrieval.cli benchmark [--output <path>]` —
    run `BenchmarkRunner` with `tests/fixtures/retrieval_queries.json`;
    write benchmark report.
  - Global flags: `--config <path>`, `--top-k N`, `--filters <JSON>`,
    `--json`, `--verbose`.
  - Exit codes: 0 OK, 2 config/usage, 3 data/integrity, 4 index unavailable,
    5 resource limit.

  Expected output files:
    `src/nrg_nexus/retrieval/cli.py`

  Acceptance criteria: AC-04-044 (CLI reachable).
  Tests: `tests/integration/retrieval/test_cli.py` — `search`, `sync`,
         `validate` commands with mocked service; verify exit codes.

---

- [x] T04-16 Benchmark runner and query fixture
  Refs: NFR-04-003, benchmark methodology (B04-01..B04-04);
        AC-04-044.
  Deps: T04-14.
  Skills: rag-evaluation, python-engineering.

  Create `src/nrg_nexus/retrieval/benchmark.py`:
  - `BenchmarkRunner(service: RetrievalService)`:
    `run(queries_fixture: Path, variants, output: Path) → dict[str, dict]`
    — per design §17; computes Recall@K, Precision@K, nDCG@K (binary
    relevance), MRR at K ∈ {1,3,5,10} for each variant.

  Create `tests/fixtures/retrieval_queries.json`:
  - 10 queries with manually assigned `relevant_chunk_ids`; all relevant
    IDs must be valid `child_chunk_id` values present in the Phase 03
    index (verified against `data/databases/indexing.sqlite3`); at least
    1 relevant chunk per query.

  Expected output files:
    `src/nrg_nexus/retrieval/benchmark.py`
    `tests/fixtures/retrieval_queries.json`

  Acceptance criteria: benchmark produces a valid JSON report with all four
                       variants; no minimum threshold enforced this phase.
  Tests: `tests/integration/retrieval/test_benchmark.py` — run benchmark
         with fixture queries; assert report JSON has keys for all variants
         and all metrics@K; Recall@10 ≥ 0 (non-negative sanity).

  **COMPLETE (ST04-09):** Fixture populated with 10 queries and relevance judgements
  (9 single-relevant + 1 two-relevant). Actual results:
  B04-01: Recall@5=1.00, Precision@1=0.70, nDCG@5=0.869, MRR=0.825.
  B04-02: Recall@5=1.00, Precision@1=0.80, nDCG@5=0.906, MRR=0.875.
  B04-03: Recall@5=1.00, Precision@1=0.70, nDCG@5=0.869, MRR=0.825.
  B04-04: Recall@5=1.00, Precision@1=0.70, nDCG@5=0.869, MRR=0.825.
  Evidence: stabilization-codex-report.json §st04_09, verify-report.json §benchmark_results.

---

- [ ] T04-17 Actual-model smoke test (marked `model`)
  Refs: AC-04-010, AC-04-014, NFR-04-001.
  Deps: T04-14.
  Skills: embedding-engineering.

  Create `tests/integration/retrieval/test_model_smoke.py` (pytest marker
  `model`; deselected in ordinary CI, mandatory locally):
  - Load `SentenceTransformerProvider` with live model snapshot.
  - Embed one query string; verify 384 dims, L2-normalized, finite.
  - Instantiate `RetrievalService` against the actual Phase 03 index
    at `data/databases/indexing.sqlite3` and `data/indexes/chroma`.
  - Run one `retrieve()` call; assert `len(evidence) > 0` and all
    provenance fields populated.
  - Verify model fingerprint matches the active generation's
    `model_fingerprint`.

  Expected output files:
    `tests/integration/retrieval/test_model_smoke.py`

  Acceptance criteria: AC-04-010 (model identity), AC-04-014 (dimension).

---

- [ ] T04-18 Security tests
  Refs: SEC-04-001..SEC-04-007; AC-04-003, AC-04-011, AC-04-030.
  Deps: T04-05, T04-08, T04-09.
  Skills: security-engineering, automated-testing.

  Complete the security test suite:
  - `tests/security/retrieval/test_filter_injection.py` — confirm
    `{"table": "x"}` raises ERR-RET-005; SQL-injection-looking source_id
    raises ERR-RET-005; no database connection opened for rejected filters.
  - `tests/security/retrieval/test_sql_parameterization.py` — inspect
    all SQL strings in `sparse/store.py` and `sparse/sync.py` to confirm
    all user-supplied values use `?` placeholders; use `ast.parse` or
    regex over source to assert no f-strings or `%` in SQL constant
    strings.
  - `tests/security/retrieval/test_readonly_chroma.py` — wrap ChromaDB
    collection object with a spy; run full `retrieve()`; assert `upsert`,
    `delete`, `get_or_create_collection` call counts are 0.
  - `tests/security/retrieval/test_active_only.py` — inject a retired
    vector into the ChromaDB query result; assert it is not present in
    `EvidenceItem` list.

  Expected output files:
    `tests/security/retrieval/test_filter_injection.py`
    `tests/security/retrieval/test_sql_parameterization.py`
    `tests/security/retrieval/test_readonly_chroma.py`
    `tests/security/retrieval/test_active_only.py`

  Acceptance criteria: AC-04-003, AC-04-011, AC-04-030.

---

- [ ] T04-19 Acceptance gate and coverage
  Refs: AC-04-043, AC-04-044, AC-04-045, NFR-04-009.
  Deps: T04-01..T04-18.
  Skills: acceptance-verification, automated-testing.

  Create `tests/test_phase_04.py`:
  - Positive tests: valid query returns non-empty evidence with all
    provenance fields; `is_synthetic` propagated; stage latencies recorded;
    report file written; RRF scores non-negative.
  - Negative tests: empty query raises ERR-RET-001; unknown filter key
    raises ERR-RET-005; no active generation raises ERR-RET-003;
    retired chunk excluded from evidence; `validate()` returns
    `sparse_synced=False` when generation IDs differ.
  - Phase boundary: assert `src/nrg_nexus/retrieval/` has no import of
    `nrg_nexus.indexing` except allowed modules (`registry_adapter`,
    `models`, `config`, `embeddings.sentence_transformer`,
    `embeddings.fingerprint`, `embeddings.validation`); assert no
    `ollama`, `openai`, or `langchain` imports.

  Run `python -m pytest tests/test_phase_04.py -q` → exit 0.
  Run `python -m pytest --cov=nrg_nexus.retrieval --cov-fail-under=85
       tests/ -q` → exit 0.

  Expected output files:
    `tests/test_phase_04.py`

  Acceptance criteria: AC-04-043, AC-04-044, AC-04-045.

---

- [ ] T04-20 Consolidated Codex review
  Refs: all FRs/NFRs/ACs.
  Deps: T04-01..T04-19.
  Skills: automated-code-review, acceptance-verification.

  Codex performs exactly one consolidated review covering: correctness of
  BM25 formula (k1=1.5, b=0.75, IDF), RRF formula (k=60, equal weights),
  active-version filtering, filter injection prevention, ChromaDB read-only
  enforcement, stale-version exclusion, parent context budget, provenance
  field completeness, SQL parameterization, test quality, phase boundary
  (no Phase 05 code), coverage ≥ 85%, and regression against Phase 03.
  Remediation ≤ 3 attempts; targeted verification only afterwards.

---

- [ ] T04-21 Kiro: ADRs, usage guide, docs, traceability
  Refs: FR-04-027 (output contract), NFR-04-006.
  Owner: Kiro (not Codex).
  Deps: T04-20.

  - Write ADRs 0008–0011 (docs/adr/): BM25 first principles, SQLite
    inverted index, RRF equal-weight fusion, 2000-token parent budget.
  - Write docs/RETRIEVAL.md usage guide: sync, search, validate, benchmark
    CLI examples; config fields; offline and online retrieval modes.
  - Update docs/ARCHITECTURE.md with Phase 04 output contract (§retrieval).
  - Update docs/TRACEABILITY.md: Phase 04 requirement-level table.
  - Update docs/PRD.md, docs/SRS.md Phase 04 status.
  - Update config/phase_registry.json Phase 04 entry (already present).
  - Write Phase 04 handoff report (docs/handoffs/phase-04.md).

---

- [ ] T04-22 Kiro: local dataset verification and delivery
  Owner: Kiro (not Codex).
  Deps: T04-21.

  - Run `python -m nrg_nexus.retrieval.cli sync` on the local Phase 03
    index (expect 32 documents synced to sparse index).
  - Run `python -m nrg_nexus.retrieval.cli validate` → exit 0.
  - Run 10 queries from `tests/fixtures/retrieval_queries.json` via
    `python -m nrg_nexus.retrieval.cli search`; record evidence counts
    and stage latencies in handoff.
  - Run `python -m nrg_nexus.retrieval.cli benchmark --output data/reports/
    retrieval/` → record B04-01..B04-04 baseline metrics.
  - Run all gates:
      `python scripts/validate_starter.py` → exit 0
      `python -m pytest tests/ -q --ignore=tests/integration/retrieval/
        test_model_smoke.py` → all pass
      `python -m pytest tests/test_phase_04.py -q` → exit 0
      `python -m pytest --cov=nrg_nexus.retrieval --cov-fail-under=85
        tests/ -q` → exit 0
      `python -m ruff check src tests` → exit 0
      `python -m mypy src` → exit 0
      `pip-audit` → exit 0
      `git diff --check` → exit 0
  - Stage explicit paths, commit to `feat/phase-04-hybrid-retrieval`,
    push, open PR against develop, watch CI.

## Completion state

No tasks complete yet. All items checked off upon Codex/Kiro delivery.
