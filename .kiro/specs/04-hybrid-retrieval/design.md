# Design: hybrid-retrieval

Specification-first design for the Phase 04 hybrid retrieval subsystem.
Anchored on the delivered Phase 03 implementation (PR #7, commit eee3b72,
merged into develop). All component interfaces are grounded in actual Phase
03 source code read from `src/nrg_nexus/indexing/`.

---

## 1. Component architecture

```
  Phase 03 SQLite indexing registry (data/databases/indexing.sqlite3)
  Phase 02 SQLite ingestion registry (data/databases/documents.sqlite3)
           |
           |   [read-only adapters]
           v
  IndexingRegistryReader          IngestionRegistryReader
     (active gen, child/parent      (current_version per document)
      chunks, index_entries)
           |                              |
           +----------+   +--------------+
                      |   |
                      v   v
           ActiveVersionValidator
           (joins active gen → doc versions → ingestion current)
                      |
         +------------+------------+
         |                         |
         v                         v
  DenseRetriever              SparseRetriever
  (ChromaDB query,             (BM25 SQLite,
   read-only,                   data/databases/sparse.sqlite3)
   SentenceTransformerProvider)  |
         |                        |
         v                        v
  DenseCandidateList         SparseCandidateList
  [(child_chunk_id,           [(child_chunk_id,
    cosine_dist, rank)]          bm25_score, rank)]
         |                        |
         +----------+-------------+
                    |
                    v
              RRFFusion
              (k=60, w=1.0/1.0)
                    |
                    v
           FusedCandidateList
           [(child_chunk_id, rrf_score,
             dense_rank, sparse_rank)]
                    |
                    v
         ParentContextExpander
         (parent_chunks, SnapshotTokenizer,
          budget=2000 tokens)
                    |
                    v
           EvidenceBuilder
           (child_chunks.payload → ChildChunk,
            provenance annotation)
                    |
                    v
         RetrievalResponse
         (evidence: list[EvidenceItem],
          diagnostics: RetrievalDiagnostics)
```

**Supporting subsystems (Phase 04 internal):**

```
  SparseSyncService
  (reads indexing registry active child_chunks →
   populates sparse_meta, sparse_documents, sparse_terms,
   sparse_postings, sparse_statistics, sparse_sync_runs)
        |
        v
  BM25Scorer
  (k1=1.5, b=0.75, Okapi IDF)
```

```
  RetrievalCLI (python -m nrg_nexus.retrieval.cli)
  BenchmarkRunner (B04-01..B04-04)
  RetrievalObserver (stage latency, report writer)
```

**Patterns:** Adapter (Phase 03/02 registries, ChromaDB), Strategy (embedding
provider — injectable for testing), Repository (sparse SQLite store),
Service layer (RetrievalService), Value objects (data contracts), explicit
error taxonomy.

---

## 2. Package layout

```
src/nrg_nexus/retrieval/
  __init__.py
  config.py           RetrievalConfig (pydantic, frozen)
  models.py           RetrievalRequest, RetrievalFilters, RetrievalCandidate,
                      SourceReference, EvidenceItem, RetrievalResponse,
                      RetrievalDiagnostics
  exceptions.py       RetrievalError, ErrorCode (ERR-RET-001..ERR-RET-NNN)
  query.py            QueryValidator, QueryNormalizer
  dense.py            DenseRetriever (ChromaDB read-only adapter)
  sparse/
    __init__.py
    schema.py         CREATE TABLE DDL constants
    store.py          SparseStore (SQLite connection manager)
    sync.py           SparseSyncService (incremental sync)
    tokenizer.py      BM25Tokenizer
    scorer.py         BM25Scorer
  fusion.py           rrf() function
  filters.py          FilterValidator, filter_to_chroma_where(),
                      filter_to_sql_clause()
  context.py          ParentContextExpander
  evidence.py         EvidenceBuilder
  observability.py    RetrievalObserver (latency, report writer)
  registry.py         IndexingRegistryReader, IngestionRegistryReader,
                      ActiveVersionValidator
  service.py          RetrievalService (top-level orchestrator)
  benchmark.py        BenchmarkRunner (B04-01..B04-04)
  cli.py              CLI: search, sync, validate, benchmark

tests/unit/retrieval/
  test_query.py
  test_dense.py
  test_sparse_schema.py
  test_bm25_tokenizer.py
  test_bm25_scorer.py
  test_sync.py
  test_fusion.py
  test_filters.py
  test_context.py
  test_evidence.py
  test_config.py
  test_registry.py

tests/integration/retrieval/
  test_lifecycle.py
  test_benchmark.py
  test_cli.py
  test_model_smoke.py   (marked `model`)

tests/security/retrieval/
  test_filter_injection.py
  test_sql_parameterization.py
  test_readonly_chroma.py
  test_active_only.py

tests/test_phase_04.py  (FR-04-AC1 gate)
```

---

## 3. Phase 03 integration contract (from actual source code)

This section records every field and method consumed by Phase 04 as read
from the delivered Phase 03 source files.

### 3.1 Indexing registry (data/databases/indexing.sqlite3)

Schema version: `PRAGMA user_version = 1`; `indexing_meta(key='schema_version') = '1'`.

