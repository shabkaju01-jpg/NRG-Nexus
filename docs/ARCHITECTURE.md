# Architecture
Streamlit â†’ FastAPI â†’ router â†’ hybrid retrieval (Chroma/BM25/RRF), NetworkX graph or DuckDB tools â†’ evidence fusion â†’ Ollama Qwen3 4B â†’ citation validation. SQLite document registry delivered (Phase 02); embedding and vector indexing delivered (Phase 03). CPU MiniLM 384 dimensions, 200-token child chunks (35 overlap), 4096 context, one concurrent request. No arbitrary SQL or shell. Localhost only until authentication is designed. Public, synthetic and Canada data isolated. Neo4j optional later.
Development: ChatGPT plans; Kiro specifies, creates branch, orchestrates, documents, commits, pushes and opens PR; Codex implements, tests, performs one consolidated review and verifies acceptance. No routine human review. Maximum three remediation attempts; stop on persistent blockers. Never force push, merge, bypass permissions, weaken tests or commit secrets. No automatic merge. Next phase waits for dependencies on main. Record evidence, not invented results.

## Indexing subsystem (Phase 03)

`src/nrg_nexus/indexing`: read-only Phase 02 registry adapter -> canonical
artifact reader and validation -> eligibility (success extraction status
only, approved source types) -> structure-aware parent chunking (650/800
tokens) -> token-aware child chunking (200 tokens, overlap 35) with
deterministic IDs and full provenance -> local
sentence-transformers/all-MiniLM-L6-v2 (revision 1110a243, 384-dim, CPU,
L2-normalized, offline after provisioning) with a persistent
input+fingerprint-keyed embedding cache -> version-aware staged
publication into ChromaDB (cosine, `data/indexes/chroma`) and the SQLite
indexing registry (`data/databases/indexing.sqlite3`), with
reconciliation, recovery, explicit rebuild, dry run and a CLI
(`python -m nrg_nexus.indexing.cli ...`). Decisions recorded in ADRs
0003-0007; usage in docs/INDEXING.md.

### Phase 04 output contract (retrieval consumes, never reimplements)

- Active collection: `nrg_nexus_<model_fingerprint>_v1` under
  `data/indexes/chroma`; active generation ID and model fingerprint come
  from `indexing_meta` (the SQLite indexing registry is the publication
  authority).
- Query embeddings MUST use the same pinned model, revision and
  normalization: 384 dimensions, cosine distance.
- Serve only `index_entries.status = 'active'` of the active generation;
  exclude retired, pending and staging vectors, and any document whose
  active indexed version differs from the ingestion registry's current
  version (such documents need reindexing).
- Resolve parent context via `parent_chunks` typed JSON payload by
  `parent_chunk_id`; citation metadata rides on the child payload:
  source_type, source_uri, relative_path, section_titles, page_numbers,
  content_sha256, is_synthetic, license, publication_date.
- Run `indexing reconcile` (or consume its status) before serving; the
  index must be free of missing or orphaned vectors.

## Retrieval subsystem (Phase 04)

`src/nrg_nexus/retrieval`: read-only Phase 03 registry and ChromaDB
adapters → query validation and normalization → dense retrieval (ChromaDB
cosine, read-only) → sparse retrieval (Okapi BM25, custom SQLite inverted
index at `data/databases/sparse_index.sqlite3`) → active-version filtering
(both paths) → RRF fusion (k=60, equal weights 1.0/1.0) → parent context
expansion (SnapshotTokenizer, budget 2000 tokens) → evidence provenance
annotation → RetrievalResponse. Decisions recorded in ADRs 0008–0012;
usage in docs/RETRIEVAL.md.

**Sparse index (Phase 04 internal state, gitignored):**
`data/databases/sparse_index.sqlite3` — 32 documents, 622 vocabulary terms,
2018 total tokens, avgdl=63.0625, synchronized from Phase 03 active generation
`35f63ef5637b40dfa4f41b3d389ba1f8`.

**Component flow:**

