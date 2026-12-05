---
phase: "02"
name: "document-ingestion"
requirement_ids: ["FR-02"]
acceptance_ids: ["FR-02-AC1"]
status: "refined"
skills:
  - document-ingestion
  - data-validation
  - data-provenance
  - automated-testing
  - acceptance-verification
  - automated-code-review
  - security-engineering
  - python-engineering
---

# Requirements: document-ingestion

## Objective

Build a modular, secure, deterministic, CPU-efficient document ingestion subsystem that
converts supported local documents into normalized, versioned, provenance-aware artifacts.
The subsystem provides a stable output contract for Phase 03 (embedding and indexing).

## Scope

**In scope:** discovery, manifest validation, file validation, PDF/DOCX/MD/TXT extraction,
text normalization, metadata enrichment, identity/hashing, duplicate detection, versioning,
SQLite registry, artifact persistence, dry-run, CLI, structured logging, ingestion reports,
failure recovery, batch ingestion, automated tests.

**Explicitly excluded:** chunking, embedding, vector indexing, BM25, hybrid retrieval,
reranking, LLM calls, agentic RAG, knowledge graph, DuckDB analytics, forecasting,
FastAPI/Streamlit, web crawling, remote URL ingestion, OCR, Phase 03+ functionality.

## Dataset v2.0 — eligible documents

Determined by actual `data/metadata/manifest.json` inspection.

### Ingestible as unstructured documents

| document_id | path | source_type | format |
|-------------|------|-------------|--------|
| NRG01 | data/raw/public/company_overview.md | public_summary | .md |
| NRG02 | data/raw/public/company_brands.md | public_summary | .md |
| NRG03 | data/raw/public/corporate_developments.md | public_summary | .md |
| SOL | data/raw/synthetic/solar_plant_annual_report_2025.pdf | synthetic | .pdf |
| WND | data/raw/synthetic/wind_plant_annual_report_2025.pdf | synthetic | .pdf |
| GAS | data/raw/synthetic/natural_gas_plant_report.pdf | synthetic | .pdf |
| SAFE | data/raw/synthetic/energy_safety_policy.pdf | synthetic | .pdf |
| INC01 | data/raw/synthetic/inc01.pdf | synthetic | .pdf |
| INC02 | data/raw/synthetic/inc02.pdf | synthetic | .pdf |
| SOP | data/raw/synthetic/plant_operating_procedures.docx | synthetic | .docx |
| GLOSS | data/raw/reference/energy_glossary.md | reference | .md |
| CA_DATA_DICTIONARY | data/raw/external/canada_electricity/DATA_DICTIONARY.md | external_market | .md |
| CA_README | data/raw/external/canada_electricity/README.md | external_market | .md |
| CA_SOURCE_NOTICES | data/raw/external/canada_electricity/SOURCE_NOTICES.md | external_market | .md |

### Deferred to structured-data pipeline (not unstructured documents)

| document_id | path | reason |
|-------------|------|--------|
| GEN | data/raw/synthetic/monthly_generation.csv | structured CSV |
| MAINT | data/raw/synthetic/equipment_maintenance_logs.csv | structured CSV |
| CA_AVAILABILITY_PANEL | …/availability_panel.csv | structured CSV |
| CA_BACKTEST_METRICS | …/backtest_metrics.csv | structured CSV |
| CA_COLUMN_DESCRIPTIONS | …/column_descriptions.csv | structured CSV |
| CA_CROSS_TABLE_GENERATION_CHECKS | …/cross_table_generation_checks.csv | structured CSV |
| CA_FLOWS_MONTHLY | …/flows_monthly.csv | structured CSV |
| CA_GENERATION_MONTHLY | …/generation_monthly.csv | structured CSV |
| CA_SEASONAL_NAIVE_BACKTEST | …/seasonal_naive_backtest.csv | structured CSV |
| CA_RELEASE_CHECKS | …/RELEASE_CHECKS.json | control-plane metadata |
| CA_DATA_QUALITY | …/data_quality.json | control-plane metadata |
| CA_PROVENANCE | …/provenance.json | control-plane metadata |

### Excluded from corpus — never ingest

- `data/evaluation/golden_questions.json`
- `data/evaluation/canada_questions.json`
- `data/metadata/manifest.json`
- `data/metadata/package_provenance.json`

## User stories

| ID | Story |
|----|-------|
| US-02-01 | As a developer I want to ingest all eligible dataset documents so they are normalized and stored with provenance. |
| US-02-02 | As a developer I want incremental re-ingestion to skip unchanged documents. |
| US-02-03 | As a developer I want ingestion failures isolated so one bad document does not block others. |
| US-02-04 | As a developer I want a dry-run mode to validate inputs without side effects. |
| US-02-05 | As a developer I want a CLI to discover, validate, ingest and inspect documents. |
| US-02-06 | As a developer I want structured ingestion reports for debugging and audit. |

## Functional requirements