**Tables and columns used by Phase 04 (read-only):**

```sql
-- Active generation lookup
SELECT value FROM indexing_meta WHERE key = 'active_generation_id';

SELECT generation_id, collection_name, store_path, model_fingerprint,
       indexing_config_fp, chunking_config_fp, status
FROM   index_generations
WHERE  generation_id = ?;        -- status checked: 'active'

-- Active vector filter (FR-04-007, AC-04-011)
SELECT vector_id, generation_id, child_chunk_id, document_id, version_id, status
FROM   index_entries
WHERE  status = 'active';        -- status IN ('pending','active','retired')

-- Active document-version filter (FR-04-007, AC-04-012)
SELECT generation_id, document_id, version_id, expected_child_count,
       actual_child_count, status
FROM   indexed_document_versions
WHERE  status = 'active';        -- status IN ('staging','active','retired','failed')

-- Child chunk payload (FR-04-027, FR-04-028)
SELECT generation_id, child_chunk_id, parent_chunk_id, payload
FROM   child_chunks
WHERE  generation_id = ? AND child_chunk_id = ?;
-- payload is a JSON string: ChildChunk.model_dump_json() — parsed via
-- nrg_nexus.indexing.models.ChildChunk.model_validate_json(payload)

-- Parent chunk payload (FR-04-023)
SELECT generation_id, document_id, version_id, parent_chunk_id, payload
FROM   parent_chunks
WHERE  generation_id = ? AND parent_chunk_id = ?;
-- payload is a JSON string: ParentChunk.model_dump_json() — parsed via
-- nrg_nexus.indexing.models.ParentChunk.model_validate_json(payload)
```

**Foreign key chain for provenance:**
`index_entries(child_chunk_id)` → `child_chunks(generation_id, child_chunk_id)` →
`parent_chunks(generation_id, parent_chunk_id)` →
`indexed_document_versions(generation_id, document_id, version_id)` →
`index_generations(generation_id)`.

### 3.2 Ingestion registry (data/databases/documents.sqlite3)

**Tables used (read-only):**

```sql
-- Current version lookup for stale-version check (FR-04-008, FR-04-015)
SELECT d.document_id, d.current_version_id,
       v.version_id, v.content_sha256, v.extraction_status
FROM   documents d
LEFT JOIN document_versions v
       ON v.version_id = d.current_version_id
WHERE  d.document_id = ?;
```

The `IngestionRegistryAdapter` from Phase 03
(`src/nrg_nexus/indexing/registry_adapter.py`) is **reused as-is**:
its `get_current_version(document_id)` returns a `Row` (dict) with keys
`version_id`, `document_id`, `version_number`, `content_sha256`,
`parser_version`, `ingestion_config_fingerprint`, `artifact_path`,
`extraction_status`, `ingested_at`.

### 3.3 ChromaDB collection

- **Client**: `chromadb.PersistentClient(path=str(chroma_path),
  settings=Settings(anonymized_telemetry=False))`
- **Collection name**: `nrg_nexus_<model_fingerprint>_v1`
  (e.g. `nrg_nexus_13ec09d6b2f1c4fa_v1`)
- **Distance metric**: cosine (HNSW space=cosine)
- **Metadata stored per vector** (from `chroma.py::metadata()`):
  `document_id`, `version_id`, `parent_chunk_id`, `source_id`,
  `source_type`, `is_synthetic` (bool), `model_fingerprint`,
  `index_generation_id`, `chunking_config_fingerprint`,
  `indexing_config_fingerprint`, `sequence` (int),
  `page_first` (int, optional)
- **Vector ID format**: `"{generation_id}:{child_chunk_id}"`
- **Query call** (Phase 04 uses only):
  ```python
  collection.query(
      query_embeddings=[[...384 floats...]],
      n_results=top_k,
      include=["metadatas", "documents", "distances"],
      where=<validated_where_dict_or_None>,
  )
  # Returns: {"ids": [[...]], "metadatas": [[...]], "documents": [[...]],
  #           "distances": [[...]]}
  ```
- **Never called by Phase 04**: `upsert`, `delete`, `get_or_create_collection`,
  `create_collection`, `modify`.

### 3.4 Embedding provider

Imported from `src/nrg_nexus/indexing/embeddings/sentence_transformer.py`:

```python
from nrg_nexus.indexing.embeddings.sentence_transformer import (
    SentenceTransformerProvider,
    SnapshotTokenizer,
    model_snapshot,
)
from nrg_nexus.indexing.config import (
    EmbeddingConfig,
    MODEL_NAME,         # "sentence-transformers/all-MiniLM-L6-v2"
    MODEL_REVISION,     # "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
    DIMENSION,          # 384
)
```

- `SentenceTransformerProvider.embed(inputs: Sequence[str]) → list[tuple[float, ...]]`
  — L2-normalized; CPU; torch.inference_mode.
- `SentenceTransformerProvider.fingerprint: str` — 16-hex string from
  `model_fingerprint(snapshot, config)` in `embeddings/fingerprint.py`.
- `SnapshotTokenizer(snapshot: Path).count(text: str) → int` — used for
  parent context budget.
