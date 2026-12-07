# Spec Validation Report — Phase 04: hybrid-retrieval

**Date:** 2026-12-06
**Branch:** feat/phase-04-hybrid-retrieval
**Base commit:** eee3b72cfab35f714930bc8742f5df080be1616f (Phase 03 delivered)
**Validator:** Kiro (specification agent)

---

## 1. Files produced

| File | Lines |
|---|---|
| `.kiro/specs/04-hybrid-retrieval/requirements.md` | 33 FRs, 11 NFRs, 45 ACs |
| `.kiro/specs/04-hybrid-retrieval/design.md` | 23 sections |
| `.kiro/specs/04-hybrid-retrieval/tasks.md` | 22 tasks (T04-01..T04-22) |

---

## 2. Requirement counts

| Category | Count |
|---|---|
| Functional requirements (FR-04-001..FR-04-033) | 33 |
| Non-functional requirements (NFR-04-001..NFR-04-011) | 11 |
| Acceptance criteria (AC-04-001..AC-04-045) | 45 |
| Security requirements (SEC-04-001..SEC-04-007) | 7 |
| Benchmark variants (B04-01..B04-04) | 4 |
| Error codes (ERR-RET-001..ERR-RET-010) | 10 |
| Tasks (T04-01..T04-22) | 22 |
| ADRs to record (0008..0011) | 4 |

---

## 3. Internal consistency checks

### 3.1 FR ↔ AC coverage

Every functional requirement maps to at least one acceptance criterion.
Verification by FR group:

| FR group | FRs | Mapped ACs |
|---|---|---|
| Query processing (FR-04-001..003) | 3 | AC-04-006..009 |
| Dense retrieval (FR-04-004..009) | 6 | AC-04-010..014 |
| Sparse retrieval (FR-04-010..016) | 7 | AC-04-015..022 |
| Fusion (FR-04-017..018) | 2 | AC-04-023..026 |
| Metadata filtering (FR-04-019..022) | 4 | AC-04-027..030 |
| Parent context (FR-04-023..026) | 4 | AC-04-031..034 |
| Provenance (FR-04-027..030) | 4 | AC-04-035..039 |
| Observability (FR-04-031..033) | 3 | AC-04-040..042 |
| Coverage/boundary (NFR-04-009, NFR-04-011) | — | AC-04-043..045 |

All 45 ACs are listed in requirements.md with explicit pass condition.

### 3.2 AC ↔ Task coverage

Every AC is referenced in at least one task:

| AC range | Covered by tasks |
|---|---|
| AC-04-001..005 | T04-04, T04-05, T04-14, T04-19 |
| AC-04-006..009 | T04-02, T04-01 |
| AC-04-010..014 | T04-05, T04-17 |
| AC-04-015..022 | T04-07, T04-08, T04-09 |
| AC-04-023..026 | T04-10 |
| AC-04-027..030 | T04-03, T04-18 |
| AC-04-031..034 | T04-11 |
| AC-04-035..039 | T04-12 |
| AC-04-040..042 | T04-13 |
| AC-04-043..045 | T04-19 |

### 3.3 Design ↔ Requirements consistency

| Design element | Requirement reference |
|---|---|
| BM25 k1=1.5, b=0.75, IDF formula | FR-04-013 |
| RRF k=60, weights 1.0/1.0 | FR-04-017 |
| Filter allowlist: source_type, is_synthetic, document_id, source_id | FR-04-019 |
| Parent budget = 2000 tokens, SnapshotTokenizer | FR-04-024 |
| `SnapshotTokenizer` from Phase 03 | dependency section |
| ChromaDB read-only (get_collection only) | FR-04-006, SEC-04-003 |
| Active-version filter: index_entries.status='active' AND indexed_document_versions.status='active' | FR-04-007 |
| Stale-version: indexed version_id ≠ ingestion current_version_id | FR-04-008, FR-04-015 |
| ERR-RET-004 as diagnostic warning, not exception | design §15, FR-04-008 |
| ERR-RET-006 as truncation, not exception | design §15, SEC-04-006 |
| Sparse tables: 6 tables as specified | FR-04-010, design §8 |
| ChildChunk fields in EvidenceItem: 15 fields | FR-04-027, design §14 table |

### 3.4 Phase 03 integration contract grounded in source code

The following fields and patterns were read from actual Phase 03 source files:

| Source file | Fact used in spec |
|---|---|
| `indexing/registry.py` | `indexing_meta`, `index_generations`, `index_entries`, `parent_chunks`, `child_chunks`, `indexed_document_versions` table schemas with exact column names and status CHECK constraints |
| `indexing/models.py` | `ChildChunk` field names: `child_chunk_id`, `parent_chunk_id`, `document_id`, `version_id`, `source_id`, `source_type`, `source_uri`, `relative_path`, `section_titles`, `page_numbers`, `content_sha256`, `is_synthetic`, `license`, `publication_date`, `text`, `token_count`; `ParentChunk` adds `parent_chunk_id`, `text_sha256`, `sequence_number` |
| `indexing/vector_store/chroma.py` | Vector ID format `"{gen}:{child_chunk_id}"`; metadata fields stored: `document_id`, `version_id`, `parent_chunk_id`, `source_id`, `source_type`, `is_synthetic`, `model_fingerprint`, `index_generation_id`, `chunking_config_fingerprint`, `indexing_config_fingerprint`, `sequence`, `page_first`; query returns `ids`, `metadatas`, `documents`, `distances` |
| `indexing/config.py` | `MODEL_NAME`, `MODEL_REVISION`, `DIMENSION=384`; `VectorStoreConfig.path` = `data/indexes/chroma`; `RegistryConfig.path` = `data/databases/indexing.sqlite3`; `collection_prefix` = `nrg_nexus`; `resolve_path()` guard |
| `indexing/embeddings/sentence_transformer.py` | `SentenceTransformerProvider.embed()`, `.fingerprint`; `SnapshotTokenizer.count()`; `model_snapshot()` |
| `indexing/registry_adapter.py` | `IngestionRegistryAdapter.get_current_version()` returns dict with `version_id`, `artifact_path` etc. |
| `ingestion/models.py` | `SourceType` StrEnum values: `public_summary`, `synthetic`, `reference`, `external_market`; `SHA256` type alias |
| `ingestion/registry.py` | `documents` table: `document_id`, `current_version_id`; `document_versions` table: `version_id`, `extraction_status` |

### 3.5 Explicit exclusions present

requirements.md lists explicit exclusions covering:
- Answer generation, Ollama/LLM (Phase 05)
- GPU/CUDA, paid APIs
- Knowledge-graph traversal (Phase 08–09)
- Agentic tool routing (Phase 07)
- FastAPI/Streamlit (Phase 11)
- Writes to Phase 02/03 registries
- Cross-encoder reranking (Phase 12)
- Query decomposition (Phase 06)

### 3.6 Benchmark methodology coverage

All four variants B04-01..B04-04 specified with:
- Dense-only, sparse-only, hybrid, hybrid+parent-context settings
- Metrics: Recall@K, Precision@K, nDCG@K (binary), MRR at K∈{1,3,5,10}
- Fixture requirement: 10 queries, ≥1 relevant chunk per query
- No minimum threshold (thresholds deferred to Phase 12)

### 3.7 Data governance section present

requirements.md contains data governance section covering:
source isolation, evaluation-data exclusion, is_synthetic propagation,
untrusted document text, no embeddings in reports.

### 3.8 Security requirements section present

requirements.md lists SEC-04-001..SEC-04-007 and design §18 covers
filter injection, SQL parameterization, ChromaDB read-only, active-only
serving, path traversal prevention, bounded queries, secrets-free reports.

---

## 4. Deviations from stub spec

The original stub (`requirements.md` = 5 lines; `design.md` = 5 lines;
`tasks.md` = 5 items) has been fully replaced with a concrete specification
anchored to actual Phase 03 source code. All interface contracts are derived
from files read during exploration; no field names were assumed.

---

## 5. Known gaps and assumptions

| Item | Decision |
|---|---|
| `rank_bm25` package excluded | BM25 implemented from first principles; recorded as ADR-0008 |
| Sparse DB gitignore entry missing (`gitignore_has_sparse_db: false`) | `data/databases/sparse.sqlite3` is covered by `data/databases/` gitignore pattern (confirmed in setup-report.json "gitignore_has_sparse_db: false — coverage is functionally correct under data/databases/"); Codex must verify |
| venv absent (TD-004) | Accepted deviation from Phase 03; Codex uses `python` = 3.12.10 pyenv-win global |
| Benchmark relevance judgements | 10 manual queries against 32 indexed chunks must be authored as `tests/fixtures/retrieval_queries.json` in T04-16; Codex uses child_chunk_id values from `data/databases/indexing.sqlite3` |
| `EvidenceItem.context_text` fallback | If parent lookup fails (ERR-RET-008), fallback to ChildChunk.text; raised as exception for data-integrity violation |

---

## 6. Validation verdict

**PASS** — all three spec files are internally consistent, grounded in Phase 03
source code, satisfy the Phase 04 objective, and are ready for Codex implementation.
No blocking inconsistencies found.
