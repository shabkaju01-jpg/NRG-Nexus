# Traceability

Phase-level summary plus requirement-level rows for each delivered phase.
Status reflects evidence recorded in `docs/handoffs/phase-NN.md` and the
Codex report under `.state/NN/codex-to-kiro.json` (preserved, never rewritten).

| Phase | Acceptance | Planned test | Status |
|---|---|---|---|
| FR-01 | FR-01-AC1 | tests/test_phase_01.py | implemented |
| FR-02 | FR-02-AC1 | tests/test_phase_02.py | implemented |
| FR-03 | FR-03-AC1 | tests/test_phase_03.py | implemented |
| FR-04 | FR-04-AC1 | tests/test_phase_04.py | planned |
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