- Phase 04 must pass `local_files_only=True`; raises
  `IndexingError(ErrorCode.MODEL_NOT_AVAILABLE)` if model is absent.

### 3.5 Data models imported from Phase 03

```python
from nrg_nexus.indexing.models import ChildChunk, ParentChunk
from nrg_nexus.ingestion.models import SourceType  # StrEnum
```

**ChildChunk** fields used in EvidenceItem:
`child_chunk_id`, `parent_chunk_id`, `document_id`, `version_id`,
`source_id`, `source_type` (SourceType), `source_uri` (str|None),
`relative_path`, `section_titles` (tuple[str,...]),
`page_numbers` (tuple[int,...]), `content_sha256` (SHA256 str),
`is_synthetic` (bool), `license` (str|None),
`publication_date` (str|None), `text` (str), `token_count` (int).

**ParentChunk** fields used in context expansion:
`parent_chunk_id`, `text`, `token_count`, `sequence_number`,
`section_titles`, `page_numbers`.

### 3.6 Config reuse

```python
from nrg_nexus.indexing.config import (
    IndexingConfig,     # used to locate registry and chroma paths
    RegistryConfig,     # paths: indexing.sqlite3, ingestion, processed_root
    VectorStoreConfig,  # path: data/indexes/chroma
)
```

Phase 04 `RetrievalConfig` embeds `IndexingConfig` for path resolution and
adds retrieval-specific fields; it does **not** create its own `IndexingConfig`
defaults — it reads the one that was used to build the index.

---

## 4. Query validation and normalization

```
QueryValidator:
  - reject empty string → ERR-RET-001
  - reject len(query.strip()) == 0 → ERR-RET-001
  - reject len(query.strip()) > 512 → ERR-RET-001
  - reject top_k not in 1..50 → ERR-RET-002
  - reject rrf_k not in 10..200 → ERR-RET-002
  - reject dense_weight / sparse_weight not in [0.0, 1.0] → ERR-RET-002
  - reject parent_budget_tokens not in 100..4000 → ERR-RET-002

QueryNormalizer:
  - stripped_query = query.strip()
  - normalized_query = re.sub(r'\s+', ' ', stripped_query).lower()
  - preserves original query in diagnostics
```

---

## 5. Dense retrieval component

```python
class DenseRetriever:
    def __init__(
        self,
        chroma_path: Path,
        collection_name: str,
        expected_fingerprint: str,
    ) -> None: ...

    def query(
        self,
        query_embedding: tuple[float, ...],  # 384 dims
        n_results: int,
        where: dict | None,
    ) -> list[tuple[str, float]]:
        # Returns list of (child_chunk_id, cosine_distance) ordered by
        # ascending distance; vector_id format is "{gen}:{child_chunk_id}",
        # splits on first ':' to extract child_chunk_id.
        # Collection opened with:
        #   chromadb.PersistentClient(path=str(chroma_path),
        #       settings=Settings(anonymized_telemetry=False))
        #   client.get_collection(name=collection_name, embedding_function=None)
        # Never calls upsert / delete / get_or_create_collection.
```

Active filtering post-query: each returned `child_chunk_id` is checked
against `index_entries WHERE status='active'` and
`indexed_document_versions WHERE status='active'` via
`ActiveVersionValidator`. Items failing either check are discarded.

Stale-version check: for each passing document_id, compare
`indexed_document_versions.version_id` to
`documents.current_version_id` via `IngestionRegistryAdapter.
get_current_version(document_id)`; mismatch records `ERR-RET-004` in
diagnostics and excludes all chunks from that document.

---

## 6. BM25 tokenizer

```python
class BM25Tokenizer:
    # Pattern: keep only alphanumeric + hyphens-between-alnum
    _PUNCT = re.compile(r"[^\w\s-]|(?<![a-z0-9])-|-(?![a-z0-9])", re.UNICODE)
    _SPACE = re.compile(r"\s+")
    MAX_TERM_LEN = 64
    MIN_TERM_LEN = 2
    MAX_QUERY_TERMS = 1000  # ERR-RET-006 if exceeded before truncation

    def tokenize(self, text: str) -> list[str]:
        lowered = text.lower()
        cleaned = self._PUNCT.sub(" ", lowered)
        tokens = self._SPACE.split(cleaned.strip())
        return [t for t in tokens if MIN_TERM_LEN <= len(t) <= MAX_TERM_LEN]
```

Identical tokenization is applied at index-build time (sync) and query time.

---

## 7. BM25 scorer

```python
class BM25Scorer:
    k1: float = 1.5
    b: float  = 0.75

    def idf(self, N: int, df: int) -> float:
        return math.log((N - df + 0.5) / (df + 0.5) + 1)

    def tf(self, freq: int, doc_len: int, avgdl: float) -> float:
        return (freq * (self.k1 + 1)) / (
            freq + self.k1 * (1 - self.b + self.b * (doc_len / avgdl))
        )

    def score(
        self,
        query_terms: list[str],
        postings: dict[str, list[tuple[int, int]]],  # term → [(doc_id, freq)]
        doc_lengths: dict[int, int],                  # doc_id → token count
        N: int,
        avgdl: float,
    ) -> dict[int, float]:
        # Returns {internal_doc_id → bm25_score}, score > 0 only
```

