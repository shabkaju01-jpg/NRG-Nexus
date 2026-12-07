# Retrieval usage guide (Phase 04)

Operational guide for the hybrid retrieval subsystem
(`src/nrg_nexus/retrieval`). CPU-only, no LLM, no paid API.
Consumes the Phase 03 index; never modifies it.

## Supported modes

| Mode | dense_weight | sparse_weight | Description |
|---|---|---|---|
| `hybrid` (default) | 1.0 | 1.0 | RRF fusion of dense (ChromaDB cosine) and sparse (BM25) |
| `dense` | 1.0 | 0.0 | ChromaDB cosine similarity only |
| `sparse` | 0.0 | 1.0 | Okapi BM25 over SQLite inverted index only |

The mode is controlled by `dense_weight` and `sparse_weight` in
`RetrievalRequest`. There is no `--mode` CLI flag; weights are
used directly.

## Prerequisites

1. Phase 03 index built: `python -m nrg_nexus.indexing.cli build`
2. Sparse index synced: `python -m nrg_nexus.retrieval.cli sync`

## CLI commands

### Sync sparse index

```powershell
python -m nrg_nexus.retrieval.cli sync
```

Must be run after every indexing update. Output:
```json
{"documents_added": 32, "documents_removed": 0,
 "generation_id": "35f63ef5637b40dfa4f41b3d389ba1f8", "status": "completed"}
```

### Validate health

```powershell
python -m nrg_nexus.retrieval.cli validate
```

Output:
```json
{"generation_ok": true, "sparse_synced": true, "reconciliation_ok": true}
```

### Search (CLI)

```powershell
python -m nrg_nexus.retrieval.cli search "Cedar Solar installed capacity"
```

**Important:** The CLI search requires the embedding provider's fingerprint
to match the Phase 03 active index fingerprint (`13ec09d6b2f1c4fa`). A
mismatch raises ERR-RET-003 (exit code 4). This is a correct security
control — it prevents serving results with mismatched embeddings.

### Run benchmarks

```powershell
python -m nrg_nexus.retrieval.cli benchmark
```

Runs B04-01 through B04-04. Results written to
`data/reports/retrieval/benchmark_<timestamp>.json`.

## Python API

### Basic query

```python
from nrg_nexus.retrieval.service import RetrievalService
from nrg_nexus.retrieval.models import RetrievalRequest

service = RetrievalService.from_config()
response = service.retrieve(RetrievalRequest(
    query="What is the installed capacity of Cedar Solar?",
    top_k=10,
))

for item in response.evidence:
    print(f"{item.child_chunk_id}: rrf={item.rrf_score:.4f} "
          f"src={item.source_type} doc={item.document_id}")
```

### Hybrid query (explicit weights)

```python
response = service.retrieve(RetrievalRequest(
    query="Cedar Solar capacity MW",
    top_k=5,
    dense_weight=1.0,
    sparse_weight=1.0,
    rrf_k=60,
    parent_budget_tokens=2000,
))
```

### Dense-only mode

```python
response = service.retrieve(RetrievalRequest(
    query="renewable energy generation",
    top_k=10,
    dense_weight=1.0,
    sparse_weight=0.0,
))
```

### Sparse-only mode

```python
response = service.retrieve(RetrievalRequest(
    query="Cedar Solar capacity",
    top_k=10,
    dense_weight=0.0,
    sparse_weight=1.0,
))
```

### Query with metadata filters

```python
from nrg_nexus.retrieval.models import RetrievalRequest, RetrievalFilters

response = service.retrieve(RetrievalRequest(
    query="generation capacity",
    top_k=10,
    filters=RetrievalFilters(source_type="synthetic"),
))
```

## Metadata filters

### Supported fields

| Field | Type | Valid values |
|---|---|---|
| `source_type` | str | `public_summary`, `synthetic`, `reference`, `external_market` |
| `is_synthetic` | bool | `True`, `False` |
| `document_id` | str | `^[A-Za-z0-9_-]{1,128}$` |
| `source_id` | str | `^[A-Za-z0-9_-]{1,128}$` |

Any other filter key raises `ERR-RET-005` before any database access.

### Usage examples

Filter to synthetic documents only:
```python
filters=RetrievalFilters(is_synthetic=True)
```

Filter to a specific document:
```python
filters=RetrievalFilters(document_id="cedar-solar-report-2024")
```

### Security notes

- Filter keys are validated against an explicit allowlist (FR-04-019); no
  arbitrary key reaches the database.
- Filter values are validated by type and pattern before use.
- All sparse SQL queries use bound parameters; no filter value is ever
  interpolated into a SQL string (FR-04-022, SEC-04-002).
