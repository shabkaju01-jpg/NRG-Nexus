---
phase: "02"
name: "document-ingestion"
status: "refined"
dependencies: ["01"]
---

# Design: document-ingestion

## Component architecture

```
Local Dataset (data/raw/)
        │
        ▼
┌─────────────────┐
│  Discovery      │  FR-02-001  discovery.py
│  (allowlisted   │
│   roots, mani-  │
│   fest-driven)  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Manifest        │  FR-02-002  manifest.py
│ Validation      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ File Security   │  FR-02-003  validators.py
│ Validation      │  FR-02-011  hashing.py
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Loader Factory  │  FR-02-004–007  loaders/
│  ├─ PDFLoader   │
│  ├─ DOCXLoader  │
│  ├─ MDLoader    │
│  └─ TXTLoader   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Text            │  FR-02-008  normalization.py
│ Normalization   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Metadata +      │  FR-02-009  metadata.py
│ Provenance      │  FR-02-010  (identity in models.py)
│ Enrichment      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Duplicate +     │  FR-02-012  deduplication.py
│ Version Mgmt    │  FR-02-013  (incremental in service.py)
│                 │  FR-02-014  versioning.py
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Artifact Write  │  FR-02-016  persistence.py
│ + Registry      │  FR-02-015  registry.py
│ Update          │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Ingestion       │  FR-02-020  reporting.py
│ Report          │
└─────────────────┘
```

**Orchestration:** `service.py` — `IngestionService` owns the per-document pipeline.
**CLI:** `cli.py` — thin shell over `IngestionService`.

## Package structure

```
src/nrg_nexus/
├── __init__.py          (existing — __version__ = "0.1.0")
└── ingestion/
    ├── __init__.py
    ├── models.py         NormalizedDocument, ContentSegment, IngestionReport, error enums
    ├── config.py         IngestionConfig (Pydantic, with defaults)
    ├── exceptions.py     IngestionError hierarchy
    ├── discovery.py      DocumentDiscovery
    ├── manifest.py       ManifestValidator
    ├── validators.py     FileValidator (path, size, signature)
    ├── hashing.py        sha256_file(), sha256_text()
    ├── normalization.py  TextNormalizer
    ├── metadata.py       MetadataEnricher
    ├── deduplication.py  DuplicateChecker
    ├── versioning.py     VersionManager
    ├── persistence.py    ArtifactStore (atomic write, reconcile)
    ├── registry.py       DocumentRegistry (SQLite)
    ├── service.py        IngestionService (orchestrates pipeline)
    ├── reporting.py      IngestionReporter
    ├── cli.py            CLI entry point
    └── loaders/
        ├── __init__.py
        ├── base.py       LoaderBase (ABC), LoadResult
        ├── factory.py    LoaderFactory
        ├── pdf.py        PDFLoader (PyMuPDF)
        ├── docx.py       DOCXLoader (python-docx)
        ├── markdown.py   MarkdownLoader
        └── text.py       TXTLoader

tests/
├── unit/
│   └── ingestion/
│       ├── test_models.py
│       ├── test_config.py
│       ├── test_discovery.py
│       ├── test_manifest.py
│       ├── test_validators.py
│       ├── test_hashing.py
│       ├── test_normalization.py
│       ├── test_metadata.py
│       ├── test_deduplication.py
│       ├── test_versioning.py
│       ├── test_persistence.py
│       ├── test_registry.py
│       ├── test_reporting.py
│       └── loaders/
│           ├── test_pdf.py
│           ├── test_docx.py
│           ├── test_markdown.py
│           └── test_text.py
├── integration/
│   └── ingestion/
│       ├── test_single_document.py
│       ├── test_batch.py
│       ├── test_incremental.py
│       ├── test_versioning.py
│       ├── test_dry_run.py
│       ├── test_cli.py
│       └── test_registry_persistence.py
├── security/
│   └── ingestion/
│       ├── test_path_security.py
│       ├── test_resource_limits.py
│       └── test_data_exclusion.py
├── fixtures/
│   ├── make_fixtures.py   (generates synthetic CI fixtures)
│   ├── minimal.pdf
│   ├── minimal.docx
│   ├── minimal.md
│   └── minimal.txt
└── test_phase_01.py       (existing — must keep passing)
```