k1 and b are module-level constants; they are not exposed in `RetrievalConfig`.

---

## 8. Sparse index schema (data/databases/sparse.sqlite3)

```sql
-- Schema version
CREATE TABLE IF NOT EXISTS sparse_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
-- Keys stored: 'schema_version' (value='1'),
--              'last_sync_generation_id' (value=<generation_id>|NULL),
--              'last_sync_at' (value=ISO-8601 timestamp|NULL)

-- One row per active child chunk (mirrors index_entries where status='active')
CREATE TABLE IF NOT EXISTS sparse_documents (
    sparse_doc_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    child_chunk_id  TEXT    NOT NULL UNIQUE,
    document_id     TEXT    NOT NULL,
    version_id      TEXT    NOT NULL,
    generation_id   TEXT    NOT NULL,
    token_count     INTEGER NOT NULL CHECK(token_count > 0),
    indexed_at      TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sparse_docs_chunk
    ON sparse_documents(child_chunk_id);
CREATE INDEX IF NOT EXISTS idx_sparse_docs_document
    ON sparse_documents(document_id, version_id);

-- Vocabulary
CREATE TABLE IF NOT EXISTS sparse_terms (
    term_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    term        TEXT    NOT NULL UNIQUE,
    doc_freq    INTEGER NOT NULL DEFAULT 0 CHECK(doc_freq >= 0)
);
CREATE INDEX IF NOT EXISTS idx_sparse_terms_term
    ON sparse_terms(term);

-- Inverted index: (term, document) → term frequency
CREATE TABLE IF NOT EXISTS sparse_postings (
    term_id       INTEGER NOT NULL REFERENCES sparse_terms(term_id)
                          ON DELETE CASCADE,
    sparse_doc_id INTEGER NOT NULL REFERENCES sparse_documents(sparse_doc_id)
                          ON DELETE CASCADE,
    term_freq     INTEGER NOT NULL CHECK(term_freq > 0),
    PRIMARY KEY (term_id, sparse_doc_id)
);
CREATE INDEX IF NOT EXISTS idx_sparse_postings_doc
    ON sparse_postings(sparse_doc_id);

-- Corpus statistics (single row, updated on each sync)
CREATE TABLE IF NOT EXISTS sparse_statistics (
    stat_id      INTEGER PRIMARY KEY CHECK(stat_id = 1),
    total_docs   INTEGER NOT NULL DEFAULT 0 CHECK(total_docs >= 0),
    total_tokens INTEGER NOT NULL DEFAULT 0 CHECK(total_tokens >= 0),
    avgdl        REAL    NOT NULL DEFAULT 0.0
);
INSERT OR IGNORE INTO sparse_statistics VALUES (1, 0, 0, 0.0);

-- Audit log of sync runs
CREATE TABLE IF NOT EXISTS sparse_sync_runs (
    run_id          TEXT    PRIMARY KEY,
    started_at      TEXT    NOT NULL,
    completed_at    TEXT,
    generation_id   TEXT    NOT NULL,
    documents_added INTEGER NOT NULL DEFAULT 0,
    documents_removed INTEGER NOT NULL DEFAULT 0,
    status          TEXT    NOT NULL
                    CHECK(status IN ('running', 'completed', 'failed'))
);

PRAGMA user_version = 1;
```

**Constraints and indexes summary:**
- `sparse_documents.child_chunk_id` UNIQUE (enforces no duplicates).
- `sparse_postings` ON DELETE CASCADE from both FK tables (removing a
  document or term removes all its postings automatically).
- `sparse_statistics` has at most one row (`stat_id=1`).

---

## 9. Incremental sync algorithm

`SparseSyncService.sync()` reads the Phase 03 indexing registry (read-only)
and updates `sparse.sqlite3` in a single SQLite transaction:

```
1. Open sparse.sqlite3 (write); open indexing.sqlite3 (read-only).
2. Read active_generation_id from indexing_meta.
3. If sparse_meta.last_sync_generation_id == active_generation_id AND
   no rows in indexing.index_entries have changed since last sync
   (detected by counting active entries vs sparse_documents count):
     → record sync run with documents_added=0, documents_removed=0,
       status='completed'; return.
4. Identify documents to remove:
     SELECT s.child_chunk_id, s.sparse_doc_id
     FROM sparse_documents s
     WHERE s.child_chunk_id NOT IN (
         SELECT child_chunk_id FROM index_entries WHERE status='active'
         AND generation_id = <active_gen>
     )
5. For each to-remove:
     - Delete from sparse_postings WHERE sparse_doc_id = ?
     - Decrement sparse_terms.doc_freq for each affected term
     - Delete terms with doc_freq = 0
     - Delete from sparse_documents WHERE sparse_doc_id = ?
     - Decrement statistics
6. Identify documents to add:
     SELECT ie.child_chunk_id, cc.payload, ie.document_id, ie.version_id
     FROM index_entries ie
     JOIN child_chunks cc USING(generation_id, child_chunk_id)
     WHERE ie.status = 'active'
     AND ie.generation_id = <active_gen>
     AND ie.child_chunk_id NOT IN (SELECT child_chunk_id FROM sparse_documents)
7. For each to-add:
     - Parse ChildChunk from cc.payload (ChildChunk.model_validate_json)
     - Tokenize chunk.text with BM25Tokenizer
     - INSERT into sparse_documents; get sparse_doc_id
     - For each (term, freq) in Counter(tokens):
           INSERT OR IGNORE INTO sparse_terms(term) → get term_id
           UPDATE sparse_terms SET doc_freq = doc_freq + 1
           INSERT into sparse_postings(term_id, sparse_doc_id, term_freq)
     - Increment statistics.total_docs, .total_tokens += token_count
8. UPDATE sparse_statistics SET avgdl = total_tokens / total_docs
   (or 0.0 if total_docs = 0)
9. UPDATE sparse_meta SET value = <active_gen>
   WHERE key = 'last_sync_generation_id'
10. Record sparse_sync_runs row with status='completed'.
```