```
Phase 03 SQLite (indexing.sqlite3)  Phase 02 SQLite (documents.sqlite3)
       [read-only adapters]                 [read-only adapters]
              |                                    |
   IndexingRegistryReader           IngestionRegistryReader
              |                                    |
              +----------+   +--------------------+
                         v   v
              ActiveVersionValidator
                         |
           +-------------+-------------+
           |                           |
     DenseRetriever               SparseRetriever
     (ChromaDB query,              (BM25 SQLite,
      read-only,                    sparse_index.sqlite3)
      SentenceTransformerProvider)
           |                           |
     DenseCandidateList         SparseCandidateList
           |                           |
           +----------+----------------+
                      v
                  RRFFusion (k=60, w=1.0/1.0)
                      |
            FusedCandidateList
                      |
           ParentContextExpander
           (parent_chunks, SnapshotTokenizer, budget=2000)
                      |
            EvidenceBuilder
            (child_chunks.payload → ChildChunk)
                      |
            RetrievalResponse
```

### Phase 05 output contract (Phase 05 consumes, Phase 04 defines)

Phase 04 publishes the following typed contracts for Phase 05 grounded
generation to consume. Phase 05 must never reimplement retrieval.

**RetrievalResponse schema:**
```python
class RetrievalResponse(BaseModel):
    request: RetrievalRequest
    evidence: list[EvidenceItem]
    diagnostics: RetrievalDiagnostics
```

**EvidenceItem schema (all fields):**
```python
class EvidenceItem(BaseModel):
    # Identity
    child_chunk_id: str
    parent_chunk_id: str
    # Content
    child_text: str           # exact child chunk text from child_chunks.payload
    context_text: str         # unmodified ParentChunk.text (parent context)
    # Retrieval scores
    rrf_score: float          # Reciprocal Rank Fusion score
    dense_rank: int | None    # 1-indexed rank in dense list; None if absent
    sparse_rank: int | None   # 1-indexed rank in sparse list; None if absent
    cosine_distance: float | None   # ChromaDB cosine distance [0.0, 2.0]
    bm25_score: float | None        # Okapi BM25 score > 0
    # Provenance (from child_chunks.payload)
    document_id: str
    version_id: str
    source_id: str
    source_type: SourceType   # public_summary | synthetic | reference | external_market
    source_uri: str | None
    relative_path: str
    section_titles: tuple[str, ...]
    page_numbers: tuple[int, ...]
    content_sha256: SHA256
    is_synthetic: bool
    license: str | None
    publication_date: str | None
```

**SourceReference schema:**
```python
class SourceReference(BaseModel):
    document_id: str
    version_id: str
    source_type: SourceType
    source_uri: str | None
    relative_path: str
    is_synthetic: bool
    license: str | None
    publication_date: str | None
```

**Evidence ordering:** Items in `RetrievalResponse.evidence` are ordered by
descending `rrf_score`. Ties broken by ascending `child_chunk_id` (lexicographic).
This order is deterministic for a given query and unchanged index state.

**Score semantics:**
- `rrf_score`: Reciprocal Rank Fusion score = `dense_weight/(rrf_k+dense_rank)`
  + `sparse_weight/(rrf_k+sparse_rank)`. Higher = ranked higher by both retrievers.
  Values in range (0.0, 2/(rrf_k+1)] with defaults. Not an absolute relevance score.
- `cosine_distance`: ChromaDB cosine distance in [0.0, 2.0]. Lower = more similar.
  0.0 = identical vector. Not directly comparable to bm25_score.
- `bm25_score`: Okapi BM25 score > 0 for matching documents. Corpus-relative;
  not comparable across different index states.
- `dense_rank` / `sparse_rank`: 1-indexed positions in pre-fusion candidate lists.
  `None` means the item did not appear in that list.
- **Retrieval relevance ≠ answer correctness.** A high rrf_score means the chunk
  matched the query well according to both retrievers; it does not guarantee the
  chunk contains a correct or complete answer. Phase 05 must assess faithfulness
  independently.