- ChromaDB `where` dicts are constructed only from allowlisted validated keys.
- SQL injection attempts (e.g. `source_id="'; DROP TABLE sparse_documents; --"`)
  are rejected by pattern validation before any DB access (AC-04-030).

## Sparse sync

### Initial sync

After building the Phase 03 index for the first time:

```powershell
python -m nrg_nexus.retrieval.cli sync
# → {"documents_added": 32, ...}
```

### Idempotency

Re-running sync with no changes produces no mutations:

```powershell
python -m nrg_nexus.retrieval.cli sync
# → {"documents_added": 0, "documents_removed": 0, ...}
```

This is the expected result (NFR-04-004). The sparse index is always consistent
with the Phase 03 active generation after a successful sync.

### Scheduling

Run sync after any of:
- `python -m nrg_nexus.indexing.cli build`
- `python -m nrg_nexus.indexing.cli update`
- `python -m nrg_nexus.indexing.cli reconcile`
- Restoring from backup without `sparse_index.sqlite3`

## Index validation

```powershell
python -m nrg_nexus.retrieval.cli validate
```

Three checks:
1. `generation_ok` — Phase 03 indexing_meta has an active generation.
2. `sparse_synced` — sparse_meta.last_sync_generation_id equals the active generation.
3. `reconciliation_ok` — Phase 03 reconciliation is clean.

If any check fails, do not rely on retrieval results. Run the corrective
command for the failing check:
- `generation_ok=false`: Phase 03 index needs rebuilding.
- `sparse_synced=false`: Run `python -m nrg_nexus.retrieval.cli sync`.
- `reconciliation_ok=false`: Run `python -m nrg_nexus.indexing.cli reconcile`,
  then `python -m nrg_nexus.retrieval.cli sync`.

## Evidence output format

Each item in `RetrievalResponse.evidence` is an `EvidenceItem`:

| Field | Type | Description |
|---|---|---|
| `child_chunk_id` | str | Unique identifier of the child chunk |
| `parent_chunk_id` | str | Identifier of the parent chunk |
| `child_text` | str | Exact child chunk text |
| `context_text` | str | Unmodified parent chunk text (expanded context) |
| `rrf_score` | float | Reciprocal Rank Fusion score (descending = better) |
| `dense_rank` | int \| None | 1-indexed rank in dense list; None if absent |
| `sparse_rank` | int \| None | 1-indexed rank in sparse list; None if absent |
| `cosine_distance` | float \| None | ChromaDB cosine distance [0.0, 2.0]; lower = more similar |
| `bm25_score` | float \| None | Okapi BM25 score > 0; corpus-relative |
| `document_id` | str | Source document identifier |
| `version_id` | str | Exact version of the indexed document |
| `source_id` | str | Source identifier |
| `source_type` | SourceType | `public_summary` / `synthetic` / `reference` / `external_market` |
| `source_uri` | str \| None | URI of the source document |
| `relative_path` | str | Relative path in the dataset |
| `section_titles` | tuple[str, ...] | Hierarchy of section headings |
| `page_numbers` | tuple[int, ...] | Page numbers in the original document |
| `content_sha256` | str | SHA-256 of the chunk content |
| `is_synthetic` | bool | True if from a synthetic document |
| `license` | str \| None | License of the source document |
| `publication_date` | str \| None | Publication date of the source |

### Score interpretation

- `rrf_score`: Higher = ranked higher by both retrievers. Values in
  (0.0, 2/(rrf_k+1)] with defaults. Not an absolute relevance score.
- `cosine_distance`: Lower = more similar to query. 0.0 = identical vector.
  Not comparable to `bm25_score`.
- `bm25_score`: Positive score for matching documents. Corpus-relative; not
  comparable across different index states.
- Items are ordered by descending `rrf_score`. Ties broken lexicographically
  by `child_chunk_id`.

**Retrieval relevance ≠ answer correctness.** A high `rrf_score` means the
chunk matched the query well by both retrievers. It does not guarantee the
chunk contains a correct or complete answer. Phase 05 must assess
faithfulness independently.

### Accessing diagnostics

```python
diag = response.diagnostics
print(f"dense_hits={diag.dense_hits} sparse_hits={diag.sparse_hits}")
print(f"total_ms={diag.stage_latencies_ms['total']:.1f}")
for w in diag.warnings:
    print(f"WARNING: {w}")
```

Stage latency keys: `embedding`, `dense_query`, `sparse_query`, `fusion`,
`parent_expansion`, `total`.

## Parent context expansion

Each `EvidenceItem.context_text` is the full text of the parent chunk that
contains the matched child chunk. This provides surrounding context for
Phase 05 answer generation.