All steps 4–10 execute in a single `BEGIN IMMEDIATE ... COMMIT`. On any
exception, `ROLLBACK` is issued; `sparse_sync_runs` is updated with
`status='failed'` in a separate transaction.

**Idempotency**: running sync twice on the same generation ID with no changes
to `index_entries` produces `documents_added=0, documents_removed=0`
(step 3 short-circuits or steps 4+6 find empty sets).

---

## 10. RRF fusion

```python
def rrf(
    dense_candidates: list[tuple[str, float]],  # (child_chunk_id, cosine_dist)
    sparse_candidates: list[tuple[str, float]], # (child_chunk_id, bm25_score)
    *,
    k: int = 60,
    dense_weight: float = 1.0,
    sparse_weight: float = 1.0,
    top_k: int = 10,
) -> list[tuple[str, float, int | None, int | None]]:
    # Returns list of (child_chunk_id, rrf_score, dense_rank, sparse_rank)
    # sorted by descending rrf_score, ties broken by ascending child_chunk_id.

    scores: dict[str, float] = {}
    dense_ranks: dict[str, int] = {}
    sparse_ranks: dict[str, int] = {}

    for rank, (cid, _) in enumerate(dense_candidates, 1):
        scores[cid] = scores.get(cid, 0.0) + dense_weight / (k + rank)
        dense_ranks[cid] = rank

    for rank, (cid, _) in enumerate(sparse_candidates, 1):
        scores[cid] = scores.get(cid, 0.0) + sparse_weight / (k + rank)
        sparse_ranks[cid] = rank

    ranked = sorted(
        scores.items(),
        key=lambda item: (-item[1], item[0]),  # desc score, asc id tie-break
    )
    return [
        (cid, score, dense_ranks.get(cid), sparse_ranks.get(cid))
        for cid, score in ranked[:top_k]
    ]
```

Raw BM25 scores and cosine distances are **never** compared, summed, or
normalized against each other. The only cross-list values are rank positions.

---

## 11. Metadata filter allowlist and injection prevention

```python
FILTER_ALLOWLIST = {
    "source_type": {
        "type": str,
        "values": {"public_summary", "synthetic", "reference", "external_market"},
    },
    "is_synthetic": {"type": bool, "values": {True, False}},
    "document_id": {"type": str, "pattern": re.compile(r"^[A-Za-z0-9_-]{1,128}$")},
    "source_id":   {"type": str, "pattern": re.compile(r"^[A-Za-z0-9_-]{1,128}$")},
}
```

`FilterValidator.validate(filters: dict) → None` raises `ERR-RET-005` on
any unknown key or invalid value before any database access.

`filter_to_chroma_where(filters: dict) → dict | None` builds a ChromaDB
`where` clause using only validated keys; e.g.:
```python
{"source_type": {"$eq": "synthetic"}, "is_synthetic": {"$eq": True}}
```

`filter_to_sql_clause(filters: dict) → tuple[str, list]` builds a SQL
`WHERE` fragment and a parameter list for sparse queries; e.g.:
```python
clause  = "AND sd.document_id = ?"
params  = ["DOC_001"]
```
No filter value is ever interpolated into a SQL string.

---

## 12. Active-version filtering

`ActiveVersionValidator` performs two checks after each retrieval stage:

**Check 1 — Active index entries** (FR-04-007):
```sql
SELECT child_chunk_id FROM index_entries
WHERE status = 'active'
AND generation_id = ?    -- active_generation_id
```
Any returned `child_chunk_id` not in this set is discarded.

**Check 2 — Active document versions** (FR-04-008):
```sql
SELECT idv.document_id, idv.version_id
FROM   indexed_document_versions idv
WHERE  idv.status = 'active'
AND    idv.generation_id = ?
```
For each active indexed version, fetch `documents.current_version_id` via
`IngestionRegistryAdapter.get_current_version(document_id)`. If
`indexed_version_id != current_version_id`, all chunks from that document
are excluded and `ERR-RET-004` is added to diagnostics.

Both checks are applied to both dense and sparse results before fusion.

---

## 13. Parent context expansion

