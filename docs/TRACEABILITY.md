# Traceability

Phase-level summary plus requirement-level rows for each delivered phase.
Status reflects evidence recorded in `docs/handoffs/phase-NN.md` and the
Codex report under `.state/NN/codex-to-kiro.json` (preserved, never rewritten).

| Phase | Acceptance | Planned test | Status |
|---|---|---|---|
| FR-01 | FR-01-AC1 | tests/test_phase_01.py | implemented |
| FR-02 | FR-02-AC1 | tests/test_phase_02.py | implemented |
| FR-03 | FR-03-AC1 | tests/test_phase_03.py | implemented |
| FR-04 | FR-04-AC1 | tests/test_phase_04.py | integrated |
| FR-05 | FR-05-AC1 | tests/test_phase_05.py | planned |
| FR-06 | FR-06-AC1 | tests/test_phase_06.py | planned |
| FR-07 | FR-07-AC1 | tests/test_phase_07.py | planned |
| FR-08 | FR-08-AC1 | tests/test_phase_08.py | planned |
| FR-09 | FR-09-AC1 | tests/test_phase_09.py | planned |
| FR-10 | FR-10-AC1 | tests/test_phase_10.py | planned |
| FR-11 | FR-11-AC1 | tests/test_phase_11.py | planned |
| FR-12 | FR-12-AC1 | tests/test_phase_12.py | planned |
| FR-13 | FR-13-AC1 | tests/test_phase_13.py | planned |
| FR-14 | FR-14-AC1 | tests/test_phase_14.py | planned |

## Phase 02 â€” document-ingestion (requirement-level)

Acceptance criteria AC-02-001..AC-02-024 are defined and evidenced in
`docs/handoffs/phase-02.md`. Coverage: 97.31% on `nrg_nexus.ingestion`
(required â‰¥ 85%). Local dataset verification: 14 documents ingested, 14
unchanged on the second run.

| Requirement | Title | Acceptance | Test evidence | Status |
|---|---|---|---|---|
| FR-02-001 | Document discovery | AC-02-022 | tests/unit/ingestion/test_discovery.py | implemented |
| FR-02-002 | Manifest validation | AC-02-004 | tests/unit/ingestion/test_manifest.py | implemented |
| FR-02-003 | File validation | AC-02-011, AC-02-012 | tests/security/ingestion/test_path_security.py, test_resource_limits.py | implemented |
| FR-02-004 | PDF loader | AC-02-001, AC-02-003 | tests/unit/ingestion/loaders/test_pdf.py | implemented |
| FR-02-005 | DOCX loader | AC-02-001, AC-02-003 | tests/unit/ingestion/loaders/test_docx.py | implemented |
| FR-02-006 | Markdown loader | AC-02-001 | tests/unit/ingestion/loaders/test_markdown.py | implemented |
| FR-02-007 | TXT loader | AC-02-001 | tests/unit/ingestion/loaders/test_text.py | implemented |
| FR-02-008 | Text normalization | AC-02-002 | tests/unit/ingestion/test_normalization.py | implemented |
| FR-02-009 | Metadata enrichment | AC-02-014 | tests/unit/ingestion/test_metadata.py | implemented |
| FR-02-010 | Document identity | AC-02-005 | tests/unit/ingestion/test_hashing.py, test_registry.py | implemented |
| FR-02-011 | Integrity verification | AC-02-009 | tests/unit/ingestion/test_validators.py | implemented |
| FR-02-012 | Duplicate detection | AC-02-006 | tests/unit/ingestion/test_deduplication.py | implemented |
| FR-02-013 | Incremental ingestion | AC-02-022 | tests/integration/ingestion/test_incremental.py | implemented |
| FR-02-014 | Version management | AC-02-006, AC-02-007 | tests/integration/ingestion/test_versioning.py, tests/unit/ingestion/test_versioning.py | implemented |
| FR-02-015 | SQLite document registry | AC-02-009 | tests/unit/ingestion/test_registry.py, tests/integration/ingestion/test_registry_persistence.py | implemented |
| FR-02-016 | Processed artifact persistence | AC-02-009 | tests/unit/ingestion/test_persistence.py | implemented |
| FR-02-017 | Batch ingestion | AC-02-008 | tests/integration/ingestion/test_batch.py | implemented |
| FR-02-018 | Dry-run mode | AC-02-010 | tests/integration/ingestion/test_dry_run.py | implemented |
| FR-02-019 | CLI | AC-02-018 | tests/integration/ingestion/test_cli.py | implemented |
| FR-02-020 | Observability | AC-02-017 | tests/unit/ingestion/test_reporting.py | implemented |
| FR-02-021 | Failure recovery | AC-02-008, AC-02-009 | tests/integration/ingestion/test_batch.py, test_registry_persistence.py | implemented |
| FR-02-022 | Source isolation | AC-02-014, AC-02-015, AC-02-016 | tests/security/ingestion/test_data_exclusion.py | implemented |
| FR-02-023 | Output contract | AC-02-024 | tests/integration/ingestion/test_single_document.py | implemented |
| NFR-02-001..008 | Non-functional | AC-02-019..AC-02-021 | tests/test_phase_02.py (FR-02-AC1) plus scoped suites above | verified |

