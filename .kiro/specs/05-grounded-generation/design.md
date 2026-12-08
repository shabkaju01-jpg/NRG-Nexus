# Design: Phase 05 — Grounded Generation

> **Stabilization note (2026-12-08):** This design document reflects the
> original Phase 05 implementation (specification commit 002dec7). Several
> design decisions were weakened or omitted relative to the master orchestration
> mandate. Supplemental requirements in `stabilization-requirements.md`
> (FR-05-S01..S11) prevail where they conflict with this document.
> Key changes from stabilization:
> - **Context budget (§ Context budgeting):** SnapshotTokenizer counts for
>   context_text only are superseded by FR-05-S01; a conservative UTF-8 +
>   special-token upper bound covering the complete serialized prompt is used,
>   compared against Ollama `prompt_eval_count`. ADR 0014 amended accordingly.
> - **Grounding layers (§ Grounding layers):** Layer 4 advisory behavior is
>   superseded by FR-05-S02; fail-closed extractive support replaces the
>   50-char advisory heuristic (retained as informational diagnostic only).
>   ADR 0016 amended accordingly.
> - **Ollama adapter (§ Module structure, § Ollama configuration):**
>   `providers/ollama.py` was identified as a duplicate; the single
>   authoritative adapter now targets `/api/generate`; `providers/ollama.py`
>   is a re-export. `think=False` is placed at the request top level, proven
>   by captured outbound payload. ADR 0017 records the consolidation decision.
> - **Phase 06 handoff contract:** Remains stable; `GenerationResponse` schema
>   is unchanged.

## Component architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│  nrg_nexus.generation                                               │
│                                                                     │
│  ┌────────────────┐    ┌─────────────────┐    ┌──────────────────┐ │
│  │  GenerationCLI │───▶│ GenerationService│───▶│  OllamaProvider  │ │
│  │  (cli.py)      │    │  (service.py)   │    │  (ollama.py)     │ │
│  └────────────────┘    └────────┬────────┘    └──────────────────┘ │
│                                 │                      │            │
│               ┌─────────────────┼──────────────────────┘            │
│               ▼                 ▼                                   │
│  ┌────────────────┐    ┌─────────────────┐    ┌──────────────────┐ │
│  │ ContextBudgeter│    │  PromptBuilder  │    │  ResponseParser  │ │
│  │  (budget.py)   │    │  (prompt.py)    │    │  (parser.py)     │ │
│  └────────────────┘    └─────────────────┘    └──────────────────┘ │
│               │                                        │            │
│               ▼                                        ▼            │
│  ┌────────────────┐                         ┌──────────────────┐   │
│  │ CitationMapper │                         │  GroundingChecker│   │
│  │  (citation.py) │                         │  (grounding.py)  │   │
│  └────────────────┘                         └──────────────────┘   │
│               │                                        │            │
│               └──────────────────┬─────────────────────┘            │
│                                  ▼                                  │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  GenerationObserver  (observability.py)                     │   │
│  │  Writes: data/reports/generation/generation_<run_id>.json   │   │
│  └─────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘

                 │
                 │ calls loopback HTTP only
                 ▼
         ┌──────────────────────────────┐
         │  Ollama  http://127.0.0.1:11434  │
         │  model: qwen3:4b              │
         │  num_ctx=4096, num_predict=512│
         │  temperature=0.0, think=False │
         └──────────────────────────────┘

                 ▲
                 │ RetrievalResponse
                 │ (read-only, passed in)
         ┌──────────────────────────────┐
         │  Phase 04 RetrievalService   │
         │  (nrg_nexus.retrieval)       │
         └──────────────────────────────┘
