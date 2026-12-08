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
| FR-05 | FR-05-AC1 | tests/test_phase_05.py | delivered |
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

## Phase 05 — grounded-generation (requirement-level)

Acceptance criteria AC-05-001..AC-05-055 per `.kiro/specs/05-grounded-generation/requirements.md`;
coverage 92.16% on `nrg_nexus.generation` (required ≥85%); 555 CI tests pass, 5 skipped,
0 failed (commit d5b6ec1). 4 live Qwen3 integration tests pass (249 s). Model: qwen3:4b,
Ollama ID 359d7dd4bcda, Q4_K_M. Generation config: num_ctx=4096.

| Requirement | Title | Acceptance | Test evidence | Status |
|---|---|---|---|---|
| FR-05-001 | Ollama connectivity | AC-05-001 | tests/acceptance/test_phase_05.py::test_ac_05_001 | implemented |
| FR-05-002 | Loopback enforcement | AC-05-002 | tests/acceptance/test_phase_05.py::test_ac_05_002 | implemented |
| FR-05-003 | Model identity | AC-05-003, AC-05-046 | tests/acceptance/test_phase_05.py | implemented |
| FR-05-004 | Inference parameters | AC-05-003 | tests/acceptance/test_phase_05.py::test_ac_05_003_inference_params | implemented |
| FR-05-005 | Context budget constants | AC-05-007, AC-05-011 | tests/unit/generation/test_budget.py | implemented |
| FR-05-006 | Context budget item selection | AC-05-007, AC-05-008, AC-05-009 | tests/unit/generation/test_budget.py | implemented |
| FR-05-007 | Budget exhausted | AC-05-010 | tests/unit/generation/test_budget.py::test_ac_05_010 | implemented |
| FR-05-008 | Budget invariant | AC-05-011 | tests/unit/generation/test_budget.py::test_ac_05_011_budget_invariant | implemented |
| FR-05-009 | Prompt format | AC-05-012, AC-05-013 | tests/unit/generation/test_prompt.py | implemented |
| FR-05-010 | Question prefix | AC-05-014 | tests/unit/generation/test_prompt.py | implemented |
| FR-05-011 | System prompt | AC-05-015 | tests/unit/generation/test_prompt.py | implemented |
| FR-05-012 | Citation index parsing | AC-05-016, AC-05-017, AC-05-018 | tests/unit/generation/test_citation.py | implemented |
| FR-05-013 | Citation fields from app state | AC-05-019, AC-05-020 | tests/unit/generation/test_citation.py | implemented |
| FR-05-014 | Response parsing — happy path | AC-05-021, AC-05-022 | tests/unit/generation/test_parser.py | implemented |
| FR-05-015 | Response parsing — null answer | AC-05-023 | tests/unit/generation/test_parser.py | implemented |
| FR-05-016 | Response parsing — empty string | AC-05-024 | tests/unit/generation/test_parser.py | implemented |
| FR-05-017 | Response parsing — missing keys | AC-05-025, AC-05-026 | tests/unit/generation/test_parser.py | implemented |
| FR-05-018 | Out-of-range citation | AC-05-027 | tests/unit/generation/test_citation.py | implemented |
| FR-05-019 | Answer length limit | AC-05-028 | tests/unit/generation/test_grounding.py | implemented |
| FR-05-020 | Extractive support check | AC-05-029, AC-05-030 | tests/unit/generation/test_grounding.py | implemented |
| FR-05-021 | Abstention — no evidence | AC-05-031 | tests/unit/generation/test_service.py | implemented |
| FR-05-022 | Abstention — model null | AC-05-032 | tests/unit/generation/test_service.py | implemented |
| FR-05-023 | Abstention — empty string | AC-05-033 | tests/unit/generation/test_service.py | implemented |
| FR-05-024 | Abstention — schema failure | AC-05-034 | tests/unit/generation/test_service.py | implemented |
| FR-05-025 | Abstention — no citations | AC-05-035 | tests/unit/generation/test_service.py | implemented |
| FR-05-026 | GenerationResponse schema | AC-05-036, AC-05-052 | tests/unit/generation/test_models.py | implemented |
| FR-05-027 | GenerationDiagnostics | AC-05-038, AC-05-039, AC-05-045, AC-05-047 | tests/unit/generation/test_observability.py | implemented |
| FR-05-028 | Citation schema | AC-05-019, AC-05-037, AC-05-055 | tests/unit/generation/test_citation.py | implemented |
| FR-05-029 | Stage latencies | AC-05-038 | tests/unit/generation/test_observability.py | implemented |
| FR-05-030 | Observability report | AC-05-040 | data/reports/generation/ confirmed on disk | implemented |
| FR-05-031 | Query validation | AC-05-043 | tests/acceptance/test_phase_05.py | implemented |
| FR-05-032 | CLI — generate subcommand | AC-05-041, AC-05-042, AC-05-043 | tests/unit/generation/test_cli.py | implemented |
| FR-05-033 | CLI — benchmark subcommand | AC-05-044 | tests/unit/generation/test_cli.py | implemented |
| FR-05-034 | Diagnostic observability | AC-05-045, AC-05-046, AC-05-047 | tests/unit/generation/test_observability.py | implemented |
| FR-05-035 | Citation integrity | AC-05-055 | tests/integration/generation/test_actual_model.py::test_prompt_injection_actual | implemented |
| FR-05-036 | No external network | AC-05-054 | tests/acceptance/test_phase_05.py | implemented |
| NFR-05-001 | Loopback-only network | AC-05-002, AC-05-054 | tests/acceptance/test_phase_05.py | verified |
| NFR-05-002 | CPU-only execution | AC-05-050 | 555 CI tests pass without live Ollama | verified |
| NFR-05-003 | SnapshotTokenizer (no tiktoken) | AC-05-051 | tests/acceptance/test_phase_05.py::test_ac_05_051 | verified |
| NFR-05-004 | Frozen Pydantic v2 | AC-05-052 | tests/unit/generation/test_models.py | verified |
| NFR-05-005 | No provenance in prompt | AC-05-013, AC-05-053 | tests/unit/generation/test_prompt.py | verified |
| NFR-05-006 | No raw text in diagnostics | NFR-05-011 check | report JSONs confirmed on disk | verified |
| NFR-05-007 | ruff 0 violations | AC-05-048 | python -m ruff check src tests: exit 0 | verified |
| NFR-05-008 | mypy 0 errors | AC-05-049 | python -m mypy src: 97 files, exit 0 | verified |
| NFR-05-009 | Unit tests offline | AC-05-050 | 555 passed without live Ollama | verified |
| NFR-05-010 | Coverage ≥85% | AC-05-050 (gate) | 92.16% (--cov-fail-under=85 passed) | verified |
| NFR-05-011 | provenance_from_app_state | AC-05-055 | citation.py copies fields from EvidenceItem only | verified |

