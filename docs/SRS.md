# Software requirements
- FR-01: Establish reproducible configuration and workflow
- FR-02: Parse and version documents with provenance
- FR-03: Build CPU embeddings and persistent index
- FR-04: Fuse dense and BM25 retrieval and rerank
- FR-05: Generate cited answers and abstain without evidence
- FR-06: Validate filters and bounded decomposition
- FR-07: Route and execute allowlisted tools
- FR-08: Extract validated entities and edges
- FR-09: Retrieve bounded multi-hop evidence
- FR-10: Query Canada and synthetic data separately with coverage
- FR-11: Expose API and Streamlit UI with sources
- FR-12: Measure retrieval and answer quality and latency
- FR-13: Test injection, SSRF, uploads and tool restrictions
- FR-14: Document local deployment and reproducible CI
Targets (not results): recall@5 ≥90%, faithfulness ≥90%, citation validity 100%, abstention ≥95%, coverage ≥85%, zero critical security findings. Establish CPU latency baseline. Each phase must refine acceptance tests before implementation.

## FR-03 acceptance (Phase 03, delivered)
CPU MiniLM 384-dim embeddings, 26 parent / 32 child chunks over 14 eligible
dataset documents, version-aware ChromaDB index (cosine), persistent cache
(32 entries), idempotent repeat runs, reconciliation clean. See
.kiro/specs/03-embedding-and-indexing and docs/TRACEABILITY.md.

## FR-04 system requirements (Phase 04, delivered)

**FR-04-001 — Query validation:** Reject empty strings, whitespace-only strings, and
queries exceeding 512 Unicode code points (after strip); raise ERR-RET-001.

**FR-04-002 — Query normalization:** Lower-case and collapse whitespace; preserve
original in diagnostics.

**FR-04-003 — Configuration validation:** Accept top_k (1–50), rrf_k (10–200),
dense_weight (0.0–1.0), sparse_weight (0.0–1.0), parent_budget_tokens (100–4000);
reject out-of-range values with ERR-RET-002.

**FR-04-004 — Active collection:** Read active_generation_id from indexing_meta
(Phase 03 SQLite registry); raise ERR-RET-003 if absent.

**FR-04-005 — Query embedding:** Use SentenceTransformerProvider with same pinned
model, revision, dimension (384), and normalization as Phase 03
(all-MiniLM-L6-v2 @ 1110a243, CPU, L2-normalized); reject any fingerprint mismatch.

**FR-04-006 — ChromaDB query:** Call collection.query() read-only; never call
upsert, delete, get_or_create_collection or create_collection.

**FR-04-007 — Active-vector filtering:** Discard any chunk not in index_entries
(status='active') and indexed_document_versions (status='active').

**FR-04-008 — Stale-version exclusion:** Exclude chunks from documents whose
indexed version differs from the ingestion registry's current version; record
ERR-RET-004 diagnostic per excluded document.

**FR-04-009 — Dense candidate list:** Produce (child_chunk_id, cosine_distance)
ordered by ascending distance; dense rank = i+1.

**FR-04-010 — Sparse index storage:** Maintain custom inverted index in
data/databases/sparse_index.sqlite3 with tables: sparse_meta, sparse_documents,
sparse_terms, sparse_postings, sparse_statistics, sparse_sync_runs. Never
modify ingestion or indexing registries.

**FR-04-011 — BM25 tokenization:** Lower-case, strip punctuation (keep
hyphens between alphanumeric), split on whitespace, discard tokens length
< 2 or > 64. No stopword removal.

**FR-04-012 — Sparse index sync:** Incremental sync in a single SQLite transaction:
insert new active child chunks, update postings, remove retired chunks; record
each run in sparse_sync_runs.

**FR-04-013 — BM25 scoring:** Okapi BM25 with k1=1.5, b=0.75:
TF(t,d) = (freq(t,d)*(k1+1)) / (freq(t,d) + k1*(1-b+b*(|d|/avgdl)));
IDF(t) = ln((N-df(t)+0.5)/(df(t)+0.5)+1); BM25(q,d) = sum_t(IDF*TF).