```

---

## Module structure

```
src/nrg_nexus/generation/
├── __init__.py
├── budget.py          # ContextBudgeter
├── citation.py        # CitationMapper, Citation model
├── cli.py             # generate and benchmark subcommands
├── config.py          # GenerationConfig (frozen Pydantic)
├── exceptions.py      # GenerationError, ErrorCode enum
├── grounding.py       # GroundingChecker (Layers 1–4)
├── models.py          # GenerationRequest, GenerationResponse,
│                      # GenerationDiagnostics
├── observability.py   # GenerationObserver
├── ollama.py          # OllamaProvider
├── parser.py          # ResponseParser
├── prompt.py          # PromptBuilder
└── service.py         # GenerationService
```

---

## Phase 04 integration contract

The generation service receives a `RetrievalResponse` from Phase 04. The
following field names are authoritative (read from
`src/nrg_nexus/retrieval/models.py`):

### `EvidenceItem` fields used by Phase 05

| Field | Type | Used for |
|-------|------|----------|
| `child_chunk_id` | `str` | Prompt serialization (FR-05-017); citation identity |
| `parent_chunk_id` | `str` | Citation.parent_chunk_id |
| `child_text` | `str` | Fallback if context_text absent (not used in normal path) |
| `context_text` | `str` | Evidence text in prompt (FR-05-017) |
| `rrf_score` | `float` | Budget ordering — descending (FR-05-009) |
| `dense_rank` | `int \| None` | Diagnostics only |
| `sparse_rank` | `int \| None` | Diagnostics only |
| `cosine_distance` | `float \| None` | Not used by generation |
| `bm25_score` | `float \| None` | Not used by generation |
| `document_id` | `str` | Citation.document_id |
| `version_id` | `str` | Citation.version_id |
| `source_id` | `str` | Citation.source_id |
| `source_type` | `SourceType` | Citation.source_type |
| `source_uri` | `str \| None` | Citation.source_uri |
| `relative_path` | `str` | Citation.relative_path |
| `section_titles` | `tuple[str, ...]` | Citation.section_titles |
| `page_numbers` | `tuple[int, ...]` | Citation.page_numbers |
| `content_sha256` | `SHA256` | Citation.content_sha256 |
| `is_synthetic` | `bool` | Citation.is_synthetic |
| `license` | `str \| None` | Citation.license |
| `publication_date` | `str \| None` | Citation.publication_date |

**Fields not sent to the model** (never serialized into the prompt):
`document_id`, `version_id`, `source_id`, `source_type`, `source_uri`,
`relative_path`, `section_titles`, `page_numbers`, `content_sha256`,
`is_synthetic`, `license`, `publication_date`, `rrf_score`, `dense_rank`,
`sparse_rank`, `cosine_distance`, `bm25_score`.

### `RetrievalResponse` fields used

| Field | Used for |
|-------|----------|
| `evidence` | The evidence item list (may be empty → FR-05-002) |
| `diagnostics.run_id` | Linked in `GenerationDiagnostics.retrieval_run_id` |

### Parent context expansion in Phase 04

`context_text` is set by `service.py` using `ParentContextExpander.expand()`.
`ParentContextExpander.expand()` returns `tuple[dict[str, str], list[str]]`
— a dict mapping `child_chunk_id → parent_text` and a list of warning strings.
The parameter controlling parent expansion is `request.parent_budget_tokens`
(type `int`, default 2000, range 100–4000 on `RetrievalRequest`). There is no
boolean `expand_parent_context` flag; expansion is always attempted unless the
budget is exhausted. When a parent is missing and the child is excluded,
`context_text` falls back to `chunk.text` in `service.py` (TD-020: open debt;
Phase 05 uses `context_text` as-is and does not re-implement expansion).

---

## Ollama configuration

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| `model` | `"qwen3:4b"` | The installed local model (Q4_K_M, 2.5 GB) |
| `num_ctx` | `4096` | Full context window; Qwen3 4B supports 262 144 but we cap at 4096 for PoC determinism |
| `num_predict` | `512` | Maximum output tokens; sufficient for single-turn factual answers |
| `temperature` | `0.0` | Deterministic sampling; `temperature=0.6` default is overridden |
| `think` | `False` | Disables chain-of-thought; `think default=true` on Qwen3; override required |
| `stream` | `False` | Single-response payload; no streaming |
| `base_url` | `http://127.0.0.1:11434` | IPv4 loopback constant; never configurable |
| Connect timeout | `5 s` | Fast fail when Ollama is not running |
| Inference timeout | `180 s` | Generous limit for CPU inference on Qwen3 4B |