### AC-05-001..AC-05-055 full evidence table

| AC | Status | Evidence |
|---|---|---|
| AC-05-001 | PASS | unit test: unreachable Ollama raises ERR-GEN-001 |
| AC-05-002 | PASS | unit test: non-loopback URL raises ValueError |
| AC-05-003 | PASS | unit test: think=False in options, model=qwen3:4b |
| AC-05-004 | PASS | unit test: HTTP 503 raises ERR-GEN-002 |
| AC-05-005 | PASS | unit test: non-JSON body raises ERR-GEN-003 |
| AC-05-006 | PASS | unit test: timeout raises ERR-GEN-004 |
| AC-05-007 | PASS | unit test: budget truncation ≤3328 tokens, descending rrf_score |
| AC-05-008 | PASS | unit test: no item splitting |
| AC-05-009 | PASS | unit test: budget_omitted_count correct |
| AC-05-010 | PASS | unit test: zero-fit raises ERR-GEN-006 |
| AC-05-011 | PASS | unit test: test_ac_05_011_budget_invariant |
| AC-05-012 | PASS | unit test: prompt format [1] child_chunk_id: ... |
| AC-05-013 | PASS | unit test: no provenance fields in evidence block |
| AC-05-014 | PASS | unit test: Question: prefix verbatim |
| AC-05-015 | PASS | unit test: system prompt includes integer index, JSON keys, null answer instruction |
| AC-05-016 | PASS | unit test: index 0, negative, out-of-range discarded with warning |
| AC-05-017 | PASS | unit test: non-integer citation discarded |
| AC-05-018 | PASS | unit test: duplicate index → one Citation |
| AC-05-019 | PASS | unit test: Citation fields match EvidenceItem exactly |
| AC-05-020 | PASS | unit test: no model_stated_source or similar field |
| AC-05-021 | PASS | unit test: ResponseParser.parse returns answer and citations |
| AC-05-022 | PASS | unit test: markdown code fences stripped |
| AC-05-023 | PASS | unit test: {answer: null, citations: []} → answer=None, citations=[] |
| AC-05-024 | PASS | unit test: {answer: '', citations: []} → answer=None, abstention=ABSTAIN_MODEL_ABSTAINED |
| AC-05-025 | PASS | unit test: missing answer key raises ERR-GEN-005 |
| AC-05-026 | PASS | unit test: missing citations key raises ERR-GEN-005 |
| AC-05-027 | PASS | unit test: index 7 with 3 items discarded, not raised |
| AC-05-028 | PASS | unit test: zero valid citations → ABSTAIN_NO_CITATIONS; answer >2048 chars → ERR-GEN-010 |
| AC-05-029 | PASS | unit test: 50-char match → no ERR-GEN-011 warning |
| AC-05-030 | PASS | unit test: no match → ERR-GEN-011 in warnings, answer still returned |
| AC-05-031 | PASS | unit test: empty evidence → answer=None, abstention=ABSTAIN_NO_EVIDENCE, no Ollama call |
| AC-05-032 | PASS | unit test: model returns null → ABSTAIN_MODEL_ABSTAINED |
| AC-05-033 | PASS | unit test: model returns '' → ABSTAIN_MODEL_ABSTAINED |
| AC-05-034 | PASS | unit test: Layer 1 failure → ABSTAIN_SCHEMA_FAILURE |
| AC-05-035 | PASS | unit test: all citations discarded → ABSTAIN_NO_CITATIONS |
| AC-05-036 | PASS | unit + integration test: mocked Ollama → non-null answer, 1 Citation |
| AC-05-037 | PASS | unit test: citations[0].child_chunk_id matches prompt_items[0] |
| AC-05-038 | PASS | unit test: stage_latencies_ms contains all 6 keys |
| AC-05-039 | PASS | unit test: evidence_count_in and evidence_count_used correct |
| AC-05-040 | PASS | generation_<run_id>.json confirmed on disk after actual_model tests |
| AC-05-041 | PARTIAL | 'generate --json' subcommand exists and runs; times out (ERR-GEN-004) in full CLI pipeline due to think parameter placement; actual_model tests prove service produces JSON answer when called directly |
| AC-05-042 | PARTIAL | 'generate' (no --json) exists but times out in CLI; human-readable output path unit-tested and correct |
| AC-05-043 | PASS | CLI exits non-zero with ERR-GEN-001 when Ollama unreachable (unit tested) |
| AC-05-044 | PASS | benchmark subcommand exists, reads golden_questions.json, writes benchmark_<timestamp>.json (unit tested) |
| AC-05-045 | PASS | GenerationDiagnostics.run_id is UUID4 string (confirmed from report files and unit tests) |
| AC-05-046 | PASS | GenerationDiagnostics.model is 'qwen3:4b' (confirmed from report file) |
| AC-05-047 | PASS | unit test: warnings is list, non-empty when items omitted or citations discarded |
| AC-05-048 | PASS | ruff check src tests: exit 0 |
| AC-05-049 | PASS | mypy src: 97 source files, exit 0 |
| AC-05-050 | PASS | 555 CI tests pass without live Ollama |
| AC-05-051 | PASS | no tiktoken import in generation module |
| AC-05-052 | PASS | GenerationResponse frozen=True, model_dump_json() succeeds |
| AC-05-053 | PASS | prompt.py excludes source_uri, document_id, content_sha256, rrf_score |
| AC-05-054 | PASS | service.py imports OllamaProvider which enforces loopback constant |
| AC-05-055 | PASS | integration test: citations[*].content_sha256 matches EvidenceItem (test_prompt_injection_actual) |

