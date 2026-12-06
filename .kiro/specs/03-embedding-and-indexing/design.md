# Design: embedding-and-indexing

Specification-first design for the Phase 03 indexing subsystem. Anchored on
the merged Phase 02 implementation (PR #4, commit e3fad5a).

## 1. Component architecture

```
Phase 02 SQLite registry (data/databases/documents.sqlite3)
  |  IngestionRegistryAdapter (read-only)
  v
ArtifactReader -> EligibilityPolicy
  |
  v
ParentChunker (structure-aware) -> ChildChunker (token-aware)
  |  ChunkIdentity (deterministic) + provenance
  v
EmbeddingPipeline: CacheRepository (SQLite) + SentenceTransformerProvider
  |  EmbeddingValidator
  v
IndexManager (version-aware, staged writes)
  |                |
  v                v
ChunkRegistry   ChromaVectorStore
(SQLite)         (persistent, cosine)
  |________________|
         |
Reconciler -> Reporting -> CLI
```

Patterns: Adapter (Phase 02 registry, vector store), Strategy (chunking,
embedding provider), Repository (cache, chunk registry), Service layer
(IndexingService), explicit lifecycle state machine for index updates.

## 2. Package layout

```
src/nrg_nexus/indexing/
  __init__.py config.py models.py exceptions.py
  artifact_reader.py eligibility.py tokenizer.py
  chunking/{__init__,base,parent,child}.py
  embeddings/{__init__,base,sentence_transformer,fingerprint,validation,cache}.py
  vector_store/{__init__,base,chroma}.py
  registry.py versioning.py reconciliation.py service.py reporting.py cli.py
tests/{unit,integration,security}/indexing/ + tests/test_phase_03.py
```

## 3. Phase 02 input contract (actual, verified)

Import from `nrg_nexus.ingestion.models`: NormalizedDocument, ContentSegment,
SourceType, ExtractionStatus (frozen pydantic v1.0 schema; see
src/nrg_nexus/ingestion/models.py). Confirmed fields: identity
(document_id, source_id, version_id, version_number, content_sha256),
source metadata (title, source_type, source_uri, relative_path, file_format,
file_size_bytes, publication_date, source_version, license,
verification_status, is_synthetic), processing (parser_name, parser_version,
ingestion_config_fingerprint — 8-hex, ingested_at, ingestion_run_id,
extraction_status, warnings), content (normalized_text, content_segments,
text_length, page_count). Segment fields: segment_id, segment_type
(paragraph|heading|table_cell|page_break), sequence_number, page_number,
section_title, text.

Registry access: `DocumentRegistry` (data/databases/documents.sqlite3) via
list_documents(), get_current_version(), list_versions(), reconcile(). The
adapter opens the registry read-only (or a compatible read path) and must
not write. `document_versions.artifact_path` stores an ABSOLUTE
machine-local path (verified against the live registry). The ArtifactReader
therefore does NOT trust that string: it constructs the canonical artifact
path `processed_root/<document_id>/<version_id>.json` from registry identity
fields and repository-relative configuration, and accepts a stored path only
when its fully resolved, symlink/junction-expanded form canonically equals
that location. Any other stored path (different root, traversal component,
symlink or junction escape) is rejected with ARTIFACT_OUTSIDE_ROOT. This
preserves Phase 02 compatibility for the 14 existing records while blocking
injected or escaped paths.

Indexing introduces its own 8-hex indexing_config_fingerprint (chunking +
embedding + collection config), separate from the upstream
ingestion_config_fingerprint, which is preserved unchanged.

## 4. Chunking algorithms

### ParentChunker

Input: ordered content_segments (page_break treated as structural boundary,
not content). Walk segments; a heading starts a new section; paragraph
boundaries and (where practical) page boundaries are preferred break points.
Accumulate until adding the next segment would exceed parent_max_tokens
(800); emit parent when target (650) reached at a boundary. Short documents
produce one parent. Parent text joins segment texts with a single newline.
Parent record: page_numbers (complete set), section_titles (set), segment_ids,
token_count, text_sha256.

### ChildChunker

Within each parent, split segment text on paragraph boundaries first, then
sentences, then tokens, producing children of child_target_tokens (200,
allowed 180–220) with child_overlap_tokens (35, allowed 30–40, must be <
target). No empty/whitespace chunks; content preserved byte-exact (no
paraphrase); numbers, energy units and identifiers never mangled because
splitting only inserts boundaries. Child record: embedding_input_text (child
text, optionally with prepended section heading — the heading is derived
text, kept distinct from original child text), token_count of the final
embedding input including special tokens, segment_ids, pages, sections.

### Truncation prevention

The provider's effective max_seq_length is verified (256 for
all-MiniLM-L6-v2). The tokenizer counts the final embedding input
([CLS]...[SEP] included by the model's tokenizer). If a child's embedding
input exceeds the limit, the chunker re-splits deterministically before
embedding; the encoder is never allowed to silently truncate.

### Deterministic identity

parent_chunk_id = sha256("v1|" + version_id + "|" + chunking_config_fp + "|"
+ first_segment_id + "|" + str(parent_sequence))[:16]
child_chunk_id = sha256("v1|" + parent_chunk_id + "|" +
child_sequence)[16:32] — plus source position (segment span). Exact recipe
finalized in code and frozen by tests (same input+config ⇒ same IDs).

## 5. Model provisioning and provider

- Model: sentence-transformers/all-MiniLM-L6-v2, revision
  1110a243fdf4706b3f48f1d95db1a4f5529b4d41, safetensors, Apache-2.0.
- Provisioning: one-time `indexing provision-model` CLI command (or documented
  `python -m nrg_nexus.indexing.cli provision-model`) downloads the pinned
  revision to the local HF cache. Ordinary indexing sets
  local_files_only=true; missing model raises MODEL_NOT_AVAILABLE with
  provisioning instructions.
- Provider: SentenceTransformer(model, revision, device="cpu",
  trust_remote_code=False), one instance per process; encode with
  batch_size (16), normalize_embeddings=True, torch.inference_mode.
- Fingerprint: sha256 over canonical JSON of {model_name, resolved_revision,
  tokenizer class+hash of tokenizer.json, pooling config, normalization,
  dimension, sentence-transformers/transformers/torch versions}. Stored as
  16-hex prefix in records and collection metadata.

## 6. Embedding cache

SQLite at data/databases/embedding_cache.sqlite3 (repo-relative, gitignored).
Table embedding_cache: cache_key TEXT PK, embedding_input_sha256, model
fingerprint, dimension, normalization_policy, vector BLOB (float32 array, not
pickle), vector_sha256, created_at. cache_key = sha256(embedding_input_sha +
"|" + model_fingerprint). Hit requires: fingerprint match, shape (N,384),
finite, norm within tolerance, vector checksum match. Vector stored as
little-endian float32 bytes. Cache is shared across documents/sources — but
chunk, source and classification identity live in the chunk registry, never
in the cache (isolation by construction). Cache cleanup is a separate CLI
operation and never deletes active index records.

## 7. ChromaDB adapter

PersistentClient(path="data/indexes/chroma", settings with telemetry
disabled where supported by 1.5.x). get_or_create_collection(
name="{prefix}_v1" e.g. nrg_nexus_child_v1, metadata={
hnsw:space="cosine", index_schema_version, model_name, model_fingerprint,
dimension:384, chunking_config_fp, indexing_config_fp }). On reuse, existing
metadata is compared; incompatible (model/dimension/metric mismatch) raises
COLLECTION_INCOMPATIBLE. Vectors: ids = child_chunk_id, embeddings supplied
explicitly, documents = child text, metadatas = flat scalars only
(document_id, version_id, parent_chunk_id, source_id, source_type,
is_synthetic, model_fingerprint, index_generation_id,
indexing_config_fingerprint, page_first, sequence). Upserts are idempotent
in bounded batches (≤ 100). No nested values, no nulls in metadata.

## 8. Indexing registry schema (data/databases/indexing.sqlite3)

Tables (SQLite, WAL, single writer, parameterized SQL, schema_version in
`indexing_meta`):

- index_generations(generation_id PK, model_fingerprint,
  indexing_config_fp, collection_name, status: pending|staging|validated|
  active|retired|failed, created_at, activated_at)
- parent_chunks(parent_chunk_id PK, generation_id FK, document_id,
  version_id, sequence_number, text, token_count, segment_ids JSON,
  page_numbers JSON, section_titles JSON, chunking_config_fp, text_sha256,
  status)
- child_chunks(child_chunk_id PK, parent_chunk_id FK, document_id,
  version_id, sequence_number, text, embedding_input_text, token_count,
  embedding_input_sha256, segment_ids, page_numbers, section_titles,
  source_type, source_uri, relative_path, source_version,
  publication_date, verification_status, is_synthetic, license,
  content_sha256, chunking_config_fp, status)
- indexed_document_versions(document_id, version_id, generation_id,
  expected_child_count, actual_child_count, status: pending|staging|
  active|retired|failed, updated_at; PK(document_id, version_id))
- index_entries(child_chunk_id PK, document_id, version_id, generation_id,
  vector_id, status: pending|active|retired, indexed_at)
- indexing_runs(run_id PK, generation_id, started_at, completed_at, counts…,
  cache_hits, cache_misses, status)
- indexing_events(run_id, document_id, source_id, version_id, event_type,
  status, error_code, duration_ms)

Authoritative active state: `indexing_meta` key `active_generation_id`
plus per-document indexed active version rows. Retrieval (Phase 04)
consumes only active records.

## 9. Versioning protocol

Lifecycle: pending → staging → validated → active → retired; failed from
any pre-active state.

1. For an eligible current version: read + validate artifact (FR-03-002).
2. Unchanged check: active indexed version == current version AND generation
   model/config fingerprints unchanged ⇒ report unchanged, no model load.
3. Modified: build chunks, resolve/generate embeddings, write child rows and
   index_entries as staging under a new generation; expected vs actual
   counts validated; re-check upstream current version; then in one SQLite
   transaction: activate new entries, retire previous version entries
   (status=retired), delete/retire their Chroma vectors, update
   indexed_document_versions; mark active.
4. Failure anywhere before activation: staging rows retained for diagnosis
   or rolled back; previous active state untouched; document reported as
   requiring reindexing; active-version mismatch recorded (Phase 04 must
   not silently serve older indexed versions as latest).

Rebuild: `indexing rebuild` stages a fresh generation, validates, then
activates and retires the old generation; requires explicit --yes or config
authorization. Never auto-deletes a functioning index.

Deleted/withdrawn sources: an explicit `indexing sync` (or reconcile with
--prune) retires active vectors for documents no longer eligible in the
registry; file-access errors alone never infer deletion.

## 10. Consistency and failure recovery

SQLite and ChromaDB share no atomic transaction. The generation manifest in
SQLite is the publication authority; ChromaDB is follower state. Startup
reconciliation (and `indexing reconcile`): for each active entry, vector
must exist in Chroma (missing ⇒ INDEX_INCONSISTENT, repair by upsert from
cached/chunk data); orphaned Chroma IDs not backed by active registry rows ⇒
retired/removed; duplicates deduplicated. Partial upserts are detected via
count comparison and retried once, bounded. Stale-cleanup failure blocks
activation of the next document but not recovery. Concurrent writers are
excluded by a SQLite lock row; a second process gets REGISTRY_UNAVAILABLE-
style bounded busy error. Interrupted runs: stale `staging` generations
older than the run are failed at startup and their staged vectors retired.

## 11. Configuration

`IndexingConfig` pydantic model (mirrors IngestionConfig style: code
defaults, CLI overrides, optional config/indexing.json file):

```
enabled=true
chunking: strategy=parent_child, parent_target_tokens=650,
  parent_max_tokens=800, child_target_tokens=200 (180–220),
  child_overlap_tokens=35 (30–40), preserve_sections=true,
  preserve_page_references=true, prevent_silent_truncation=true
embedding: provider=sentence_transformers,
  model_name=sentence-transformers/all-MiniLM-L6-v2,
  model_revision=1110a243fdf4706b3f48f1d95db1a4f5529b4d41,
  dimension=384, device=cpu, batch_size=16, normalize_embeddings=true,
  trust_remote_code=false, local_files_only=true
cache: enabled=true, path=data/databases/embedding_cache.sqlite3
vector_store: provider=chromadb, path=data/indexes/chroma,
  collection_prefix=nrg_nexus, distance_metric=cosine
registry: path=data/databases/indexing.sqlite3
execution: max_workers=1, allow_partial_documents=false,
  allow_remote_sources=false, log_document_content=false
limits: max_documents_per_run=100, max_child_chunks_per_document=2000
```

Validation: ranges enforced (180–220, 30–40, overlap < target,
parent_max ≥ parent_target), path containment under repo, model in
allowlist {sentence-transformers/all-MiniLM-L6-v2}.

## 12. CLI

`python -m nrg_nexus.indexing.cli <command>` — commands: `plan` (dry-run
discovery + eligibility + chunk-count estimate, no model load), `build`
(initial index), `update` (incremental), `status`, `validate`
(collection/coverage checks), `reconcile [--prune]`, `rebuild --yes`,
`cache-status`, `provision-model`. Global flags: `--config <path>`,
`--dry-run` (no persistence of vectors, cache or registry), `--json`
(machine-readable), `--verbose`. Exit codes: 0 ok, 2 usage/config error,
3 data/integrity error, 4 index inconsistency, 5 resource limit. No
search/QA command.

## 13. Observability

Structured events (indexing_events table + JSONL run report at
data/reports/indexing/<run_id>.json): run_id, document_id, source_id,
version_id, model_fingerprint, generation_id, event_type, duration_ms,
status, error_code. Aggregates in IndexingReport (models.py): counts
(discovered, eligible, indexed, unchanged, skipped, failed), parent/child
chunk counts, embeddings generated, cache hits/misses + hit rate, vectors
written/retired, reconciliation status, durations, per-document outcomes.
Skipped-unchanged documents are never counted as cache hits unless a real
lookup occurred. No raw embeddings or document text logged.

## 14. Testing strategy

- Unit (tests/unit/indexing/): registry adapter, artifact reader, eligibility,
  tokenizer double, parent/child chunking incl. oversized segments, empty
  content, page/section refs, deterministic IDs, fingerprint, validation,
  cache key/hit/miss/invalidation, config validation, metadata conversion,
  report reconciliation. Fake deterministic embedding provider.
- Integration (tests/integration/indexing/): artifact→chunk conversion,
  full indexing with fake embeddings, real ChromaDB under tmp_path,
  restart persistence, initial build, unchanged re-run, new document,
  modified replacement, cache reuse across sources, incompatible collection,
  missing/orphan reconciliation, interrupted-write recovery (injected
  failure), failed replacement, rebuild, CLI, dry run.
- Security (tests/security/indexing/): traversal, absolute path, junction
  escape, identity mismatch, malformed artifacts, evaluation-data exclusion,
  unauthorized source, invalid model config, NaN/inf vectors, dimension
  mismatch, corrupt cache, SQL injection resistance, no sensitive logging.
- Actual-model smoke (tests/integration/indexing/test_model_smoke.py, marked
  `model` — skipped in ordinary CI, mandatory locally): CPU execution,
  tokenizer behavior, 256-token limit, 384 dims, normalization, batch,
  local reuse, offline load.
- Acceptance: tests/test_phase_03.py (FR-03-AC1) driving positive/negative
  acceptance assertions. Coverage ≥ 85% on nrg_nexus.indexing.

## 15. Phase 04 output contract (documentation, not implementation)

Published in docs/ARCHITECTURE.md §indexing and
src/nrg_nexus/indexing/__init__.py docstring: active collection name and
generation ID (from indexing_meta), model fingerprint and dimension
(query embeddings must come from the same model/revision/normalization),
cosine metric, active document-version policy (join child_chunks on
index_entries where status=active; exclude retired and non-committed),
stale-version exclusion (active indexed version must equal registry
current version; mismatch ⇒ needs reindex), parent context resolution
(parent_chunks by parent_chunk_id), citation metadata fields (source_type,
source_uri, relative_path, section_titles, page_numbers, content_sha256),
index health requirements (reconcile clean before serving).

## 16. ADRs to record (docs/adr/)

- 0003: Local embedding model selection (all-MiniLM-L6-v2 pinned revision).
- 0004: Parent-child chunking strategy and token budgets.
- 0005: ChromaDB persistent local store with explicit embeddings.
- 0006: Embedding cache identity (input+model fingerprint keys, float32 BLOB).
- 0007: SQLite-authoritative staged-write consistency and recovery protocol.
