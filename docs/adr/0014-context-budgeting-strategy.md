# ADR 0014 — Context budgeting strategy

Status: Accepted (Phase 05)

## Context

Qwen3 4B supports a maximum context length of 262 144 tokens (model spec).
Ollama allows setting `num_ctx` to control the working context window. The
Phase 05 service must decide:

1. What `num_ctx` value to use (the full 262 144 or a smaller value).
2. How to allocate the context window between input (evidence + query + system
   prompt) and output (generated answer).
3. How to enforce the allocation before the Ollama call (client-side) vs.
   relying on model-side truncation.
4. Whether to truncate evidence items to fit the budget or to skip whole items.

The Phase 04 retrieval service can return up to 10 `EvidenceItem` objects by
default (`top_k=10`), each with a `context_text` populated from parent chunks
(650–800 tokens per parent). Ten parents = approximately 7000 tokens of
evidence alone, which exceeds any reasonable budget when output tokens and
overhead are added.

## Decision

**Context window:** `num_ctx=4096` (not the model's full 262 144 capacity).

**Budget equation:**
```
num_ctx = 4096
num_predict = 512     (output budget)
safety_margin = 256   (system prompt + prompt structure overhead)
input_budget = num_ctx - num_predict - safety_margin
             = 4096 - 512 - 256
             = 3328 tokens
```

**Token counting:** Use `SnapshotTokenizer` from
`nrg_nexus.indexing.embeddings.sentence_transformer` (all-MiniLM-L6-v2
vocabulary). This tokenizer is already used in Phase 03 (chunking) and Phase 04
(parent budget enforcement), ensuring consistency.

**tiktoken is NOT used:** The project environment does not have `tiktoken`
installed (confirmed in spec exploration). Using `tiktoken` would require a
new dependency and vocabulary divergence from Phase 03/04.

**Selection algorithm:**
- Sort evidence items descending by `rrf_score`.
- Accumulate items until `sum(tokenizer.count(item.context_text)) > 3328`.
- When adding the next item would exceed the budget, **stop** (do not truncate
  the item).
- Include only whole items; never truncate mid-text.

**Zero-item failure:** If even the highest-ranked item exceeds 3328 tokens,
raise `GenerationError(ERR-GEN-006)`. This is a hard failure, not an
abstention, because it indicates either an upstream chunking error or a
pathological query.

**Deterministic enforcement:** The budget is enforced by the
`ContextBudgeter` class **before** the Ollama call. The model never sees a
prompt that would overflow `num_ctx`.

## Rationale

- **4096 instead of 262 144:** The model's full context window is massive; for
  a CPU PoC with single-turn factual questions, 4096 is sufficient. A smaller
  context reduces inference latency and memory usage. If Phase 05 needs more
  context, increase `num_ctx` with an ADR revision.
- **512 output tokens:** A single-turn factual answer rarely exceeds 512 tokens
  (approximately 400 words). This leaves 3328 tokens for evidence.
- **256 safety margin:** The system prompt + prompt structure (evidence block
  formatting, `Question:` prefix) consumes approximately 150–200 tokens. A
  256-token margin is conservative.
- **Never truncate items:** A truncated parent chunk mid-sentence produces
  incoherent evidence and breaks extractive support checking. Skipping whole
  items is safer; the lower-ranked evidence is simply omitted from the prompt.
- **SnapshotTokenizer over tiktoken:** Reusing Phase 03/04's tokenizer ensures
  that token counts are consistent across chunking, parent budget enforcement,
  and generation input budget enforcement. No new dependency is introduced.
- **Descending rrf_score order:** The highest-relevance items are included
  first; lower-ranked items are omitted if the budget is exhausted. This
  maximizes answer quality within the budget.
- **Client-side enforcement:** Relying on model-side truncation (letting Ollama
  silently truncate the prompt) would make testing non-deterministic and would
  not give the application control over what gets discarded. Client-side
  enforcement ensures that the application always knows exactly which evidence
  items are in the prompt and which are omitted.

## Consequences

- The `ContextBudgeter` returns a `selected_items` list that is a subset of the
  input `evidence_items`.
- `GenerationDiagnostics.budget_omitted_count` records how many items were
  excluded due to budget constraints.
- The 1-based citation index `N` in the model's output corresponds to
  `selected_items[N-1]`, not `evidence_items[N-1]`.
- If a query requires more than 3328 tokens of evidence to answer, the system
  will omit lower-ranked items and may abstain due to insufficient evidence.
  This is acceptable for Phase 05; query decomposition (Phase 06) is the remedy
  for multi-hop questions that need more evidence than fits in one prompt.
- If upstream chunking produces parent chunks > 3328 tokens (pathological), the
  system raises `ERR-GEN-006`. This is not expected in the Phase 03-chunked
  corpus (parent chunks are 650–800 tokens).
- Changing `num_ctx`, `num_predict`, or `safety_margin` requires updating this
  ADR and re-running acceptance tests.