```python
class ParentContextExpander:
    def __init__(
        self,
        registry: IndexingRegistryReader,
        tokenizer: SnapshotTokenizer,   # from Phase 03
        budget: int = 2000,             # tokens, default
    ) -> None: ...

    def expand(
        self,
        fused: list[tuple[str, float, int | None, int | None]],
        # (child_chunk_id, rrf_score, dense_rank, sparse_rank)
        generation_id: str,
    ) -> list[tuple[str, str, str]]:
        # Returns list of (child_chunk_id, parent_chunk_id, parent_text)
        # Parent texts accumulate up to budget tokens (counted by SnapshotTokenizer).
        # Processing order: ascending rrf_score (highest score first),
        # deduplication by parent_chunk_id.
        # For each child_chunk_id:
        #   1. Query child_chunks.parent_chunk_id WHERE generation_id=? AND child_chunk_id=?
        #   2. If parent already included, reuse.
        #   3. Otherwise load parent_chunks.payload → ParentChunk.
        #   4. If cumulative_tokens + tokenizer.count(parent.text) > budget: stop.
        #   5. Add parent; cumulative_tokens += tokenizer.count(parent.text).
```

The `parent_budget_tokens` applies to the sum of parent texts included,
not to individual chunks. Parents are never truncated.

---

## 14. Evidence data contracts

All models use `pydantic v2`, `ConfigDict(frozen=True)`, strict field types.

```python
# src/nrg_nexus/retrieval/models.py

from nrg_nexus.ingestion.models import SourceType  # StrEnum reused from Phase 02
from nrg_nexus.ingestion.models import SHA256       # Annotated[str, Field(pattern=...)]

class RetrievalFilters(BaseModel):
    model_config = ConfigDict(frozen=True)
    source_type: SourceType | None = None
    is_synthetic: bool | None = None
    document_id: str | None = None
    source_id: str | None = None

class RetrievalRequest(BaseModel):
    model_config = ConfigDict(frozen=True)
    query: str                              # raw; validated and normalized internally
    top_k: int = Field(default=10, ge=1, le=50)
    rrf_k: int = Field(default=60, ge=10, le=200)
    dense_weight: float = Field(default=1.0, ge=0.0, le=1.0)
    sparse_weight: float = Field(default=1.0, ge=0.0, le=1.0)
    parent_budget_tokens: int = Field(default=2000, ge=100, le=4000)
    filters: RetrievalFilters = Field(default_factory=RetrievalFilters)

class SourceReference(BaseModel):
    model_config = ConfigDict(frozen=True)
    document_id: str
    version_id: str
    source_type: SourceType
    source_uri: str | None
    relative_path: str
    is_synthetic: bool
    license: str | None
    publication_date: str | None

class RetrievalCandidate(BaseModel):
    model_config = ConfigDict(frozen=True)
    child_chunk_id: str
    parent_chunk_id: str
    rrf_score: float
    dense_rank: int | None
    sparse_rank: int | None
    cosine_distance: float | None
    bm25_score: float | None

class EvidenceItem(BaseModel):
    model_config = ConfigDict(frozen=True)
    # Identity
    child_chunk_id: str
    parent_chunk_id: str
    # Content
    child_text: str
    context_text: str               # parent text (may equal child text if no expansion)
    # Scores
    rrf_score: float
    dense_rank: int | None
    sparse_rank: int | None
    cosine_distance: float | None
    bm25_score: float | None
    # Provenance (from ChildChunk.model_validate_json(child_chunks.payload))
    document_id: str
    version_id: str
    source_id: str
    source_type: SourceType
    source_uri: str | None
    relative_path: str
    section_titles: tuple[str, ...]
    page_numbers: tuple[int, ...]
    content_sha256: SHA256
    is_synthetic: bool
    license: str | None
    publication_date: str | None

class RetrievalDiagnostics(BaseModel):
    model_config = ConfigDict(frozen=True)
    run_id: str
    query_original: str
    query_normalized: str
    top_k: int
    dense_hits: int
    sparse_hits: int
    fused_candidates: int
    parent_expansions: int
    stage_latencies_ms: dict[str, float]
    # keys: "embedding", "dense_query", "sparse_query", "fusion",
    #       "parent_expansion", "total"
    warnings: list[str] = Field(default_factory=list)
    # e.g. ERR-RET-004 for each stale document, ERR-RET-006 if query truncated

class RetrievalResponse(BaseModel):
    model_config = ConfigDict(frozen=True)
    request: RetrievalRequest
    evidence: list[EvidenceItem]
    diagnostics: RetrievalDiagnostics
```

**ChildChunk fields used** (from `nrg_nexus.indexing.models.ChildChunk`,
read via `ChildChunk.model_validate_json(payload)` from `child_chunks.payload`):

| EvidenceItem field | ChildChunk field | type |
|---|---|---|
| child_chunk_id | child_chunk_id | str |
| parent_chunk_id | parent_chunk_id | str |
| child_text | text | str |
| document_id | document_id | str |
| version_id | version_id | str |
| source_id | source_id | str |
| source_type | source_type | SourceType |
| source_uri | source_uri | str \| None |
| relative_path | relative_path | str |
| section_titles | section_titles | tuple[str,...] |
| page_numbers | page_numbers | tuple[int,...] |
| content_sha256 | content_sha256 | SHA256 |
| is_synthetic | is_synthetic | bool |
| license | license | str \| None |
| publication_date | publication_date | str \| None |