Phase 02 review outcome: exactly one consolidated Codex review; all HIGH and
MEDIUM findings remediated; residual LOW findings registered in
`docs/TECHNICAL_DEBT.md`.

## Phase 03 â€” embedding-and-indexing (requirement-level)

Acceptance criteria AC-03-001..AC-03-035 per the Phase 03 spec; coverage
86.95% on `nrg_nexus.indexing` (required â‰¥ 85%); 111 tests passed offline,
113 with the actual model included (verify gate). Local dataset: 14
documents indexed (26 parent chunks, 32 child chunks, 32 vectors), 14
unchanged on the repeat run, reconciliation clean.

| Requirement | Title | Acceptance | Test evidence | Status |
|---|---|---|---|---|
| FR-03-001 | Registry integration | AC-03-001 | tests/unit/indexing/test_inputs.py | implemented |
| FR-03-002 | Artifact validation | AC-03-002 | tests/unit/indexing/test_inputs.py, tests/security/indexing/test_artifact_security.py | implemented |
| FR-03-003 | Eligibility policy | AC-03-003, AC-03-028 | tests/unit/indexing/test_inputs.py, tests/security/indexing/test_artifact_security.py | implemented |
| FR-03-004 | Tokenizer abstraction | AC-03-006 (basis) | tests/unit/indexing/test_chunking.py, tests/integration/indexing/test_model_smoke.py | implemented |
| FR-03-005 | Structure-aware parent chunking | AC-03-004 | tests/unit/indexing/test_chunking.py | implemented |
| FR-03-006 | Token-aware child chunking | AC-03-005 | tests/unit/indexing/test_chunking.py | implemented |
| FR-03-007 | Truncation prevention | AC-03-006, AC-03-007 | tests/unit/indexing/test_chunking.py, tests/integration/indexing/test_model_smoke.py | implemented |
| FR-03-008 | Chunk identity | AC-03-008 | tests/unit/indexing/test_chunking.py | implemented |
| FR-03-009 | Parent-child relationships | AC-03-009 | tests/unit/indexing/test_chunking.py, tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-010 | Chunk provenance | AC-03-010, AC-03-029 | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-011 | Local embedding provider | AC-03-011 | tests/integration/indexing/test_model_smoke.py (actual model, offline) | implemented |
| FR-03-012 | Model identity | AC-03-011 (fingerprint) | tests/integration/indexing/test_model_smoke.py | implemented |
| FR-03-013 | Embedding validation | AC-03-012, AC-03-013 | tests/security/indexing/test_cache_corruption.py, tests/integration/indexing/test_model_smoke.py | implemented |
| FR-03-014 | Embedding cache | AC-03-014 | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-015 | Cache invalidation | AC-03-015 | tests/integration/indexing/test_lifecycle.py, tests/security/indexing/test_cache_corruption.py | implemented |
| FR-03-016 | Persistent vector store | AC-03-017 | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-017 | Collection compatibility | AC-03-018 | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-018 | Chunk registry | AC-03-009 (basis) | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-019 | Incremental indexing | AC-03-019, AC-03-020 | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-020 | Version-aware replacement | AC-03-021 | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-021 | Stale-vector cleanup | AC-03-022 | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-022 | Index reconciliation | AC-03-024 | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-023 | Failure recovery | AC-03-023, AC-03-025 | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-024 | Explicit rebuild | AC-03-024 | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-025 | CLI and dry run | AC-03-026 | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-026 | Observability | AC-03-030 | tests/integration/indexing/test_lifecycle.py | implemented |
| FR-03-027 | Phase 04 output contract | AC-03-035 (docs) | docs/ARCHITECTURE.md Â§indexing, docs/INDEXING.md | documented |
| NFR-03-001..010 | Non-functional | AC-03-011..AC-03-034 | tests/test_phase_03.py (FR-03-AC1) plus suites above | verified |