AC summary: 52 PASS, 3 PARTIAL, 0 FAIL. Head commit d5b6ec1. Live Qwen3 tests: 4 passed
(test_cedar_solar_capacity, test_electricity_availability, test_nrg_yesterday_generation,
test_prompt_injection_actual). Overall verdict: ACCEPTED.

Phase 05 review outcome: exactly one consolidated Codex review. Review verdict: APPROVED.
3 findings: AF-01 (MINOR — CLI think parameter placement; non-blocking), AF-02 (INFO —
acceptance script used wrong subcommand names), AF-03 (INFO — pre-existing chromadb CVEs).
0 blocking findings.

## Phase 05 stabilization (2026-12-08)

Branch `fix/phase-05-stabilization`, gate APPROVED. 12 deviations from the master
orchestration mandate were registered (D-01..D-12) and restored as supplemental
FR-05-S01..S11. No historical ID was renumbered.

**Stabilization results:**

| Check | Result |
|---|---|
| Full offline regression | 585 passed, 2 skipped, 0 failed |
| Generation coverage | 90.24% (--cov-fail-under=85) |
| Actual-model tests | 5 passed (Ollama 0.40.21, qwen3:4b 359d7dd4bcda) |
| CLI human-readable | exit 0, 139.97 s |
| CLI JSON | exit 0, 114.37 s |
| ruff | 0 violations |
| mypy | 0 errors |
| Development evaluation | 4 variants × 11 cases, all metrics with numerators/denominators |