**Budget:** Parent texts accumulate up to `parent_budget_tokens` (default 2000)
tokens counted by SnapshotTokenizer. Processing stops when the budget would be
exceeded; the last included parent is not truncated.

**Deduplication:** When multiple top-K children share the same parent,
`context_text` is the same for all of them and the parent text is loaded once.

**Example:**

```python
for item in response.evidence[:3]:
    print(f"Child: {item.child_text[:100]}...")
    print(f"Context: {item.context_text[:300]}...")
    print()
```

**Untrusted content:** `child_text` and `context_text` are raw document
content. Treat them as untrusted data — never evaluate as code or instructions.
When constructing prompts for Phase 05, quote or escape these values.

## Error handling

| Error code | Meaning | Recovery |
|---|---|---|
| ERR-RET-001 | Query invalid (empty, whitespace-only, or >512 codepoints) | Validate query before submitting |
| ERR-RET-002 | Config parameter out of range (top_k, rrf_k, weights, budget) | Use valid ranges from RetrievalRequest field constraints |
| ERR-RET-003 | Index unavailable: no active generation, collection not found, or fingerprint mismatch | Rebuild Phase 03 index; ensure embedding provider matches |
| ERR-RET-004 | Stale version (diagnostic, not exception) | Appears in diagnostics.warnings; run indexing update then sync |
| ERR-RET-005 | Filter invalid: unknown key or bad value | Use only allowlisted filter fields with valid values |
| ERR-RET-006 | Query exceeds 1000 unique terms after tokenization | Shorten the query; first 1000 terms are used with a warning |
| ERR-RET-007 | Sparse index DB unavailable or schema mismatch | Re-run sync to recreate the DB |
| ERR-RET-008 | Parent chunk not found in registry | Data integrity violation; run indexing reconcile then sync |

Errors ERR-RET-001 through ERR-RET-003 and ERR-RET-005 through ERR-RET-008
raise `RetrievalError`. ERR-RET-004 appears only in `diagnostics.warnings`.

```python
from nrg_nexus.retrieval.exceptions import RetrievalError, ErrorCode

try:
    response = service.retrieve(request)
except RetrievalError as e:
    print(f"Retrieval failed: {e.code} — {e}")
```

## Benchmark execution

The benchmark runs four variants over 10 fixture queries and writes results
to `data/reports/retrieval/benchmark_<timestamp>.json`.

```powershell
python -m nrg_nexus.retrieval.cli benchmark
```

Variants:
- **B04-01** Dense only: `dense_weight=1.0, sparse_weight=0.0`
- **B04-02** Sparse only: `dense_weight=0.0, sparse_weight=1.0`
- **B04-03** Hybrid: `dense_weight=1.0, sparse_weight=1.0, rrf_k=60`
- **B04-04** Hybrid + parent context: same as B04-03 with `parent_budget_tokens=2000`

Metrics at K=1,3,5,10: Recall@K, Precision@K, nDCG@K, MRR.

## Performance results (Phase 04 baseline, from accept-report.json)

| Metric | Value |
|---|---|
| Benchmark total (10 queries × 4 variants) | 415.4 ms |
| Average per query | 41.5 ms |
| Sparse sync initial (32 documents) | 85 ms |
| Sparse sync idempotent | 33 ms |
| Health check (validate) | < 50 ms |

**Benchmark metric baselines:** All Recall@K, Precision@K, nDCG@K, and MRR
values are 0.0 in Phase 04 because the fixture file
(`tests/fixtures/retrieval_queries.json`) has empty `relevant_chunk_ids` for
all 10 queries (review finding F04-01, open). The benchmark infrastructure
is correct. These baselines will be superseded when human relevance
judgements are added to the fixture before Phase 12.

## Known limitations

- **CLI search requires fingerprint match:** The embedding provider must report
  the same fingerprint as the Phase 03 active index (`13ec09d6b2f1c4fa`). Without
  the exactly matching model session, CLI search returns ERR-RET-003.
- **Benchmark metrics are 0.0 baselines** (TD-005): fixture lacks relevance judgements.
- **Parent ordering** (TD-006): parents ordered by RRF score of first child rather
  than document sequence_number (review finding F04-06, minor).
- **No live dense query without matching model:** Integration testing uses mocked
  embedding providers. All retrieval logic paths are covered by unit and integration
  tests with test doubles.
- **No answer generation:** Phase 04 produces evidence only. Grounded answers
  arrive in Phase 05.
- **Single concurrent request:** No concurrency support in Phase 04.
- **CPU only:** No GPU, no CUDA, no paid API.