**FR-04-014 — Sparse query:** Retrieve postings for query terms only; return
top-K by descending BM25 score, restricted to active child_chunk_ids.

**FR-04-015 — Stale-version exclusion for sparse:** Same policy as FR-04-008.

**FR-04-016 — Sparse candidate list:** Produce (child_chunk_id, bm25_score)
ordered by descending score; sparse rank = i+1.

**FR-04-017 — RRF fusion:** rrf_score(d) = dense_weight/(rrf_k+dense_rank)
+ sparse_weight/(rrf_k+sparse_rank); k=60, weights 1.0/1.0 by default; absent
rank contributes 0. Never compare or sum raw BM25 scores and cosine distances.

**FR-04-018 — Top-K selection:** Sort by descending rrf_score; tie-break by
ascending child_chunk_id (lexicographic); return top top_k.

**FR-04-019 — Filter allowlist:** Accept only: source_type, is_synthetic,
document_id, source_id; reject any other key with ERR-RET-005 before any DB access.

**FR-04-020 — Filter value validation:** source_type ∈ {public_summary, synthetic,
reference, external_market}; is_synthetic ∈ {True, False}; document_id/source_id
matching ^[A-Za-z0-9_-]{1,128}$.

**FR-04-021 — Filter application:** Validated filters passed as ChromaDB where
clause (dense) and SQL predicates with bound parameters (sparse).

**FR-04-022 — Injection prevention:** No filter value interpolated into SQL;
all sparse SQL uses parameterized statements.

**FR-04-023 — Parent lookup:** Load parent_chunks row by joining
child_chunks.parent_chunk_id → parent_chunks within same generation_id.

**FR-04-024 — Token budget:** Use SnapshotTokenizer to count cumulative parent
context tokens; stop at parent_budget_tokens (default 2000); never truncate a parent.

**FR-04-025 — Context ordering:** Multiple children sharing same parent: include
parent text once, ordered by parent sequence_number; deduplicate by parent_chunk_id.

**FR-04-026 — Context inclusion:** EvidenceItem.context_text = unmodified
ParentChunk.text from parent_chunks.payload.

**FR-04-027 — Citation metadata:** Every EvidenceItem carries: child_chunk_id,
parent_chunk_id, document_id, version_id, source_type, source_uri, relative_path,
section_titles, page_numbers, content_sha256, is_synthetic, license, publication_date.

**FR-04-028 — Score fields:** Every EvidenceItem carries: rrf_score, dense_rank
(int|None), sparse_rank (int|None), cosine_distance (float|None), bm25_score (float|None).

**FR-04-029 — Evidence deduplication:** Keep highest rrf_score for any duplicate
child_chunk_id.

**FR-04-030 — Source isolation:** synthetic documents flagged via is_synthetic=True;
retrieval layer never suppresses by source classification.

**FR-04-031 — Stage latency:** Record wall-clock ms for: embedding, dense_query,
sparse_query, fusion, parent_expansion, total in RetrievalDiagnostics.stage_latencies_ms.

**FR-04-032 — Retrieval event logging:** Persist structured JSON to
data/reports/retrieval/<run_id>.json; never log raw text or embeddings.

**FR-04-033 — Health check:** validate() confirms: active Phase 03 generation,
sparse index synchronized, Phase 03 reconciliation clean.

**Non-functional requirements (NFR-04-001..NFR-04-011):** CPU-only execution,
deterministic results (lexicographic tie-break), latency baseline recorded,
idempotent sync, parameterized SQL, full provenance traceability, injectable
Protocol interfaces, Phase 02/03 behavior preserved, offline CI, evaluation-data
isolation, no Phase 05 code.

**Coverage:** 86.11% on nrg_nexus.retrieval (required ≥85%). 308 tests pass,
5 skipped (3 actual_model, 2 pre-existing TD). 44/45 ACs pass; 1 partial
(AC-04-034, parent ordering minor deviation). 7 non-blocking review findings.

## FR-05 system requirements (Phase 05, delivered)