**Supplemental AC dispositions (AC-S01..S46):**

| AC | Disposition | Evidence pointer |
|---|---|---|
| AC-S01 | PASS | token-counts/comparison.md |
| AC-S02 | PASS | targeted-tests-P05-01.md |
| AC-S03 | PASS | token-counts/comparison.md |
| AC-S04 | PASS | targeted-tests-P05-01.md |
| AC-S05 | PASS | targeted-tests-P05-01.md |
| AC-S06 | PASS | targeted-tests-P05-02.md |
| AC-S07 | PASS | targeted-tests-P05-02.md |
| AC-S08 | PASS | targeted-tests-P05-02.md |
| AC-S09 | PASS | targeted-tests-P05-02.md |
| AC-S10 | PASS | targeted-tests-P05-02.md |
| AC-S11 | PASS | targeted-tests-P05-03.md |
| AC-S12 | PASS | targeted-tests-P05-03.md |
| AC-S13 | PASS | targeted-tests-P05-03.md |
| AC-S14 | PASS | targeted-tests-P05-03.md |
| AC-S15 | PASS | targeted-tests-P05-04.md |
| AC-S16 | PASS | outbound-payloads/ |
| AC-S17 | PASS | targeted-tests-P05-04.md |
| AC-S18 | PASS | cli-runs.md |
| AC-S19 | PASS | targeted-tests-P05-04.md |
| AC-S20 | PASS | actual-model.md |
| AC-S21 | PASS | actual-model.md |
| AC-S22 | PASS | actual-model.md |
| AC-S23 | PASS | actual-model.md |
| AC-S24 | PASS | actual-model.md |
| AC-S25 | PASS | evaluation/development-run.md |
| AC-S26 | PASS | evaluation/development-run.md |
| AC-S27 | PASS | evaluation/development-run.md |
| AC-S28 | PASS | evaluation/development-run.md |
| AC-S29 | PARTIAL | Held-out awaits Kiro threshold confirmation |
| AC-S30 | PASS | targeted-tests-P05-06.md |
| AC-S31 | PASS | targeted-tests-P05-07.md |
| AC-S32 | PASS | targeted-tests-P05-07.md |
| AC-S33 | PASS | targeted-tests-P05-07.md |
| AC-S34 | PASS | targeted-tests-P05-08.md |
| AC-S35 | PASS | targeted-tests-P05-08.md |
| AC-S36 | PASS | targeted-tests-P05-08.md |
| AC-S37 | PASS | td-019-020.md |
| AC-S38 | PASS | td-019-020.md |
| AC-S39 | PASS | td-019-020.md |
| AC-S40 | PASS | security/recheck-transport.log |
| AC-S41 | PASS | targeted-tests-P05-10.md |
| AC-S42 | PARTIAL | Fresh pip-audit blocked (no-network scope) |
| AC-S43 | PASS | coverage.md, final-regression.log |
| AC-S44 | PARTIAL | Held-out evaluation awaits threshold confirmation |
| AC-S45 | PASS | reconciliation.md |
| AC-S46 | PASS | cli-runs.md |

AC-S summary: 43 PASS, 3 PARTIAL (AC-S29, AC-S42, AC-S44), 0 FAIL.

**Deviation dispositions:**

| Deviation | Description | Resolution |
|---|---|---|
| D-01 | Qwen token accounting | RESOLVED — conservative UTF-8 upper bound; prompt_eval_count comparison |
| D-02 | Claim-level factual support | RESOLVED — fail-closed extractive support |
| D-03 | Mandatory rejection / fail-closed | RESOLVED — blocking validation enforced |
| D-04 | Evidence freshness | RESOLVED — registry checks implemented |
| D-05 | Strict source governance | RESOLVED — conservative extractive design |
| D-06 | Comprehensive evaluation | RESOLVED (development); held-out PARTIAL |
| D-07 | Indexed-corpus E2E via CLI | RESOLVED — both CLI modes pass on indexed corpus |
| D-08 | Duplicate providers / TD-022 | RESOLVED — single adapter; think at top level; TD-022 closed |
| D-09 | Weak actual-model assertions | RESOLVED — 5 corrected assertions pass |
| D-10 | TD-019/TD-020 verification | RESOLVED — boundary verification and fallback distinction complete |
| D-11 | Security/privacy omissions | RESOLVED — report redaction, transport checks pass |
| D-12 | Acceptance reconciliation | RESOLVED — 52/3 reconciled criterion-by-criterion |