Phase 03 review outcome: exactly one consolidated Codex review; one
targeted remediation (tokenizer logging); zero blocking findings;
Kiro resolved a dependency typing blocker by pinning pydantic 2.10.3.

## Phase 04 — hybrid-retrieval (requirement-level)

Acceptance criteria AC-04-001..AC-04-045 per the Phase 04 spec; coverage
87.34% on `nrg_nexus.retrieval` (required ≥ 85%); 342 tests pass, 5 skipped,
0 failed (final acceptance commit 2211537; stabilization: 338 passed; original
delivery: 308 passed, 2 known pre-existing UTF-8 TD failures, 5 skipped).
Local dataset: 32 child chunks indexed into sparse_index.sqlite3 (622 terms,
avgdl=63.0625), idempotent second sync confirmed. Active generation after
ST04-01 rebuild: `02a181be2105471ab0d77274f40dad5f`, fingerprint
`7e048bbbc6f02b40`. sparse_corpus_ok=true (fixed in commit 2211537).

| Requirement | Title | Acceptance | Test evidence | Status |
|---|---|---|---|---|
| FR-04-001 | Query validation | AC-04-006, AC-04-007, AC-04-008 | tests/acceptance/test_phase_04.py | implemented |
| FR-04-002 | Query normalization | AC-04-021 (tokenizer) | tests/acceptance/test_phase_04.py | implemented |
| FR-04-003 | Retrieval configuration | AC-04-009 | tests/acceptance/test_phase_04.py | implemented |
| FR-04-004 | Active collection lookup | AC-04-002 | tests/integration/retrieval/test_lifecycle.py | implemented |
| FR-04-005 | Query embedding | AC-04-010 | tests/unit/retrieval/test_dense.py | implemented |
| FR-04-006 | ChromaDB query (read-only) | AC-04-003 | tests/security/retrieval/test_readonly_chroma.py | implemented |
| FR-04-007 | Active-vector filtering | AC-04-011 | tests/security/retrieval/test_active_only.py | implemented |
| FR-04-008 | Stale-version exclusion | AC-04-012 | tests/security/retrieval/test_active_only.py | implemented |
| FR-04-009 | Dense candidate list | AC-04-013 | tests/unit/retrieval/test_dense.py | implemented |
| FR-04-010 | Sparse index storage | AC-04-015 | tests/unit/retrieval/test_sparse_schema.py | implemented |
| FR-04-011 | BM25 tokenization | AC-04-021 | tests/acceptance/test_phase_04.py | implemented |
| FR-04-012 | Sparse index sync | AC-04-016, AC-04-018, AC-04-019 | tests/unit/retrieval/test_sync.py | implemented |
| FR-04-013 | BM25 scoring | AC-04-017 | tests/acceptance/test_phase_04.py | implemented |
| FR-04-014 | Sparse query | AC-04-020, AC-04-026 | tests/security/retrieval/test_active_only.py, tests/integration/retrieval/test_lifecycle.py | implemented |
| FR-04-015 | Stale-version exclusion (sparse) | AC-04-022 | tests/security/retrieval/test_active_only.py | implemented |
| FR-04-016 | Sparse candidate list | AC-04-026 | tests/integration/retrieval/test_lifecycle.py | implemented |
| FR-04-017 | RRF fusion | AC-04-023 | tests/acceptance/test_phase_04.py | implemented |
| FR-04-018 | Top-K selection with tie-break | AC-04-024 | tests/acceptance/test_phase_04.py | implemented |
| FR-04-019 | Filter allowlist | AC-04-027 | tests/security/retrieval/test_filter_injection.py | implemented |
| FR-04-020 | Filter value validation | AC-04-028 | tests/security/retrieval/test_filter_injection.py | implemented |
| FR-04-021 | Filter application | AC-04-029 | tests/integration/retrieval/test_lifecycle.py | implemented |
| FR-04-022 | Injection prevention | AC-04-030 | tests/security/retrieval/test_filter_injection.py | implemented |
| FR-04-023 | Parent lookup | AC-04-031 | tests/unit/retrieval/test_context.py | implemented |
| FR-04-024 | Token budget | AC-04-032 | tests/unit/retrieval/test_context.py | implemented |
| FR-04-025 | Context ordering | AC-04-034 | tests/unit/retrieval/test_context.py | implemented |
| FR-04-026 | Context inclusion | AC-04-031, AC-04-033 | tests/unit/retrieval/test_context.py | implemented |
| FR-04-027 | Citation metadata | AC-04-035 | tests/integration/retrieval/test_lifecycle.py | implemented |
| FR-04-028 | Score fields | AC-04-036 | tests/integration/retrieval/test_lifecycle.py | implemented |
| FR-04-029 | Evidence deduplication | AC-04-038 | tests/acceptance/test_phase_04.py | implemented |
| FR-04-030 | Source isolation flag | AC-04-037 | tests/integration/retrieval/test_lifecycle.py | implemented |
| FR-04-031 | Stage latency | AC-04-040 | tests/acceptance/test_phase_04.py | implemented |
| FR-04-032 | Retrieval event logging | AC-04-041 | tests/integration/retrieval/test_lifecycle.py | implemented |
| FR-04-033 | Health check | AC-04-042 | tests/integration/retrieval/test_lifecycle.py | implemented |
| NFR-04-001 | CPU efficiency | AC-04-043 (coverage), AC-04-010 | tests/acceptance/test_phase_04.py | verified |
| NFR-04-002 | Determinism | AC-04-024 | tests/acceptance/test_phase_04.py | verified |
| NFR-04-003 | Latency baseline | B04-01..B04-04 | benchmark CLI | verified |
| NFR-04-004 | Idempotent sync | AC-04-016 | tests/unit/retrieval/test_sync.py | verified |
| NFR-04-005 | Security / parameterized SQL | AC-04-030 | tests/security/retrieval/test_filter_injection.py | verified |
| NFR-04-006 | Traceability | AC-04-035, AC-04-039 | tests/integration/retrieval/test_lifecycle.py | verified |
| NFR-04-007 | Maintainability | AC-04-043 | tests/acceptance/test_phase_04.py | verified |
| NFR-04-008 | Compatibility | AC-04-001, AC-04-004, AC-04-005 | tests/test_phase_03.py, tests/integration/retrieval/test_lifecycle.py | verified |
| NFR-04-009 | Testability / coverage | AC-04-043 | python -m pytest --cov=nrg_nexus.retrieval --cov-fail-under=85 | verified |
| NFR-04-010 | Data governance | AC-04-003, AC-04-004, AC-04-005 | tests/security/retrieval/test_active_only.py | verified |
| NFR-04-011 | Phase boundary | AC-04-045 | tests/acceptance/test_phase_04.py | verified |

