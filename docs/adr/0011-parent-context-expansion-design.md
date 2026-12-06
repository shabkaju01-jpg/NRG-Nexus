# ADR 0011 — Parent context expansion design

Status: Accepted (Phase 04)

## Context

The Phase 03 index uses a parent-child chunking scheme: large parent chunks
(650–800 tokens) are subdivided into small child chunks (200 tokens, 35 overlap)
for embedding. ChromaDB and BM25 retrieve at the child chunk level for
precision; for grounded generation (Phase 05), larger context is needed.

The retrieval subsystem must decide:
1. What to include as `EvidenceItem.context_text` — the child text or the parent text.
2. How to bound the total context returned to avoid overflowing Phase 05's
   context window.
3. How to handle multiple child chunks sharing the same parent.

## Decision

**Include full parent text as `context_text` (FR-04-023, FR-04-026):**
For each child chunk in the top-K RRF results, load the corresponding
`parent_chunks` row from the Phase 03 indexing registry by joining
`child_chunks.parent_chunk_id → parent_chunks.parent_chunk_id` within
the same `generation_id`. Set `EvidenceItem.context_text` to the
unmodified `ParentChunk.text` field. The parent is never re-chunked or
truncated.

**Token budget (FR-04-024):**
Use `SnapshotTokenizer` (the same tokenizer snapshot from Phase 03) to
count tokens in parent texts. Accumulate parents in order of decreasing
`rrf_score` of the first child that references them. Stop adding parents
once the cumulative count reaches or would exceed `parent_budget_tokens`
(default 2000). The last included parent is not truncated.

**Parent deduplication (FR-04-025, FR-04-033):**
When multiple top-K children share the same parent, include that parent
text exactly once and assign it to both `EvidenceItem.context_text` values.
The parent text is retrieved once from the registry.

**Known deviation (AC-04-034, review finding F04-06):**
The spec requires ordering multiple distinct parents by ascending
`parent_chunk_id.sequence_number`. The implemented order uses the RRF score
of the first child that references each parent (highest score first). This
ensures the most relevant context appears first within the token budget but
deviates from document-order ordering. The deviation is MINOR and has no
test failure.

## Rationale

- **Full parent rather than child:** A 200-token child chunk is often too short
  for coherent answer generation. The 650–800 token parent provides enough
  surrounding context for Phase 05 to produce grounded, complete sentences.
- **SnapshotTokenizer reuse:** Using the same tokenizer as Phase 03 ensures
  token counts are consistent with the Phase 03 chunking; no model dependency
  is added.
- **Budget, not truncation:** Truncating a parent mid-sentence would produce
  incoherent context. The budget stops at whole parents; this is a known
  trade-off that may exclude lower-ranked context.
- **Deduplication:** When two adjacent child chunks share a parent, returning
  the parent twice would waste the token budget and confuse Phase 05 citation
  attribution. Deduplication is by `parent_chunk_id`.
- **2000-token default:** A 2000-token parent budget fits comfortably within
  the 4096-token Qwen3 4B context window alongside the query and system prompt,
  leaving room for the generated answer.

## Consequences

- `EvidenceItem.context_text` always contains the full parent text; never the
  child text alone and never a truncated parent.
- Items with the same `parent_chunk_id` share the same `context_text` value.
- Parent ordering within the evidence list may not match document order (F04-06,
  TD-006); Phase 05 should use `section_titles` and `page_numbers` for citation,
  not position in the evidence list.
- The `parent_budget_tokens` parameter (100–4000) can be tuned per request.