**FR-05-001 — Ollama connectivity:** Connect only to `http://127.0.0.1:11434`
(loopback constant `OLLAMA_BASE_URL`); raise ERR-GEN-001 if unreachable,
ERR-GEN-002 on HTTP error, ERR-GEN-003 on non-JSON body, ERR-GEN-004 on timeout.

**FR-05-002 — Loopback enforcement:** Reject any non-loopback `base_url` with
`ValueError` before any network call. No external Ollama instance accepted.

**FR-05-003 — Model identity:** Use `qwen3:4b` (Q4_K_M, 2.5 GB, Ollama ID
`359d7dd4bcda`). Record model name in `GenerationDiagnostics.model`.

**FR-05-004 — Inference parameters:** `num_ctx=4096`, `num_predict=512`,
`temperature=0.0`, `think=False`, `top_k=10`, `repeat_penalty=1`.

**FR-05-005 — Context budget — constants:** `NUM_CTX=4096`, `NUM_PREDICT=512`,
`SAFETY_MARGIN=256` → `INPUT_BUDGET=3328` tokens available for prompt input.

**FR-05-006 — Context budget — item selection:** Select evidence items by
descending `rrf_score` up to `INPUT_BUDGET` tokens (SnapshotTokenizer);
never split an item; record omitted count in diagnostics.

**FR-05-007 — Budget exhausted:** When no single item fits in `INPUT_BUDGET`,
raise `ERR-GEN-006`.

**FR-05-008 — Budget invariant:** Total estimated input tokens for selected
items ≤ `INPUT_BUDGET`.

**FR-05-009 — Prompt format:** Number evidence blocks as `[1]`, `[2]`, …, `[N]`.
Each block: `[i] child_chunk_id: <id>\n<context_text>`. Never include provenance
fields (source_uri, document_id, content_sha256, rrf_score) in the evidence block.

**FR-05-010 — Question prefix:** Append `Question: <query>` verbatim after the
evidence blocks.

**FR-05-011 — System prompt:** Include integer indices, required JSON keys
(`answer`, `citations`), and instruction to return `{"answer": null, "citations": []}`
when the question cannot be answered.

**FR-05-012 — Citation index parsing:** Parse each citation as a 1-based integer
index into the evidence list. Discard index 0, negative integers, out-of-range
indices (record ERR-GEN-008 warning per discarded item), and non-integer values
(record ERR-GEN-009 warning). Deduplicate: one `Citation` per unique index.

**FR-05-013 — Citation fields from application state:** Every `Citation` field
is copied from the corresponding `EvidenceItem` (application state). No field
is sourced from model text. No `model_stated_source` or similar field.

**FR-05-014 — Response parsing — happy path:** Parse model output as JSON;
strip markdown code fences. Return `answer` (str) and `citations` (list of int).

**FR-05-015 — Response parsing — null answer:** `{"answer": null, "citations": []}`
→ `answer=None`, `citations=[]`.

**FR-05-016 — Response parsing — empty string answer:** `{"answer": "", "citations": []}`
→ `answer=None`, `abstention_reason=ABSTAIN_MODEL_ABSTAINED`.

**FR-05-017 — Response parsing — missing keys:** Missing `answer` or `citations`
key → raise `ERR-GEN-005`.

**FR-05-018 — Out-of-range citation index:** Index beyond evidence list length →
discard with ERR-GEN-008 warning; do not raise.

**FR-05-019 — Answer length limit:** Answer string > 2048 characters → raise
`ERR-GEN-010`.

**FR-05-020 — Extractive support check:** At least one 50-character substring
of the answer must appear in the concatenated `context_text` of cited evidence.
Failure records `ERR-GEN-011` in diagnostics (non-blocking); answer is returned.

**FR-05-021 — Abstention — no evidence:** Empty `RetrievalResponse.evidence` →
`answer=None`, `abstention_reason=ABSTAIN_NO_EVIDENCE`. No Ollama call made.

**FR-05-022 — Abstention — model null:** Model returns `{"answer": null, ...}` →
`answer=None`, `abstention_reason=ABSTAIN_MODEL_ABSTAINED`.