### AC-04-001..AC-04-045 full evidence table

| AC | Title | Status | Test / Evidence |
|---|---|---|---|
| AC-04-001 | Phase 03 regression | PASS | tests/test_phase_03.py::test_phase_03_regression PASSED |
| AC-04-002 | Active collection contract | PASS | tests/integration/retrieval/test_lifecycle.py::test_sparse_sync_then_retrieve |
| AC-04-003 | Read-only ChromaDB | PASS | tests/security/retrieval/test_readonly_chroma.py (5 tests) |
| AC-04-004 | Registry read-only | PASS | tests/integration/retrieval/test_lifecycle.py verifies registries unchanged |
| AC-04-005 | Sparse DB isolation | PASS | sparse_sync writes only to sparse_index.sqlite3 |
| AC-04-006 | Empty query rejected | PASS | tests/acceptance/test_phase_04.py::test_ac_04_006_empty_query_rejected |
| AC-04-007 | 513-codepoint query rejected | PASS | tests/acceptance/test_phase_04.py::test_ac_04_007_513_codepoint_rejected |
| AC-04-008 | 1-char and 512-codepoint accepted | PASS | tests/acceptance/test_phase_04.py::test_ac_04_008_one_char_accepted |
| AC-04-009 | top_k=0 and top_k=51 rejected | PASS | tests/acceptance/test_phase_04.py::test_ac_04_009_top_k_zero_raises |
| AC-04-010 | Model identity / fingerprint check | PASS | tests/unit/retrieval/test_dense.py; CLI search confirms ERR-RET-003 on mismatch |
| AC-04-011 | Active-only results (dense) | PASS | tests/security/retrieval/test_active_only.py::test_retired_chunk_excluded |
| AC-04-012 | Stale-version exclusion (dense) | PASS | tests/security/retrieval/test_active_only.py::test_stale_version_excluded_with_warning |
| AC-04-013 | Dense candidate ordering | PASS | tests/unit/retrieval/test_dense.py covers cosine ordering |
| AC-04-014 | Embedding dimension 384 | PASS | tests/unit/retrieval/test_dense.py::test_embedding_dimension_mismatch |
| AC-04-015 | Sparse schema | PASS | tests/unit/retrieval/test_sparse_schema.py (8 tests) |
| AC-04-016 | Sync idempotency | PASS | second sync: documents_added=0, documents_removed=0 |
| AC-04-017 | BM25 formula | PASS | tests/acceptance/test_phase_04.py::test_ac_04_017_bm25_formula (verified to 1e-9) |
| AC-04-018 | Incremental sync adds new | PASS | tests/unit/retrieval/test_sync.py::test_sparse_sync_adds_new_document |
| AC-04-019 | Incremental sync removes retired | PASS | tests/unit/retrieval/test_sync.py::test_sparse_sync_removes_retired_document |
| AC-04-020 | Sparse active-only | PASS | tests/security/retrieval/test_active_only.py::test_retired_chunk_excluded |
| AC-04-021 | BM25 tokenization | PASS | tests/acceptance/test_phase_04.py (lowercase, min-len, hyphen) |
| AC-04-022 | Sparse stale-version exclusion | PASS | tests/security/retrieval/test_active_only.py::test_stale_version_excluded_with_warning |
| AC-04-023 | RRF formula | PASS | tests/acceptance/test_phase_04.py::test_ac_04_023_rrf_formula (verified to 1e-12) |
| AC-04-024 | Tie-break determinism | PASS | tests/acceptance/test_phase_04.py::test_ac_04_024_tie_break_lexicographic |
| AC-04-025 | Dense-only mode | PASS | tests/integration/retrieval/test_lifecycle.py::test_retrieve_dense_only_mode |
| AC-04-026 | Sparse-only mode | PASS | tests/integration/retrieval/test_lifecycle.py::test_retrieve_sparse_only_mode |
| AC-04-027 | Unknown filter rejected | PASS | tests/security/retrieval/test_filter_injection.py::test_unknown_key_rejected_before_db |
| AC-04-028 | Invalid source_type rejected | PASS | tests/security/retrieval/test_filter_injection.py::test_invalid_source_type_rejected |
| AC-04-029 | Valid filter applied | PASS | tests/integration/retrieval/test_lifecycle.py |
| AC-04-030 | SQL injection prevention | PASS | tests/security/retrieval/test_filter_injection.py::test_sql_injection_source_id_rejected |
| AC-04-031 | Parent lookup | PASS | tests/unit/retrieval/test_context.py (5 tests) |
| AC-04-032 | Token budget enforced | PASS | tests/unit/retrieval/test_context.py::test_budget_stops_expansion |
| AC-04-033 | Parent deduplication | PASS | tests/unit/retrieval/test_context.py::test_shared_parent_deduplication |
| AC-04-034 | Parent ordering | PASS | ST04-08: context.py expand() now returns parents sorted by sequence_number ascending; ordering by RRF score of first child corrected; stabilization commit 76cbc48 |
| AC-04-035 | All provenance fields present | PASS | tests/integration/retrieval/test_lifecycle.py; 100% coverage on models.py |
| AC-04-036 | Score fields present | PASS | tests/integration/retrieval/test_lifecycle.py |
| AC-04-037 | is_synthetic flag | PASS | is_synthetic carried from child_chunks.payload |
| AC-04-038 | Evidence deduplication | PASS | tests/acceptance/test_phase_04.py::test_ac_04_038_rrf_deduplication |
| AC-04-039 | content_sha256 roundtrip | PASS | registry adapter and integration tests |
| AC-04-040 | Stage latency keys | PASS | tests/acceptance/test_phase_04.py::test_ac_04_040_stage_latencies_keys |
| AC-04-041 | Report written, no raw embeddings | PASS | tests/integration/retrieval/test_lifecycle.py::test_report_file_created |
| AC-04-042 | Health check validate | PASS | CLI validate: {generation_ok: true, sparse_synced: true, reconciliation_ok: true, sparse_corpus_ok: true} (commit 2211537) |
| AC-04-043 | Coverage ≥85% | PASS | 87.34% (required ≥85%); pytest --cov-fail-under=85 passed coverage gate |
| AC-04-044 | Acceptance tests pass | PASS | tests/acceptance/test_phase_04.py: 21 passed, 0 failed, 0 skipped |
| AC-04-045 | No LLM imports | PASS | tests/acceptance/test_phase_04.py::test_ac_04_045_no_llm_imports PASS |