## Data models (`models.py`)

### ContentSegment

```python
class SegmentType(str, Enum):
    PARAGRAPH = "paragraph"
    HEADING = "heading"
    TABLE_CELL = "table_cell"
    PAGE_BREAK = "page_break"

class ContentSegment(BaseModel):
    segment_id: str                     # uuid4 string
    segment_type: SegmentType
    sequence_number: int
    page_number: int | None = None      # 1-based; None for non-paged formats
    section_title: str | None = None
    text: str
```

### NormalizedDocument

```python
class SourceType(str, Enum):
    PUBLIC_SUMMARY = "public_summary"
    SYNTHETIC = "synthetic"
    REFERENCE = "reference"
    EXTERNAL_MARKET = "external_market"

class ExtractionStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"

class NormalizedDocument(BaseModel):
    model_config = ConfigDict(frozen=True)
    # Identity
    schema_version: Literal["1.0"] = "1.0"
    document_id: str
    source_id: str
    version_id: str
    version_number: int
    content_sha256: str                 # hex, 64 chars
    # Source metadata
    title: str
    source_type: SourceType
    source_uri: str | None
    relative_path: str
    file_format: str                    # ".pdf", ".docx", etc.
    file_size_bytes: int
    publication_date: str | None        # ISO-8601 date string or None
    source_version: str | None          # manifest version field or None
    license: str | None
    verification_status: str
    is_synthetic: bool
    # Processing metadata
    parser_name: str
    parser_version: str
    ingestion_config_fingerprint: str   # sha256[:8] of relevant config fields
    ingested_at: datetime               # UTC, timezone-aware
    ingestion_run_id: str
    extraction_status: ExtractionStatus
    warnings: list[str] = Field(default_factory=list)
    # Content
    normalized_text: str
    content_segments: list[ContentSegment] = Field(default_factory=list)
    text_length: int
    page_count: int | None = None
```

### IngestionError codes

```python
class IngestionErrorCode(str, Enum):
    SOURCE_NOT_ALLOWED      = "SOURCE_NOT_ALLOWED"
    FILE_NOT_FOUND          = "FILE_NOT_FOUND"
    PATH_OUTSIDE_ROOT       = "PATH_OUTSIDE_ROOT"
    UNSUPPORTED_FORMAT      = "UNSUPPORTED_FORMAT"
    INVALID_FILE_SIGNATURE  = "INVALID_FILE_SIGNATURE"
    FILE_TOO_LARGE          = "FILE_TOO_LARGE"
    CHECKSUM_MISMATCH       = "CHECKSUM_MISMATCH"
    INVALID_MANIFEST        = "INVALID_MANIFEST"
    INVALID_ENCODING        = "INVALID_ENCODING"
    PDF_ENCRYPTED           = "PDF_ENCRYPTED"
    PDF_NO_TEXT             = "PDF_NO_TEXT"
    PARSER_LIMIT_EXCEEDED   = "PARSER_LIMIT_EXCEEDED"
    PARSER_FAILURE          = "PARSER_FAILURE"
    DATABASE_FAILURE        = "DATABASE_FAILURE"
    ARTIFACT_WRITE_FAILURE  = "ARTIFACT_WRITE_FAILURE"
    ARTIFACT_INCONSISTENT   = "ARTIFACT_INCONSISTENT"
```

### IngestionReport

```python
class DocumentOutcome(BaseModel):
    source_id: str
    document_id: str | None
    status: str            # "new" | "unchanged" | "modified" | "skipped" | "failed"
    error_code: str | None
    duration_ms: float
    artifact_path: str | None

class IngestionReport(BaseModel):
    run_id: str
    started_at: datetime
    completed_at: datetime
    discovered_count: int
    processed_count: int
    unchanged_count: int
    modified_count: int
    skipped_count: int
    failed_count: int
    duration_ms: float
    outcomes: list[DocumentOutcome]
    registry_consistent: bool
```