The Qwen3 4B model's default parameters (`temperature=0.6`, `top_k=20`,
`top_p=0.95`, `repeat_penalty=1`, `think=true`) are all overridden by the
`/api/generate` request body. Only the parameters listed above are sent.

---

## Context budgeting

### Budget equation

```
num_ctx = 4096
num_predict = 512     (output tokens)
safety_margin = 256   (system prompt + prompt structure overhead)
input_budget = num_ctx - num_predict - safety_margin
             = 4096 - 512 - 256
             = 3328 tokens
```

### Token counting

Tokens are counted using `SnapshotTokenizer` from
`nrg_nexus.indexing.embeddings.sentence_transformer` (all-MiniLM-L6-v2
vocabulary). This tokenizer was used in Phase 03 for chunking and Phase 04
for parent budget enforcement; reusing it maintains consistency and avoids
any new dependency. `tiktoken` is **not** used (not installed; NFR-05-013).

The `SnapshotTokenizer.count(text: str) -> int` method returns the token count.

### Selection algorithm

```
Input: list[EvidenceItem] sorted descending by rrf_score
Output: list[EvidenceItem] where sum(count(item.context_text)) <= 3328

cumulative = 0
selected = []
for item in items_desc_rrf:
    tokens = tokenizer.count(item.context_text)
    if cumulative + tokens > 3328:
        omitted += 1
        continue          # never truncate; skip whole item
    selected.append(item)
    cumulative += tokens

if len(selected) == 0:
    raise GenerationError(ERR-GEN-006)
```

The 1-based index N in the prompt corresponds to `selected[N-1]`.

---

## Prompt design

### System prompt (fixed, not configurable)

```
You are a grounded answer generator for an energy data platform.
Answer ONLY from the provided evidence chunks.
Cite evidence by chunk index number (integer >= 1).
Respond with a JSON object with exactly two keys:
  "answer": a string containing your answer, or null if the evidence does not support the question,
  "citations": a list of integer chunk indices you used.
Do NOT include any text before or after the JSON object.
If the evidence does not answer the question, return {"answer": null, "citations": []}.
```

### Evidence serialization (per item)

```
[{N}] child_chunk_id: {item.child_chunk_id}
    text: {item.context_text}
```

No other fields are included. Provenance metadata is never shown to the model.

### Full prompt structure

```
<system_prompt>

Evidence:
[1] child_chunk_id: <id>
    text: <context_text>

[2] child_chunk_id: <id>
    text: <context_text>

...

Question: <query verbatim>
```

### Structured output schema

The model is instructed to emit exactly:

```json
{
  "answer": "<string or null>",
  "citations": [<int>, ...]
}
```

No additional keys are accepted. The `ResponseParser` extracts the first
valid JSON object from the response text, strips markdown code fences if
present, and validates the schema.

---

## Citation management

### Principle

**The authoritative citation map is built exclusively from application state.**
Only the integer index `N` from the model's `citations` list is used to look
up the `EvidenceItem` at `prompt_items[N-1]`. All provenance fields on the
`Citation` object come from that `EvidenceItem`. No field from the model's
text output is used to populate any `Citation` field.

### Citation model

```python
class Citation(BaseModel):
    model_config = ConfigDict(frozen=True)

    # From EvidenceItem (application state only)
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
```

### Validation rules

1. `1 <= N <= len(prompt_items)` — out-of-range indices are discarded with warning.
2. Non-integer values are discarded with warning.
3. Duplicates (same index cited twice) produce one `Citation`.
4. Zero valid citations after all discards → `ABSTAIN_NO_CITATIONS`.

---

## Grounding layers

### Layer 1 — Schema validation

Checks that the parsed JSON object has:
- key `"answer"` present, value is `str | None`
- key `"citations"` present, value is `list`

Failure: raise `GenerationError(ERR-GEN-005)`, record in `grounding_failures`,
set `abstention_reason=ABSTAIN_SCHEMA_FAILURE`.

### Layer 2 — Citation integrity

For each integer index in `citations`:
- Verify `1 <= index <= len(prompt_items)`
- Verify `prompt_items[index-1].child_chunk_id` exists in the original
  `RetrievalResponse.evidence` list (by identity of `child_chunk_id`)