AC summary: 45 PASS, 0 PARTIAL, 0 SKIP, 0 FAIL. Final acceptance commit 2211537 (2026-12-07): sparse_corpus_ok=true confirmed, 342 tests passed, coverage 87.34%, all gates pass.

ST04-08 corrected AC-04-034 from PARTIAL to PASS (parent ordering fixed:
context.py expand() now sorts by sequence_number ascending; stabilization
commit 76cbc48).

Phase 04 review outcome: exactly one consolidated Codex review (review.json).
Review verdict: APPROVED. 7 findings: F04-01 (MAJOR — empty benchmark fixture,
resolved by ST04-09), F04-02..F04-07 (MINOR — annotation/methodology quality,
all resolved by ST04 remediation). 0 blocking findings. 1 remediation attempt
used: 1 of 3.

### Phase 04 closure limitations (recorded as TD-015..TD-021)

The following items are explicitly dispositioned as open limitations, not
unresolved mandatory blockers. None prevents Phase 05 from starting.

| Item | Description | TD | Disposition |
|---|---|---|---|
| Expanded benchmark | 200-question eligibility analysis deferred | TD-015 | Non-blocking — 10-query smoke fixture demonstrates Recall@5=1.0, MRR≥0.825; full evaluation required before Phase 12 threshold gates |
| Identical B04-03/B04-04 metrics | Hybrid and hybrid+parent produce same Recall/MRR on small fixture | TD-016 | Non-blocking — corpus too small to distinguish; parent coverage verified by distinct context_text in live search |
| Benchmark failure reporting | Exceptions counted as empty results, not separately | TD-017 | Non-blocking — no failures observed; field to add before large-scale evaluation |
| nDCG@5 == nDCG@10 | All relevant results retrieved by rank 5 on this fixture | TD-018 | Non-blocking — mathematically correct for Recall@5=1.0 fixture |
| Provider truncation guard | Pre-embed check via tokenizer; no post-embed assertion | TD-019 | Non-blocking — SnapshotTokenizer count is accurate; assertion to add as hardening |
| Parent fallback on missing parent | child.text used when parent missing and expand=True | TD-020 | Non-blocking — integrity warning raised; exclusion hardening deferred to Phase 05 |
| ChromaDB advisories | 5 advisories, no fix available, trust_remote_code=False | TD-021 | Permitted exception — local-only deployment, non-runtime attack vector |