## SQLite registry schema

```sql
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;
PRAGMA user_version = 1;   -- schema version

CREATE TABLE IF NOT EXISTS documents (
    document_id      TEXT PRIMARY KEY,
    source_id        TEXT NOT NULL,
    source_type      TEXT NOT NULL,
    relative_path    TEXT NOT NULL,
    current_version_id TEXT,
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_versions (
    version_id                  TEXT PRIMARY KEY,
    document_id                 TEXT NOT NULL REFERENCES documents(document_id),
    version_number              INTEGER NOT NULL,
    content_sha256              TEXT NOT NULL,
    parser_version              TEXT NOT NULL,
    ingestion_config_fingerprint TEXT NOT NULL,
    artifact_path               TEXT NOT NULL,
    extraction_status           TEXT NOT NULL,
    ingested_at                 TEXT NOT NULL,
    UNIQUE(document_id, version_number)
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id          TEXT PRIMARY KEY,
    started_at      TEXT NOT NULL,
    completed_at    TEXT,
    run_status      TEXT NOT NULL,  -- "running" | "completed" | "failed"
    discovered_count INTEGER NOT NULL DEFAULT 0,
    processed_count  INTEGER NOT NULL DEFAULT 0,
    unchanged_count  INTEGER NOT NULL DEFAULT 0,
    skipped_count    INTEGER NOT NULL DEFAULT 0,
    failed_count     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS ingestion_events (
    event_id    TEXT PRIMARY KEY,
    run_id      TEXT NOT NULL REFERENCES ingestion_runs(run_id),
    source_id   TEXT NOT NULL,
    document_id TEXT,
    event_type  TEXT NOT NULL,
    error_code  TEXT,
    duration_ms REAL,
    created_at  TEXT NOT NULL
);
```

**Transactions:** registry + artifact path recorded in a single transaction.
**Recovery:** on startup, reconcile `document_versions.artifact_path` → check file exists;
mark orphaned versions `ARTIFACT_INCONSISTENT`.
**Busy timeout:** 5 seconds.

## Versioning strategy

1. Compute `content_sha256` from raw file bytes.
2. Query registry: does `(document_id, content_sha256, parser_version)` exist?
   - Yes → `unchanged`; skip.
   - No → new or modified.
3. If new document → `version_number = 1`.
4. If modified → `version_number = MAX(prior) + 1`.
5. Write artifact, then commit registry in one transaction.
6. On write failure → roll back; prior successful version remains current.

## Loader interface

```python
class LoadResult(NamedTuple):
    segments: list[ContentSegment]
    page_count: int | None
    warnings: list[str]
    extraction_status: ExtractionStatus

class LoaderBase(ABC):
    PARSER_NAME: ClassVar[str]
    PARSER_VERSION: ClassVar[str]

    @abstractmethod
    def load(self, path: Path, config: IngestionConfig) -> LoadResult: ...
    def supports(self, path: Path) -> bool: ...
```

**Factory:** `LoaderFactory.for_path(path)` → returns appropriate loader or raises
`UNSUPPORTED_FORMAT`.

## Ingestion configuration (`config.py`)

```python
class IngestionConfig(BaseModel):
    enabled: bool = True
    allowed_extensions: list[str] = [".pdf", ".docx", ".md", ".txt"]
    max_file_size_mb: int = 25
    max_pdf_pages: int = 500
    max_extracted_characters: int = 2_000_000
    max_docx_uncompressed_mb: int = 100
    max_workers: int = 1
    verify_manifest_checksum: bool = True
    follow_symlinks: bool = False
    allow_remote_sources: bool = False
    preserve_page_boundaries: bool = True
    preserve_version_history: bool = True
    registry_path: str = "data/databases/documents.sqlite3"
    processed_path: str = "data/processed/documents"
    log_document_content: bool = False
```

Fingerprint = `sha256(json(relevant_fields))[:8]`.