---

## 15. Error taxonomy

```python
class ErrorCode(StrEnum):
    # ERR-RET-001: query validation failure (empty, over-length)
    QUERY_INVALID       = "ERR-RET-001"
    # ERR-RET-002: retrieval configuration parameter out of range
    CONFIG_INVALID      = "ERR-RET-002"
    # ERR-RET-003: active generation missing, collection not found,
    #              or model fingerprint mismatch
    INDEX_UNAVAILABLE   = "ERR-RET-003"
    # ERR-RET-004: indexed document version differs from ingestion current version
    #              (stale — excluded from results, recorded as diagnostic warning)
    STALE_VERSION       = "ERR-RET-004"
    # ERR-RET-005: filter key not in allowlist or filter value invalid
    FILTER_INVALID      = "ERR-RET-005"
    # ERR-RET-006: query term count exceeds 1000 after tokenization
    QUERY_TOO_LARGE     = "ERR-RET-006"
    # ERR-RET-007: sparse index database unavailable or schema mismatch
    SPARSE_UNAVAILABLE  = "ERR-RET-007"
    # ERR-RET-008: parent chunk not found in registry (data integrity violation)
    PARENT_MISSING      = "ERR-RET-008"
    # ERR-RET-009: ChromaDB collection missing or incompatible metadata
    COLLECTION_ERROR    = "ERR-RET-009"
    # ERR-RET-010: embedding provider unavailable (model not provisioned)
    EMBEDDING_UNAVAILABLE = "ERR-RET-010"

class RetrievalError(Exception):
    def __init__(self, code: ErrorCode, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else str(code))
```

ERR-RET-001, ERR-RET-002, ERR-RET-005: raised before any database access.
ERR-RET-004: not raised; added to `RetrievalDiagnostics.warnings` only.
ERR-RET-006: not raised; truncates term list and adds to `diagnostics.warnings`.
ERR-RET-003, ERR-RET-007, ERR-RET-008, ERR-RET-009, ERR-RET-010: raised.

---

## 16. Observability design

```python
class RetrievalObserver:
    def __init__(self, report_dir: Path) -> None: ...

    def record(self, response: RetrievalResponse) -> None:
        # Writes JSON to data/reports/retrieval/<run_id>.json
        # JSON contains: run_id, query (normalized only), top_k, filters
        #   (field names, not values for source_id/document_id),
        #   dense_hits, sparse_hits, fused_candidates, parent_expansions,
        #   stage_latencies_ms, warnings.
        # Raw text, embeddings, and filter values for id fields are omitted.
```

Stage timing: `perf_counter()` deltas in milliseconds, stored in
`RetrievalDiagnostics.stage_latencies_ms` with keys:
`"embedding"`, `"dense_query"`, `"sparse_query"`, `"fusion"`,
`"parent_expansion"`, `"total"`.

---

## 17. Benchmark design

```python
class BenchmarkRunner:
    def run(
        self,
        queries_fixture: Path,  # tests/fixtures/retrieval_queries.json
        variants: list[str],    # ["B04-01", "B04-02", "B04-03", "B04-04"]
        output: Path,
    ) -> dict[str, dict]:
        # Returns nested dict: {variant → {metric@K → value}}
        # Writes to output/benchmark_<timestamp>.json
```

`tests/fixtures/retrieval_queries.json` schema:
```json
[
  {
    "query_id": "Q001",
    "query": "natural gas generation capacity",
    "relevant_chunk_ids": ["<child_chunk_id>", ...]
  },
  ...
]
```
Ten queries minimum; relevance judgements are manually assigned on the
32 Phase 03-indexed chunks (at least 1 relevant chunk per query).

---

## 18. Security design

- **Filter injection**: `FilterValidator.validate()` checks keys against
  `FILTER_ALLOWLIST` before any database call. Raises `ERR-RET-005`.
- **SQL parameterization**: every sparse SQL statement uses `?` placeholders;
  term lists are passed as Python lists to `executemany`; no f-strings or
  `%` formatting in SQL.
- **ChromaDB read-only**: `DenseRetriever` holds only a reference obtained
  via `client.get_collection()` (never `get_or_create_collection`); a spy
  wrapper in tests asserts mutation methods are never called.
- **Path safety**: `SparseStore` resolves the sparse DB path using
  `IndexingConfig.resolve_path(root, path)` (the same guard as Phase 03)
  to prevent traversal.
- **Active-only serving**: `ActiveVersionValidator` applies
  `index_entries.status='active'` and `indexed_document_versions.status=
  'active'` filters; both conditions are required, not OR.
- **Bounded queries**: BM25 term list capped at 1000; parent context capped
  at `parent_budget_tokens`; ChromaDB `n_results = top_k` (max 50).

---

## 19. Testing strategy