**Empty-result behavior:** When no active chunks satisfy the query and filters,
`RetrievalResponse.evidence` is an empty list. `RetrievalDiagnostics` still
contains timing, hit counts (all 0), and any warning codes. Phase 05 must
handle empty evidence and abstain from answering rather than hallucinating.

**Consistency errors:** ERR-RET-004 (stale version) is recorded as a
diagnostic warning string in `RetrievalDiagnostics.warnings`, not raised as
an exception. Phase 05 should inspect `diagnostics.warnings` for excluded
documents. ERR-RET-003 (index unavailable or fingerprint mismatch) is raised
as a `RetrievalError` exception before any evidence is produced.

**Untrusted-content boundary:** `EvidenceItem.child_text` and
`EvidenceItem.context_text` are raw document content and must be treated as
untrusted data. Phase 05 must never evaluate this text as code or instructions.
Text containing instruction-like patterns should be quoted in prompts, not
executed. This boundary is enforced by the data governance policy in
FR-04 and NFR-04-010.

**Retrieval relevance ≠ answer correctness** (restated as a Phase 05 integration
requirement): The rrf_score and rank fields measure retrieval quality, not
factual accuracy. A document may rank highly for a query while containing
incorrect, outdated, or synthetically generated information. Phase 05
must implement faithfulness checking and abstention independently of
retrieval scores. Benchmark thresholds for faithfulness (≥90%) and
abstention (≥95%) are set in Phase 12.

## Generation subsystem (Phase 05)

`src/nrg_nexus/generation`: context budget selection (SnapshotTokenizer,
INPUT_BUDGET=3328) → prompt builder (numbered evidence blocks, no provenance
metadata) → Ollama provider (loopback-only, qwen3:4b, num_ctx=4096,
temperature=0.0, think=False) → response parser (JSON, code-fence strip,
null/empty-string abstention) → grounding validator (50-char extractive match)
→ citation builder (fields from EvidenceItem only, never model text) →
GenerationResponse (frozen Pydantic v2). Decisions in design.md; usage in
docs/GENERATION.md.

**Component flow:**

```
RetrievalResponse (from Phase 04)
        |
        v
  ContextBudgetSelector
  (SnapshotTokenizer, INPUT_BUDGET=3328,
   ranked by rrf_score, no item splitting)
        |
        v
  PromptBuilder
  ([i] child_chunk_id: ...\n<context_text>
   no provenance fields exposed to model)
        |
        v
  OllamaProvider
  (http://127.0.0.1:11434, loopback-only
   qwen3:4b Q4_K_M, num_ctx=4096,
   temperature=0.0, think=False,
   timeout=180s)
        |
        v
  ResponseParser
  (JSON decode, code-fence strip,
   integer index list, null/empty abstention)
        |
        v
  GroundingValidator
  (50-char extractive match vs context_text,
   ERR-GEN-011 non-blocking warning on failure)
        |
        v
  CitationBuilder
  (EvidenceItem fields → Citation;
   no model-stated metadata)
        |
        v
  ObservabilityWriter
  (data/reports/generation/<run_id>.json
   no raw text, no model output)
        |
        v
  GenerationResponse
```

**Generation config (from config.py):**

| Constant | Value | Note |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Loopback constant, not overridable |
| `NUM_CTX` | 4096 | Ollama context window |
| `NUM_PREDICT` | 512 | Max tokens the model outputs |
| `SAFETY_MARGIN` | 256 | Reserved overhead |
| `INPUT_BUDGET` | 3328 | `NUM_CTX - NUM_PREDICT - SAFETY_MARGIN` |
| `model` | `qwen3:4b` | Q4_K_M, ID `359d7dd4bcda` |
| `temperature` | 0.0 | Deterministic generation |
| `think` | `False` | Suppress Qwen3 reasoning mode |
| `connect_timeout_s` | 5 | |
| `inference_timeout_s` | 180 | |

**Model schemas (from generation/models.py):**