### FR-02-001 — Document discovery
Discover documents under allowlisted source roots (`data/raw/public/`, `data/raw/synthetic/`,
`data/raw/reference/`, `data/raw/external/canada_electricity/`). Support manifest-driven
and directory-scan modes. Reject paths resolving outside approved roots. Exclude
`data/evaluation/`, `data/metadata/`, hidden directories and generated output.

### FR-02-002 — Manifest validation
Validate required fields (`document_id`, `path`, `source_type`, `sha256`), unique IDs,
relative paths, allowed source types, and file existence. Report malformed, duplicate or
missing entries. Never invent provenance.

### FR-02-003 — File validation
Validate extension (`.pdf`, `.docx`, `.md`, `.txt`), file existence, readability, size
≤ 25 MB, and content signature for PDFs (`%PDF-`). Reject unsupported, corrupt, oversized,
or zero-byte files.

### FR-02-004 — PDF loader
Extract text via PyMuPDF (CPU). Preserve 1-based page references. Report encrypted
(`PDF_ENCRYPTED`), image-only (`PDF_NO_TEXT`), and malformed PDFs explicitly. Max 500 pages
per document. No OCR.

### FR-02-005 — DOCX loader
Extract paragraphs, headings and table cell text using python-docx. Preserve section order.
Reject expansion > 100 MB uncompressed. No macros, external links, or embedded objects.

### FR-02-006 — Markdown loader
Extract text deterministically; preserve headings, section boundaries and meaningful content.
No HTML rendering or script execution.

### FR-02-007 — TXT loader
Support UTF-8 and UTF-8-BOM. Raise `INVALID_ENCODING` on undecodable content; do not
silently discard.

### FR-02-008 — Text normalization
Normalize to NFC Unicode and `\n` line endings. Remove C0 control characters (except `\n`,
`\r`, `\t`). Preserve meaningful content; never paraphrase or change factual content.

### FR-02-009 — Metadata enrichment
Attach: `source_id`, `source_type`, `title` (filename stem if not in manifest), `file_format`,
`file_size_bytes`, `content_sha256`, `ingested_at` (UTC ISO-8601), `parser_name`,
`parser_version`, `ingestion_run_id`, `is_synthetic`, `verification_status`,
`source_url` (null if absent), `license` (null if absent). Mark fields as `None` when
genuinely unknown; never fabricate.

### FR-02-010 — Document identity
Derive `document_id` from manifest `document_id` when available, else from
`sha256(source_type + ":" + relative_path)[:16]`. `version_id` =
`sha256(document_id + ":" + content_sha256 + ":" + parser_version)[:16]`.

### FR-02-011 — Integrity verification
Compute SHA-256 of file bytes; compare to manifest `sha256` when present. Reject on mismatch
(`CHECKSUM_MISMATCH`). Record hash in every artifact.

### FR-02-012 — Duplicate detection
If same `document_id` and `content_sha256` and `parser_version` already exist: skip, return
status `unchanged`. If same content under different source IDs: preserve distinct provenance.

### FR-02-013 — Incremental ingestion
Classify each input: `new` | `unchanged` | `modified` | `skipped` | `failed`.
Reprocess only on content change, parser version bump, or config fingerprint change.

### FR-02-014 — Version management
On valid modification: create new immutable version record; keep all prior successful
versions. A failed update must not replace the latest successful version.

### FR-02-015 — SQLite document registry
Tables: `documents`, `document_versions`, `ingestion_runs`, `ingestion_events`.
Parameterized SQL, explicit transactions, schema versioning (`user_version` pragma),
foreign keys enabled. Bounded busy-timeout. See design.md for schema.

### FR-02-016 — Processed artifact persistence
Persist as `data/processed/documents/<document_id>/<version_id>.json`. Validate Pydantic
schema before write. Atomic rename (`tmp → final`). Reconcile registry ↔ artifact on start-up.

### FR-02-017 — Batch ingestion
Sequential by default (`max_workers = 1`). Isolate document-level failures. Return accurate
counts: `success`, `unchanged`, `skipped`, `failed`.

### FR-02-018 — Dry-run mode
Discover, classify and validate without writing registry records or artifacts. Report
planned actions. Never modify source documents.

### FR-02-019 — CLI
Entry point `python -m nrg_nexus.ingestion.cli`. Commands:
`discover`, `validate`, `ingest-one`, `ingest-dataset`, `dry-run`, `list-documents`,
`show-report`. Documented arguments; exit 0 on success, non-zero on any failure.

### FR-02-020 — Observability
Structured log events (JSON-line) per ingestion event: `run_id`, `source_id`,
`document_id`, `status`, `duration_ms`, `error_code`. Never log document content or
sensitive paths.

### FR-02-021 — Failure recovery
On parser failure, DB error, or write failure: mark document `failed`, roll back
transaction, leave prior successful version intact. On interrupted run: reconcile
registry ↔ artifact on next start-up.

### FR-02-022 — Source isolation
Preserve `source_type` throughout. Reject any path under `data/evaluation/` or
`data/metadata/`. Reject CSV files from unstructured pipeline.