Invalid indices are discarded (not raised). Count recorded in
`grounding_failures` as `ERR-GEN-008` per discard.

### Layer 3 — Deterministic checks

When `answer` is non-null:
- (a) `len(answer.strip()) > 0` — empty answer after strip is a schema failure
- (b) `len(answer) <= 2048` — over-length answer records `ERR-GEN-010`
- (c) `len(valid_citations) >= 1` — zero citations triggers `ABSTAIN_NO_CITATIONS`

### Layer 4 — Extractive support (advisory)

When `answer` is non-null and at least one citation is valid:
- Normalize answer and all `context_text` values: lowercase, collapse
  whitespace to single spaces.
- For each cited item's `context_text`, slide a 50-character window over
  the answer; if any 50-character substring is found in the context, the
  check passes.
- If no substring is found in any cited context, emit `ERR-GEN-011` in
  `warnings`. **Answer is not discarded.**

Rationale: Layer 4 is advisory because paraphrasing is legitimate; the model
may rephrase evidence without quoting it verbatim. A warning enables
monitoring without false rejections.

---

## Abstention policy

| Condition | `abstention_reason` | `answer` | `citations` |
|-----------|---------------------|----------|-------------|
| `evidence` list empty | `ABSTAIN_NO_EVIDENCE` | `None` | `[]` |
| Model returns `answer=null` | `ABSTAIN_MODEL_ABSTAINED` | `None` | `[]` |
| Model returns `answer=""` | `ABSTAIN_MODEL_ABSTAINED` | `None` | `[]` |
| Layer 1 schema failure | `ABSTAIN_SCHEMA_FAILURE` | `None` | `[]` |
| All citations invalid | `ABSTAIN_NO_CITATIONS` | `None` | `[]` |
| Normal answer | `None` | `str` | `list[Citation]` |

Abstention is not an error. It is a valid `GenerationResponse` with
`answer=None` and a non-null `abstention_reason`.

---

## Error taxonomy

| Code | Name | Trigger | Blocking |
|------|------|---------|---------|
| ERR-GEN-001 | OLLAMA_UNAVAILABLE | Ollama does not respond within 5 s connect timeout | Yes — raises GenerationError |
| ERR-GEN-002 | OLLAMA_HTTP_ERROR | Ollama HTTP status != 200 | Yes — raises GenerationError |
| ERR-GEN-003 | RESPONSE_PARSE_ERROR | Response body is not valid JSON | Yes — raises GenerationError |
| ERR-GEN-004 | INFERENCE_TIMEOUT | Inference exceeds 180 s | Yes — raises GenerationError |
| ERR-GEN-005 | SCHEMA_VALIDATION_FAILURE | JSON does not match expected schema | Yes — abstains |
| ERR-GEN-006 | BUDGET_EXHAUSTED | Zero evidence items fit in input budget | Yes — raises GenerationError |
| ERR-GEN-007 | QUERY_INVALID | Query fails Phase 04 QueryValidator | Yes — raises GenerationError |
| ERR-GEN-008 | CITATION_OUT_OF_RANGE | Model citation index > len(prompt_items) | No — discards index |
| ERR-GEN-009 | CITATION_NON_INTEGER | Model citation value is not an integer | No — discards value |
| ERR-GEN-010 | ANSWER_LENGTH_EXCEEDED | Answer length > 2048 characters | No — records in grounding_failures |
| ERR-GEN-011 | EXTRACTIVE_SUPPORT_MISSING | No 50-char substring overlap with citations | No — records in warnings |
| ERR-GEN-012 | NO_CITATIONS_AFTER_FILTER | All citation indices discarded | No — abstains ABSTAIN_NO_CITATIONS |
| ERR-GEN-013 | REPORT_WRITE_FAILURE | Cannot write generation report to disk | No — records in warnings |
| ERR-GEN-014 | RETRIEVAL_RUN_MISSING | RetrievalResponse has no diagnostics.run_id | No — uses empty string |
| ERR-GEN-015 | UNEXPECTED_MODEL_KEYS | JSON has keys beyond "answer" and "citations" | No — ignored, logged in warnings |
| ERR-GEN-016 | PROVIDER_CONFIG_INVALID | Attempt to construct OllamaProvider with non-loopback URL | Yes — raises ValueError |