```python
class Citation(BaseModel):
    model_config = ConfigDict(frozen=True)
    # All fields sourced from EvidenceItem (application state only)
    child_chunk_id: str
    parent_chunk_id: str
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

class GenerationDiagnostics(BaseModel):
    model_config = ConfigDict(frozen=True)
    run_id: str               # UUID4
    retrieval_run_id: str
    query_original: str       # for observability (FR-05-033)
    model: str
    num_ctx: int
    num_predict: int
    evidence_count_in: int
    evidence_count_used: int
    budget_omitted_count: int
    input_tokens_estimated: int
    output_tokens_reported: int | None
    stage_latencies_ms: dict[str, float]   # 6 keys
    grounding_failures: list[str]
    warnings: list[str]
    abstention_reason: str | None

class GenerationResponse(BaseModel):
    model_config = ConfigDict(frozen=True)
    query: str
    answer: str | None
    citations: list[Citation]
    abstention_reason: str | None
    diagnostics: GenerationDiagnostics
```

### Phase 06 handoff contract (Phase 06 consumes, Phase 05 defines)

Phase 05 publishes the following typed contracts for Phase 06 (query intelligence)
to consume. Phase 06 must never reimplement generation or retrieval.

**GenerationResponse schema:** See model schemas above. All fields are frozen and
fully JSON-serializable via `model_dump_json()`.

**Abstention reasons (typed strings):**

| Value | Meaning |
|---|---|
| `ABSTAIN_NO_EVIDENCE` | Retrieval returned empty evidence list; Ollama not called |
| `ABSTAIN_MODEL_ABSTAINED` | Model returned `null` or empty answer |
| `ABSTAIN_SCHEMA_FAILURE` | JSON parse of model output failed |
| `ABSTAIN_NO_CITATIONS` | All citation indices invalid or out of range |

**Error codes (from generation/exceptions.py):**

| Code | Class | Meaning |
|---|---|---|
| ERR-GEN-001 | Blocking | Ollama unreachable |
| ERR-GEN-002 | Blocking | Ollama HTTP error |
| ERR-GEN-003 | Blocking | Non-JSON Ollama response |
| ERR-GEN-004 | Blocking | Inference timeout (180 s) |
| ERR-GEN-005 | Blocking | Schema validation failure (missing key) |
| ERR-GEN-006 | Blocking | Context budget exhausted (no item fits) |
| ERR-GEN-007 | Blocking | Invalid query (empty/whitespace) |
| ERR-GEN-008 | Diagnostic | Citation index out of range |
| ERR-GEN-009 | Diagnostic | Citation non-integer |
| ERR-GEN-010 | Diagnostic | Answer exceeds 2048 chars |
| ERR-GEN-011 | Diagnostic | Extractive grounding support missing |
| ERR-GEN-012 | Diagnostic | No citations after filtering |
| ERR-GEN-013 | Diagnostic | Report write failure |
| ERR-GEN-014 | Diagnostic | Retrieval run ID missing |
| ERR-GEN-015 | Diagnostic | Unexpected model output keys |
| ERR-GEN-016 | Diagnostic | Provider config invalid |

**Integration requirement for Phase 06:** The `GenerationResponse` is frozen and
JSON-serializable without custom encoders. Phase 06 may pass a `GenerationResponse`
directly to query decomposition and routing layers. Phase 06 must not modify
citation fields; the `Citation` model is frozen by design. The `diagnostics.warnings`
list may contain ERR-GEN-008..ERR-GEN-016 codes; Phase 06 should inspect warnings
when evaluating generation quality. `answer=None` with a non-null `abstention_reason`
is a valid terminal state; Phase 06 routing should handle abstention gracefully
(e.g. retry with a different query decomposition, or surface the abstention to the user).

**Untrusted-content boundary (restated for Phase 06):** `EvidenceItem.context_text`
and any answer text from the model must be treated as untrusted data by Phase 06.
The generation layer does not sanitize answer text beyond the 2048-character limit
and the extractive-match check. Phase 06 must not evaluate model answer text as code
or instructions.