## Security boundaries

| Boundary | Mechanism |
|----------|-----------|
| Path traversal | `resolved.is_relative_to(allowed_root)` |
| Symlink escape | `Path.is_symlink()` check before resolve if `follow_symlinks=False` |
| Absolute manifest paths | Reject entries where `Path(entry.path).is_absolute()` |
| Oversized files | Pre-load size check |
| PDF page limit | Check `len(doc)` before iterating pages |
| Extracted text limit | Truncate with warning at `max_extracted_characters` |
| DOCX bomb | Measure sum of uncompressed sizes via zipfile |
| SQL injection | `cursor.execute(sql, (param,))` only |
| Sensitive logging | `log_document_content = False`; paths truncated to basename in user messages |
| Eval exclusion | Hard-coded: raise `SOURCE_NOT_ALLOWED` on `data/evaluation/` or `data/metadata/` prefix |

## Failure recovery

```
Document fails at parser stage:
  → roll back any partial write
  → record ingestion_event with error_code
  → mark document_versions.extraction_status = "failed" (do NOT update current_version_id)
  → continue batch

Interrupted write (artifact written, registry not committed):
  → on next run: ArtifactStore.reconcile() detects orphaned artifact
  → re-attempt registry commit or clean up orphan

Registry committed, artifact missing:
  → reconcile() marks version ARTIFACT_INCONSISTENT
  → next ingest of same source creates new version
```

## Error taxonomy

| Code | Category | Recoverable? |
|------|----------|-------------|
| SOURCE_NOT_ALLOWED | Security | No |
| FILE_NOT_FOUND | Input | Yes (fix source) |
| PATH_OUTSIDE_ROOT | Security | No |
| UNSUPPORTED_FORMAT | Input | No |
| INVALID_FILE_SIGNATURE | Security/Input | No |
| FILE_TOO_LARGE | Resource | No |
| CHECKSUM_MISMATCH | Integrity | No (investigate) |
| INVALID_MANIFEST | Input | Yes (fix manifest) |
| INVALID_ENCODING | Input | No |
| PDF_ENCRYPTED | Parser | No (needs decryption) |
| PDF_NO_TEXT | Parser | Expected exclusion |
| PARSER_LIMIT_EXCEEDED | Resource | No |
| PARSER_FAILURE | Parser | Retry with fix |
| DATABASE_FAILURE | Infrastructure | Yes (retry) |
| ARTIFACT_WRITE_FAILURE | Infrastructure | Yes (retry) |
| ARTIFACT_INCONSISTENT | Integrity | Yes (reconcile) |

## Phase 03 output contract

Phase 03 consumes `NormalizedDocument` artifacts from `data/processed/documents/`.

Contract fields Phase 03 may rely on:
- `schema_version = "1.0"`
- `document_id`, `version_id`, `content_sha256`
- `normalized_text` (NFC, `\n`-normalized)
- `content_segments` (ordered, 1-based `page_number` for PDFs)
- `source_type`, `is_synthetic`, `verification_status`
- `text_length`, `page_count`

Phase 02 must not break this contract without a schema version bump.

## ADR references

- `docs/adr/0001-local-first.md` — CPU-only, no cloud runtime.
- New: `docs/adr/0002-sqlite-registry.md` — SQLite chosen over PostgreSQL for local-first
  simplicity; no concurrent writers; WAL mode for read concurrency.

## Testing strategy

**CI fixtures** — generated by `tests/fixtures/make_fixtures.py` using stdlib only
(no private dataset required). Creates: 1-page PDF via reportlab or minimal `%PDF-` bytes,
minimal DOCX, minimal MD, minimal TXT.

**Local dataset tests** — `tests/acceptance/test_dataset_ingestion.py` runs against
actual `data/raw/` files; marked `pytest.mark.local_dataset`; excluded from CI via
`-m "not local_dataset"` in `pyproject.toml`.

**Coverage target** — 85% line coverage on `nrg_nexus.ingestion`; enforced via
`--cov-fail-under=85`.