---

## Data models

### `GenerationRequest`

```python
class GenerationRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    query: str
    retrieval_response: RetrievalResponse
```

### `GenerationResponse`

```python
class GenerationResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    query: str
    answer: str | None
    citations: list[Citation]
    abstention_reason: str | None
    diagnostics: GenerationDiagnostics
```

### `GenerationDiagnostics`

```python
class GenerationDiagnostics(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: str
    retrieval_run_id: str
    query_original: str
    model: str
    num_ctx: int
    num_predict: int
    evidence_count_in: int
    evidence_count_used: int
    budget_omitted_count: int
    input_tokens_estimated: int
    output_tokens_reported: int | None
    stage_latencies_ms: dict[str, float]
    grounding_failures: list[str]
    warnings: list[str]
    abstention_reason: str | None
```

### `Citation`

See citation model above.

---

## CLI interface specification

### `generate` subcommand

```
python -m nrg_nexus.generation.cli generate \
    --query "<text>" \
    [--top-k N]      \
    [--json]
```

**Behavior:**
1. Validate query using `QueryValidator` (FR-05-014/NFR-05-014).
2. Instantiate `RetrievalService` from default config, call `retrieve`.
3. Instantiate `GenerationService`, call `generate`.
4. Without `--json`: print human-readable output:
   - `Answer: <text>` or `ABSTAIN: <reason>`
   - `Citations:` section listing `child_chunk_id`, `relative_path`, `section_titles`
     for each citation.
5. With `--json`: print `GenerationResponse.model_dump_json(indent=2)`.
6. Exit 0 on success, non-zero on `GenerationError` (print error code to stderr).

**Defaults:** `--top-k 10` matches `RetrievalRequest` default.

### `benchmark` subcommand

```
python -m nrg_nexus.generation.cli benchmark \
    [--fixture PATH]   \
    [--variant all|GB05-01|GB05-02|GB05-03|GB05-04]
```

**Behavior:**
1. Load fixture (default: `data/evaluation/golden_questions.json`).
2. Filter to `answerable=true` questions.
3. For each variant, run `generate` for each question.
4. Collect per-question and aggregate metrics (see benchmark methodology in requirements.md).
5. Write JSON report to `data/reports/generation/benchmark_<timestamp>.json`.
6. Print aggregate summary to stdout.
7. Exit 0 always (benchmark failures are recorded, not raised).

---

## Phase 06 handoff contract

Phase 06 (query intelligence) will consume `GenerationService` as a downstream
service. The following contract is exposed:

### Public API surface

```python
# Entry point
class GenerationService:
    def generate(
        self,
        query: str,
        retrieval_response: RetrievalResponse,
    ) -> GenerationResponse: ...
```

### `GenerationResponse` fields Phase 06 may consume

| Field | Type | Stability |
|-------|------|-----------|
| `answer` | `str \| None` | Stable |
| `citations` | `list[Citation]` | Stable |
| `abstention_reason` | `str \| None` | Stable |
| `diagnostics.run_id` | `str` | Stable |
| `diagnostics.grounding_failures` | `list[str]` | Stable |
| `diagnostics.stage_latencies_ms` | `dict[str, float]` | Stable |

### `Citation` fields Phase 06 may consume

All fields listed in the Citation model above are stable. `content_sha256`
is the authoritative link back to the indexed chunk.

### Abstention contract

Phase 06 shall inspect `abstention_reason` before consuming `answer`. An
`answer=None` with non-null `abstention_reason` is a valid terminal state,
not an error. Phase 06 is responsible for routing abstentions (e.g., retry
with a different query decomposition).

### `ErrorCode` enum

Phase 06 shall catch `GenerationError` and read `exc.code` (a string matching
`ERR-GEN-NNN`). Phase 06 shall not depend on the integer value of the error code.

### Report location

Generation reports are written to `data/reports/generation/generation_<run_id>.json`.
Phase 06 observability may read these reports by `run_id` for chain-of-thought
diagnostics, but shall not write to them.