**FR-05-023 — Abstention — schema failure:** Layer 1 JSON parse fails →
`answer=None`, `abstention_reason=ABSTAIN_SCHEMA_FAILURE`.

**FR-05-024 — Abstention — no citations:** All parsed citation indices discarded
→ `answer=None`, `abstention_reason=ABSTAIN_NO_CITATIONS`.

**FR-05-025 — GenerationResponse:** Frozen Pydantic v2 model; fields: `query`,
`answer` (str|None), `citations` (list[Citation]), `abstention_reason` (str|None),
`diagnostics` (GenerationDiagnostics). Fully JSON-serializable without custom encoders.

**FR-05-026 — GenerationDiagnostics:** Frozen Pydantic v2; fields: `run_id` (UUID4 str),
`retrieval_run_id`, `query_original`, `model`, `num_ctx`, `num_predict`,
`evidence_count_in`, `evidence_count_used`, `budget_omitted_count`,
`input_tokens_estimated`, `output_tokens_reported`, `stage_latencies_ms` (6 keys),
`grounding_failures`, `warnings`, `abstention_reason`. Never includes document content,
raw model output, or credentials.

**FR-05-027 — Citation schema:** Frozen Pydantic v2; fields: `child_chunk_id`,
`parent_chunk_id`, `document_id`, `version_id`, `source_id`, `source_type`,
`source_uri`, `relative_path`, `section_titles`, `page_numbers`, `content_sha256`,
`is_synthetic`, `license`, `publication_date`. All sourced from `EvidenceItem`.

**FR-05-028 — Stage latencies:** Record wall-clock ms for 6 stages in
`GenerationDiagnostics.stage_latencies_ms`: budget, prompt, ollama, parse,
grounding, citation.

**FR-05-029 — Observability report:** Write `data/reports/generation/<run_id>.json`
after each generation. Report contains only run_id, token counts, latency,
error codes, citation IDs. No raw document text or model output.

**FR-05-030 — Query validation:** Empty or whitespace-only query → raise ERR-GEN-007.

**FR-05-031 — CLI — generate subcommand:** `python -m nrg_nexus.generation.cli generate
--query "..."` runs retrieval then generation. `--json` flag emits JSON output.
Exits non-zero with ERR-GEN-001 when Ollama is unreachable.

**FR-05-032 — CLI — benchmark subcommand:** `python -m nrg_nexus.generation.cli benchmark`
reads `data/datasets/golden_questions.json`, runs generate for each question,
writes `data/reports/generation/benchmark_<timestamp>.json`.

**FR-05-033 — Diagnostic observability:** `GenerationDiagnostics.query_original` records
the query for observability; all other diagnostic fields are non-sensitive metadata.

**FR-05-034 — Citation integrity:** `Citation.content_sha256` matches the ingestion
registry's `SHA256` for the corresponding chunk. Verified in
`test_prompt_injection_actual`.

**FR-05-035 — Provider interface:** `OllamaProvider` protocol; `service.py` wires
`OllamaProvider` via dependency injection. No direct HTTP calls in service.py.

**FR-05-036 — No external network:** All Ollama calls use `OLLAMA_BASE_URL`
(`http://127.0.0.1:11434`). No other network endpoints called by generation code.

**Non-functional requirements (NFR-05-001..NFR-05-015):** Loopback-only network,
CPU-only execution, SnapshotTokenizer (no tiktoken), frozen Pydantic v2 models,
no provenance fields in prompt, no raw text in diagnostics, ruff 0 violations,
mypy 0 errors, unit tests with no live Ollama (555 pass offline), no evidence text
in reports, 85% coverage gate (achieved 92.16%).

**Coverage:** 92.16% on `nrg_nexus.generation` (required ≥85%). 555 CI tests pass,
5 skipped, 0 failed. 4 live Qwen3 integration tests pass (249 s). 52/55 ACs PASS,
3 PARTIAL (CLI timeout, non-blocking). ruff: 0. mypy: 0. Review verdict: APPROVED.