### FR-02-023 — Output contract
Publish `NormalizedDocument` Pydantic model v1 as Phase 03 input contract.
Artifact schema version pinned to `"1.0"`. Do not implement Phase 03 consumers.

## Non-functional requirements

| ID | Requirement |
|----|------------|
| NFR-02-001 | CPU-only; no GPU, no LLM, no embedding, no paid APIs |
| NFR-02-002 | Idempotent, transactional, recoverable |
| NFR-02-003 | Typed interfaces, Pydantic models, mypy strict |
| NFR-02-004 | Allowlisted paths, safe resolution, bounded parsers, no network |
| NFR-02-005 | Every artifact traceable to source, version, hash, provenance |
| NFR-02-006 | Measure actual local ingestion throughput; no fabricated metrics |
| NFR-02-007 | Tests use temp dirs and generated fixtures; no private data in CI |
| NFR-02-008 | Phase 01 behavior preserved; no breaking changes to existing interfaces |

## Security requirements

- Path traversal prevention: `Path.resolve()` containment against allowed roots.
- Symlink/junction rejection unless `follow_symlinks=True` (default: False).
- Absolute-path rejection in manifest `path` fields.
- File signature validation: PDFs must start with `%PDF-`.
- Size limits: 25 MB per file; 500 PDF pages; 2 M extracted characters; 100 MB DOCX uncompressed.
- No macro execution, no external link following, no arbitrary ZIP path extraction.
- Evaluation-data exclusion: hard-coded exclusion of `data/evaluation/` and `data/metadata/`.
- SQL injection prevention: parameterized queries only; no f-string SQL construction.
- Document content treated as untrusted: not interpretable as agent instructions.
- No sensitive paths in user-facing error messages.

## Acceptance criteria (FR-02-AC1)

`python -m pytest tests/ -q` exits 0 with ≥ 85% line coverage on `nrg_nexus.ingestion`.

| AC ID | Description | Test location |
|-------|-------------|--------------|
| AC-02-001 | Valid PDF/DOCX/MD/TXT produce schema-valid NormalizedDocument | tests/unit/ingestion/, tests/integration/ |
| AC-02-002 | Known fixture text survives extraction/normalization | tests/unit/ingestion/ |
| AC-02-003 | PDF page refs and DOCX section refs preserved | tests/unit/ingestion/ |
| AC-02-004 | Valid manifest accepted; malformed/duplicate/mismatch rejected | tests/unit/ingestion/test_manifest.py |
| AC-02-005 | Repeated unchanged ingestion retains same doc_id and version | tests/integration/ |
| AC-02-006 | Repeated ingestion does not create redundant version records | tests/integration/ |
| AC-02-007 | Modified document creates exactly one new version | tests/integration/ |
| AC-02-008 | Corrupt document in batch does not block valid documents | tests/integration/ |
| AC-02-009 | Registry versions reference valid artifacts; interrupted writes recoverable | tests/integration/ |
| AC-02-010 | Dry-run does not modify registry or artifacts | tests/integration/ |
| AC-02-011 | Traversal, absolute-path, symlink attempts blocked | tests/security/ingestion/ |
| AC-02-012 | Oversized/page-limit files fail safely | tests/security/ingestion/ |
| AC-02-013 | Encrypted/corrupt/empty-text files get documented outcomes | tests/unit/ingestion/ |
| AC-02-014 | source_type preserved throughout pipeline | tests/unit/ingestion/, tests/integration/ |
| AC-02-015 | CSV files not ingested as unstructured documents | tests/security/ingestion/ |
| AC-02-016 | Evaluation-data paths rejected | tests/security/ingestion/ |
| AC-02-017 | Ingestion report has accurate counts and structured errors | tests/integration/ |
| AC-02-018 | CLI commands exit 0/non-zero appropriately | tests/integration/ |
| AC-02-019 | No GPU/LLM/Ollama dependency; runs CPU-only | tests/unit/ingestion/ |
| AC-02-020 | All Phase 01 tests still pass | tests/ |
| AC-02-021 | ≥ 85% line coverage on nrg_nexus.ingestion | coverage report |
| AC-02-022 | Local ingestion of eligible dataset documents; no duplicates on repeat | local run |
| AC-02-023 | Kiro→Codex delegation; one review; auto acceptance verification | handoff + report |
| AC-02-024 | No Phase 03+ functionality introduced | code review |

## Dependencies

- Phase 01 merged to `origin/main` ✅ (commit `5513bc2`)
- PyMuPDF (`pymupdf`) — already in `requirements.txt`
- python-docx — already in `requirements.txt`
- pydantic ≥ 2.0 — already installed
- stdlib only for Markdown, TXT, SQLite, hashing, logging

## Explicitly excluded from Phase 02

No chunking, embedding, vector storage, BM25, hybrid retrieval, reranking, LLM generation,
agentic RAG, knowledge graph, DuckDB analytics, forecasting, FastAPI, Streamlit, web
crawling, remote ingestion, OCR, or any Phase 03+ feature.