**Unit** (`tests/unit/retrieval/`):
- `test_query.py`: empty, whitespace, over-length, out-of-range config.
- `test_bm25_tokenizer.py`: lower-case, punct, hyphen, min/max len.
- `test_bm25_scorer.py`: 3-document 2-term corpus, manual computation.
- `test_sparse_schema.py`: all six tables, columns, types, constraints.
- `test_sync.py`: insert, remove, idempotency, statistics update.
- `test_fusion.py`: known ranks → known RRF scores, tie-break.
- `test_filters.py`: allowlist, invalid keys, invalid values, chroma/sql output.
- `test_context.py`: budget enforcement, deduplication, ordering.
- `test_evidence.py`: field roundtrip from ChildChunk payload.
- `test_config.py`: RetrievalConfig field validation.
- `test_registry.py`: IndexingRegistryReader with in-memory SQLite fixture.
- `test_dense.py`: DenseRetriever with mock ChromaDB client.

**Integration** (`tests/integration/retrieval/`):
- `test_lifecycle.py`: full retrieval pipeline with fake embeddings +
  real ChromaDB under `tmp_path` + in-memory sparse index.
- `test_benchmark.py`: benchmark runner with fixture queries.
- `test_cli.py`: CLI `search`, `sync`, `validate` commands.
- `test_model_smoke.py` (marked `model`): actual model, actual ChromaDB;
  local-only, offline.

**Security** (`tests/security/retrieval/`):
- `test_filter_injection.py`: unknown key, SQL-injection-looking value rejected.
- `test_sql_parameterization.py`: all sparse SQL uses bound parameters.
- `test_readonly_chroma.py`: spy confirms no mutation method called.
- `test_active_only.py`: retired vector excluded from results.

**Acceptance** (`tests/test_phase_04.py`): FR-04-AC1 gate, covering
positive and negative acceptance assertions; runs offline (fake embeddings
where model not needed, actual model marked `model`).

Coverage target: ≥ 85% on `nrg_nexus.retrieval`.

---

## 20. Configuration

```python
# src/nrg_nexus/retrieval/config.py

class RetrievalConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    enabled: bool = True
    top_k: Annotated[int, Field(ge=1, le=50)] = 10
    rrf_k: Annotated[int, Field(ge=10, le=200)] = 60
    dense_weight: Annotated[float, Field(ge=0.0, le=1.0)] = 1.0
    sparse_weight: Annotated[float, Field(ge=0.0, le=1.0)] = 1.0
    parent_budget_tokens: Annotated[int, Field(ge=100, le=4000)] = 2000
    sparse_db_path: Path = Path("data/databases/sparse.sqlite3")
    report_dir: Path = Path("data/reports/retrieval")
    # Paths from IndexingConfig are inherited for ChromaDB and registries:
    indexing: IndexingConfig = Field(default_factory=IndexingConfig)
    # (indexing.vector_store.path, indexing.registry.path,
    #  indexing.registry.ingestion_path)
```

---

## 21. CLI

`python -m nrg_nexus.retrieval.cli <command>`:

| Command | Description |
|---|---|
| `search <query>` | Run one retrieval; print evidence to stdout as JSON |
| `sync` | Sync sparse index with the Phase 03 active generation |
| `validate` | Check index health; return 0 if clean, 3 if stale |
| `benchmark` | Run B04-01..B04-04 benchmarks; write report JSON |

Global flags: `--config <path>`, `--top-k N`, `--filters <JSON>`,
`--json` (machine-readable), `--verbose`.

Exit codes: 0 OK, 2 usage/config error, 3 data/integrity error,
4 index unavailable, 5 resource limit.

---

## 22. Phase 05 output contract

The Phase 04 output contract consumed by Phase 05 grounded generation:

- **Call**: `RetrievalService.retrieve(request: RetrievalRequest) → RetrievalResponse`
- **Evidence list**: `response.evidence: list[EvidenceItem]` — ordered by
  descending `rrf_score`; each item has complete provenance.
- **Context text**: `EvidenceItem.context_text` — parent-level text,
  up to `parent_budget_tokens` tokens, ready for prompt insertion.
- **Citations**: Phase 05 constructs citations from `EvidenceItem.source_uri`,
  `EvidenceItem.relative_path`, `EvidenceItem.section_titles`,
  `EvidenceItem.page_numbers` and `EvidenceItem.content_sha256`.
- **Abstention trigger**: if `len(response.evidence) == 0`, Phase 05
  shall abstain (no evidence found).
- **Stale warnings**: `response.diagnostics.warnings` lists any
  `ERR-RET-004` codes; Phase 05 may surface these to the user.
- **Phase boundary**: Phase 05 shall not call `SparseSyncService.sync()`,
  `BenchmarkRunner.run()`, or any indexing method; it only calls
  `RetrievalService.retrieve()`.

---

## 23. ADRs to record (docs/adr/)

- 0008: BM25 from first principles vs rank_bm25 (chosen: first principles
  for auditability and no new dependency).
- 0009: Custom SQLite inverted index vs Whoosh/Tantivy (chosen: SQLite for
  zero additional dependency, WAL consistency, incremental sync).
- 0010: RRF with equal weights vs score normalization (chosen: RRF to
  avoid cross-domain score comparison).
- 0011: Parent context expansion budget (2000 tokens, same tokenizer as
  Phase 03, non-truncating).
