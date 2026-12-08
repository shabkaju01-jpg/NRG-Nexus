# Requirements: Phase 05 — Grounded Generation

Phase 05 of the NRG Nexus Energy Intelligence Platform. Consumes the
`RetrievalResponse` produced by the Phase 04 hybrid retrieval service and
calls a locally-running Ollama instance (Qwen3 4B, loopback-only) to generate
a cited, grounded answer or an explicit abstention. CPU-only; no cloud APIs,
no GPU, no paid services.

References: docs/PRD.md, docs/SRS.md, docs/ARCHITECTURE.md,
.kiro/specs/04-hybrid-retrieval (upstream contract),
docs/handoffs/phase-04.md, docs/TECHNICAL_DEBT.md (TD-019, TD-020),
docs/adr/0013-ollama-provider-selection.md,
docs/adr/0014-context-budgeting-strategy.md,
docs/adr/0015-citation-integrity-approach.md,
docs/adr/0016-grounding-layer-design.md.

---

## Objective

When the Phase 04 retrieval service returns a `RetrievalResponse` for a valid
query, the Phase 05 generation service shall call a loopback Ollama instance
(model `qwen3:4b`), construct a token-budget-bounded prompt containing
serialized evidence, and return a `GenerationResponse` that either contains a
cited answer (with every citation traceable to a specific `EvidenceItem` in
the response) or an explicit abstention with a reason code — without
inventing facts, accepting model-supplied source metadata, or contacting any
remote network resource.

---

## Scope

**In scope** (`src/nrg_nexus/generation`):
Ollama provider (loopback HTTP client), context budget enforcer, evidence
serializer, prompt builder (system prompt + user prompt), structured output
parser, citation mapper (application-state-only, never trusts model output),
grounding validator (four layers), abstention evaluator, generation
observability (latency, token counts, error codes), generation CLI command
`python -m nrg_nexus.generation.cli generate`, generation benchmark runner
(GB05-01..GB05-04 baselines against `data/evaluation/golden_questions.json`),
and integration with the Phase 04 retrieval service.

**Out of scope** (phase boundary):
query routing and decomposition (Phase 06), agentic RAG tool calls
(Phase 07), knowledge-graph traversal (Phase 08–09), energy analytics
DuckDB queries (Phase 10), FastAPI / Streamlit UI (Phase 11), retrieval
quality gating (Phase 12), cloud LLM APIs, GPU execution, any paid service,
any remote network call, writing to or modifying Phase 02–04 registries,
re-chunking or re-indexing.

---

## User stories

- As a RAG engineer, I want the generation layer to cite only chunks present
  in the retrieval response so that every answer claim is traceable.
- As a data steward, I want the system to abstain rather than guess when no
  evidence supports the answer so that users are never misled by confabulation.
- As an operator, I want Ollama called only on loopback so that no query or
  evidence ever leaves the host machine.
- As a security engineer, I want all citation metadata sourced from
  application state (never from model output) so that prompt injection cannot
  forge provenance.
- As a QA engineer, I want all four grounding layers enforced so that schema
  violations, citation forgery, logical errors, and unsupported claims are
  caught before returning a response.
- As a developer, I want a CLI command and generation benchmark so that
  Phase 05 output can be tested end-to-end without a UI.

---

## Functional requirements

EARS phrasing: "When/While <trigger>, the system shall <response>."
Each FR maps to at least one AC; all ACs are enumerated in the acceptance
criteria section below.

### Generation service

**FR-05-001** — When `GenerationService.generate(query, response)` is called
with a valid query string and a `RetrievalResponse` containing at least one
`EvidenceItem`, the service shall construct a prompt, call the Ollama
`/api/generate` endpoint on `http://127.0.0.1:11434`, and return a
`GenerationResponse`.

**FR-05-002** — When the `RetrievalResponse.evidence` list is empty, the
service shall return a `GenerationResponse` with `answer=None`,
`abstention_reason=ABSTAIN_NO_EVIDENCE`, and `citations=[]` without calling
Ollama.

**FR-05-003** — When the generation service is instantiated, it shall verify
Ollama reachability by issuing a HEAD or GET to `http://127.0.0.1:11434/api/tags`
with a 5-second connect timeout; if the endpoint does not respond within the
timeout, the service shall raise `GenerationError(ERR-GEN-001)`.

**FR-05-004** — When the Ollama inference call exceeds 180 seconds, the service
shall raise `GenerationError(ERR-GEN-004)` and log the timeout event with the
`run_id`.

**FR-05-005** — When the Ollama HTTP response status is not 200, the service
shall raise `GenerationError(ERR-GEN-002)` with the HTTP status code.

**FR-05-006** — When the Ollama response body cannot be parsed as valid JSON,
the service shall raise `GenerationError(ERR-GEN-003)`.

**FR-05-007** — When the parsed Ollama response does not conform to the
expected structured output schema (see design), the service shall raise
`GenerationError(ERR-GEN-005)` (Layer 1 schema failure) and record it in
`GenerationDiagnostics.grounding_failures`.

### Context budget

**FR-05-008** — When building the prompt, the context budgeter shall enforce
the invariant: `input_tokens + output_tokens + safety_margin <= 4096`, where
`output_tokens = num_predict = 512` and `safety_margin = 256`. The effective
input budget is therefore `4096 − 512 − 256 = 3328` tokens.

**FR-05-009** — When serializing evidence items for the prompt, the context
budgeter shall count tokens using the same `SnapshotTokenizer` used by Phase 04
(all-MiniLM-L6-v2 vocabulary), include evidence items in descending `rrf_score`
order, and stop including further items once adding the next item would exceed
the input budget. It shall never truncate an individual item mid-text.

**FR-05-010** — When the token budget allows fewer evidence items than are
present in the `RetrievalResponse`, the budgeter shall record the number of
omitted items in `GenerationDiagnostics.budget_omitted_count` and emit a
warning in `GenerationDiagnostics.warnings`.

**FR-05-011** — When zero evidence items fit within the input budget (i.e.,
even the highest-scored item exceeds the input budget alone), the service
shall raise `GenerationError(ERR-GEN-006)`.

### Ollama configuration

**FR-05-012** — The Ollama provider shall call only `http://127.0.0.1:11434`
(IPv4 loopback, never hostname, never `0.0.0.0`, never an external address).
The URL shall be a constant, not a configurable parameter.

**FR-05-013** — The Ollama provider shall pass the following parameters on every
inference call: `model="qwen3:4b"`, `num_ctx=4096`, `num_predict=512`,
`temperature=0.0`, `think=False`. No other model parameters shall be passed
unless explicitly required by a specific FR.

**FR-05-014** — The Ollama provider shall pass `stream=False` to ensure a
single-response HTTP payload.

**FR-05-015** — The Ollama provider shall set HTTP connect timeout to 5 seconds
and read timeout to 180 seconds on every request.

### Prompt design

**FR-05-016** — The prompt builder shall prepend a fixed system prompt that
instructs the model to: answer only from the provided evidence, cite by chunk
index number (integer ≥ 1), emit a JSON object with keys `answer` (string or
null) and `citations` (list of integer chunk indices), and respond with
`answer=null` and `citations=[]` when the evidence does not support the query.

**FR-05-017** — The prompt builder shall serialize each included evidence item
as a numbered block with the format:

```
[N] child_chunk_id: <value>
    text: <context_text>
```

where N is the 1-based index of the item in the prompt (not the EvidenceItem
list position, which may differ after budget truncation), `child_chunk_id` is
taken directly from `EvidenceItem.child_chunk_id`, and `context_text` is taken
directly from `EvidenceItem.context_text`.

**FR-05-018** — The prompt builder shall append the user query verbatim after
all evidence blocks with the prefix `Question:`.

**FR-05-019** — The prompt builder shall not include any provenance metadata
(document_id, source_uri, section_titles, page_numbers, scores) in the
serialized evidence; provenance is added by the citation mapper from
application state only (FR-05-021).

### Citation management

**FR-05-020** — When the model returns a list of integer citation indices, the
citation mapper shall validate that each index N satisfies `1 <= N <= len(prompt_items)`
where `prompt_items` is the evidence items actually included in the prompt.
Any out-of-range index shall be discarded and the discard shall be recorded in
`GenerationDiagnostics.warnings`.

**FR-05-021** — The citation mapper shall build each `Citation` object by
looking up the `EvidenceItem` at position `N-1` in `prompt_items` and copying
these fields: `child_chunk_id`, `parent_chunk_id`, `document_id`, `version_id`,
`source_type`, `source_uri`, `relative_path`, `section_titles`, `page_numbers`,
`content_sha256`, `is_synthetic`, `license`, `publication_date`. No
model-output field other than the integer index is used.

**FR-05-022** — When the model returns non-integer values in the `citations`
list, those values shall be discarded and the discard recorded in
`GenerationDiagnostics.warnings`.

**FR-05-023** — The citation mapper shall deduplicate citations by
`child_chunk_id`; if the model references the same chunk index multiple times,
one `Citation` object is emitted.

### Structured output

**FR-05-024** — The generation service shall instruct the model (via system
prompt) to emit a JSON object with exactly two keys: `"answer"` (a string or
JSON null) and `"citations"` (an array of integers). No other output format
is accepted.

**FR-05-025** — When parsing model output, the service shall extract the first
valid JSON object from the response text using a JSON extraction procedure
(strip markdown code fences if present, then `json.loads`). If extraction
fails, it shall raise `GenerationError(ERR-GEN-003)`.

**FR-05-026** — When the extracted JSON `answer` is an empty string `""`, the
service shall treat it as a model abstention and set `answer=None`,
`abstention_reason=ABSTAIN_MODEL_ABSTAINED`.

### Grounding layers

**FR-05-027** — Layer 1 (Schema): after parsing, the service shall validate
that the JSON object has the required keys and types. Failure raises
`GenerationError(ERR-GEN-005)`.

**FR-05-028** — Layer 2 (Citation integrity): the service shall verify that
every citation index references a real evidence item in `prompt_items`. Any
unresolvable citation shall be discarded (not cause a hard failure) and the
count shall be recorded in `GenerationDiagnostics.grounding_failures`.

**FR-05-029** — Layer 3 (Deterministic checks): when the model returns a
non-null answer, the service shall perform the following deterministic checks
and, if any fail, record an `ERR-GEN-010` event in
`GenerationDiagnostics.grounding_failures`:
(a) the answer is a non-empty string,
(b) the answer length in characters is ≤ 2048,
(c) the number of distinct citations is ≥ 1 when answer is non-null.

**FR-05-030** — Layer 4 (Extractive support): when the model returns a
non-null answer and at least one citation resolves, the service shall verify
that at least one cited `EvidenceItem.context_text` contains a subsequence of
50 or more characters from the answer (case-insensitive, whitespace-
normalized). If the check fails, the service shall emit a
`GenerationDiagnostics.warnings` entry with code `ERR-GEN-011` but shall not
discard the answer. The Layer 4 check is advisory, not blocking.

### Abstention

**FR-05-031** — The generation service shall return an abstention (non-null
`abstention_reason`, `answer=None`, `citations=[]`) under any of these
conditions:
(a) `RetrievalResponse.evidence` is empty → `ABSTAIN_NO_EVIDENCE`,
(b) model returns `answer=null` → `ABSTAIN_MODEL_ABSTAINED`,
(c) model returns `answer=""` → `ABSTAIN_MODEL_ABSTAINED`,
(d) Layer 1 schema failure after retry exhausted → `ABSTAIN_SCHEMA_FAILURE`,
(e) all citations discarded (zero valid citations despite non-null answer) →
    `ABSTAIN_NO_CITATIONS`.

**FR-05-032** — When the model returns a non-null answer but all citation
indices are invalid or absent, the service shall discard the answer and return
`abstention_reason=ABSTAIN_NO_CITATIONS`.

### Observability

**FR-05-033** — The service shall record in `GenerationDiagnostics`:
`run_id` (UUID), `query_original`, `model`, `num_ctx`, `num_predict`,
`evidence_count_in` (total items in `RetrievalResponse.evidence`),
`evidence_count_used` (items included in prompt after budget),
`budget_omitted_count`, `input_tokens_estimated`, `output_tokens_reported`
(from Ollama `eval_count` field if present), `stage_latencies_ms` (dict with
keys `budget`, `prompt_build`, `inference`, `parse`, `grounding`, `total`),
`grounding_failures` (list of error codes as strings), `warnings` (list of
strings), `abstention_reason` (string or None).

**FR-05-034** — The generation service shall write each `GenerationResponse` as
a JSON report to `data/reports/generation/generation_<run_id>.json` using the
same pattern as Phase 04 retrieval observability.

### CLI

**FR-05-035** — The module `nrg_nexus.generation.cli` shall expose a `generate`
subcommand callable as `python -m nrg_nexus.generation.cli generate --query
"<text>" [--top-k N] [--json]`. When `--json` is not specified, the command
shall print the answer (or "ABSTAIN: <reason>") and citations to stdout in
human-readable form. When `--json` is specified, it shall print the full
`GenerationResponse` as JSON.

**FR-05-036** — The module `nrg_nexus.generation.cli` shall expose a `benchmark`
subcommand that runs the golden-question fixture at
`data/evaluation/golden_questions.json`, calls `generate` for each question
with `answerable=true`, records whether the answer is non-null, non-abstained,
and whether any citation is present, and writes a benchmark report to
`data/reports/generation/benchmark_<timestamp>.json`.

---

## Non-functional requirements

**NFR-05-001** — End-to-end latency (retrieval + generation) for a query that
fits within the 3328-token input budget shall not exceed 300 seconds on the
reference hardware (CPU-only, Ollama Qwen3 4B Q4_K_M, loopback).

**NFR-05-002** — The generation module shall not make any network call to any
address other than `http://127.0.0.1:11434`. All other outbound network
connections shall be absent from the module's code.

**NFR-05-003** — The generation module shall not write to or modify any Phase
02, 03, or 04 database or registry file.

**NFR-05-004** — Token budget enforcement shall ensure that `input_tokens +
output_tokens + safety_margin <= 4096` on every call, enforced deterministically
before the Ollama call, with no reliance on model-side context window handling.

**NFR-05-005** — The Ollama provider shall pass `temperature=0.0` and
`think=False` on every inference call to maximize determinism. Two calls with
the same prompt and evidence shall produce byte-identical JSON output from the
model (subject to Ollama version stability).

**NFR-05-006** — The generation module shall operate with no GPU dependency.
The only runtime dependency on a running service is the loopback Ollama process.

**NFR-05-007** — Source provenance (document_id, version_id, source_type,
source_uri, relative_path, section_titles, page_numbers, content_sha256) shall
be sourced exclusively from the `EvidenceItem` objects returned by Phase 04.
The model's text output shall never be used to populate any provenance field.

**NFR-05-008** — The generation module shall pass `python -m ruff check
src/nrg_nexus/generation tests/unit/generation tests/integration/generation
tests/acceptance` with zero violations.

**NFR-05-009** — The generation module shall pass `python -m mypy
src/nrg_nexus/generation` with zero errors.

**NFR-05-010** — All unit tests under `tests/unit/generation/` shall complete
without an active Ollama connection (Ollama calls shall be replaced by
`unittest.mock.patch`).

**NFR-05-011** — The generation service shall not log or write to disk the
content of any `EvidenceItem.context_text` or the constructed prompt. Only
metadata (run_id, latency, token counts, error codes) shall appear in log
output and report files. (Privacy: prevent evidence text leakage to logs.)

**NFR-05-012** — The generation benchmark report format shall be stable across
Phase 05; fields shall not be renamed or removed without an ADR.

**NFR-05-013** — The generation module shall not import or depend on `tiktoken`.
Token counting shall use the same `SnapshotTokenizer` (all-MiniLM-L6-v2
vocabulary) already present in Phase 04. (Rationale: tiktoken is not installed
in the project environment; see spec-validation-report.md.)

**NFR-05-014** — The generation module shall not accept or process queries
longer than 512 Unicode code points (enforced by reusing Phase 04's
`QueryValidator`).

**NFR-05-015** — The `GenerationResponse` model shall be a frozen Pydantic v2
`BaseModel` and shall be fully serializable to JSON without custom encoders.

---

## Acceptance criteria

Each AC maps to at least one FR. AC-05-001..055 are exhaustive.

### Ollama provider

**AC-05-001** — `OllamaProvider.__init__` with Ollama not reachable on
`http://127.0.0.1:11434` raises `GenerationError` with code `ERR-GEN-001`.
*(FR-05-003)*

**AC-05-002** — `OllamaProvider` sends requests exclusively to
`http://127.0.0.1:11434`; any attempt to construct the provider with a
different base URL raises `ValueError`. *(FR-05-012)*

**AC-05-003** — Every inference call includes `model="qwen3:4b"`,
`num_ctx=4096`, `num_predict=512`, `temperature=0.0`, `think=False`,
`stream=False`. *(FR-05-013, FR-05-014)*

**AC-05-004** — An Ollama HTTP 503 response raises `GenerationError` with code
`ERR-GEN-002`. *(FR-05-005)*

**AC-05-005** — An Ollama response with body `"not json"` raises
`GenerationError` with code `ERR-GEN-003`. *(FR-05-006)*

**AC-05-006** — An Ollama call that takes longer than 180 s raises
`GenerationError` with code `ERR-GEN-004`. Verified with mocked sleep/timeout.
*(FR-05-004)*

### Context budget

**AC-05-007** — `ContextBudgeter.select(evidence_items)` with items whose
cumulative token count exceeds 3328 returns a subset whose cumulative count
≤ 3328, in descending `rrf_score` order. *(FR-05-008, FR-05-009)*

**AC-05-008** — `ContextBudgeter.select` never splits an individual item; the
returned subset always contains whole items. *(FR-05-009)*

**AC-05-009** — When items are truncated, `budget_omitted_count` equals the
number of omitted items. *(FR-05-010)*

**AC-05-010** — When zero items fit in the budget, `select` raises
`GenerationError(ERR-GEN-006)`. *(FR-05-011)*

**AC-05-011** — `input_tokens_estimated + 512 + 256 <= 4096` holds for every
prompt produced by the system under normal conditions. *(FR-05-008, NFR-05-004)*

### Prompt builder

**AC-05-012** — `PromptBuilder.build(query, items)` returns a string where
the first item appears as `[1] child_chunk_id: <id>\n    text: <context_text>`.
*(FR-05-017)*

**AC-05-013** — The serialized evidence block does not contain `document_id`,
`source_uri`, `section_titles`, `page_numbers`, `rrf_score`, or any other
provenance or score field. *(FR-05-019)*

**AC-05-014** — The user query appears verbatim after all evidence blocks with
prefix `Question:`. *(FR-05-018)*

**AC-05-015** — The system prompt instructs the model to cite by integer index,
emit JSON with keys `answer` and `citations`, and return `answer=null` when
evidence is insufficient. *(FR-05-016)*

### Citation mapper

**AC-05-016** — `CitationMapper.map(citations_raw, prompt_items)` discards
index 0, negative indices, and indices > len(prompt_items), and records each
discard in warnings. *(FR-05-020)*

**AC-05-017** — Non-integer values in `citations_raw` are discarded and recorded
in warnings. *(FR-05-022)*

**AC-05-018** — Duplicate index references produce exactly one `Citation`
object for that chunk. *(FR-05-023)*

**AC-05-019** — Each `Citation` object's `document_id`, `version_id`,
`source_type`, `source_uri`, `relative_path`, `section_titles`, `page_numbers`,
`content_sha256`, `is_synthetic`, `license`, `publication_date` match the
corresponding `EvidenceItem` exactly. *(FR-05-021)*

**AC-05-020** — `Citation` does not contain any field that could only have come
from model text output (e.g., no `model_stated_source`, no `model_stated_date`).
*(FR-05-021, NFR-05-007)*

### Structured output parsing

**AC-05-021** — `ResponseParser.parse` correctly extracts `answer` and
`citations` from a JSON object returned verbatim by the model. *(FR-05-025)*

**AC-05-022** — `ResponseParser.parse` strips markdown code fences (` ```json `
and ` ``` `) before parsing. *(FR-05-025)*

**AC-05-023** — `ResponseParser.parse` on input `{"answer": null, "citations": []}`
returns answer=None, citations=[]. *(FR-05-024)*

**AC-05-024** — `ResponseParser.parse` on input `{"answer": "", "citations": []}`
returns answer=None with abstention_reason=ABSTAIN_MODEL_ABSTAINED. *(FR-05-026)*

**AC-05-025** — `ResponseParser.parse` on input missing the `answer` key raises
`GenerationError(ERR-GEN-005)`. *(FR-05-027)*

### Grounding layers

**AC-05-026** — Layer 1: a response object missing `citations` raises
`GenerationError(ERR-GEN-005)` and records it in `grounding_failures`.
*(FR-05-027)*

**AC-05-027** — Layer 2: citation index 7 when only 3 items are in
`prompt_items` is discarded and not raised as an exception. *(FR-05-028)*

**AC-05-028** — Layer 3: a non-null answer with zero valid citations triggers
`ABSTAIN_NO_CITATIONS` (not `ERR-GEN-010`); a non-null answer with citations
but answer length > 2048 records `ERR-GEN-010`. *(FR-05-029, FR-05-032)*

**AC-05-029** — Layer 4: when the answer contains a 50-character substring
present in a cited `context_text` (case-insensitive), no warning is emitted.
*(FR-05-030)*

**AC-05-030** — Layer 4: when no cited `context_text` contains a 50-character
substring from the answer, `ERR-GEN-011` appears in `warnings` but
`answer` is still returned. *(FR-05-030)*

### Abstention

**AC-05-031** — `GenerationService.generate` with an empty evidence list
returns `GenerationResponse` with `answer=None`,
`abstention_reason="ABSTAIN_NO_EVIDENCE"`, `citations=[]`, without calling
Ollama. *(FR-05-002, FR-05-031a)*

**AC-05-032** — Model returning `{"answer": null, "citations": []}` produces
`GenerationResponse` with `abstention_reason="ABSTAIN_MODEL_ABSTAINED"`.
*(FR-05-031b)*

**AC-05-033** — Model returning `{"answer": "", "citations": []}` produces
`GenerationResponse` with `abstention_reason="ABSTAIN_MODEL_ABSTAINED"`.
*(FR-05-031c)*

**AC-05-034** — When Layer 1 schema validation fails and no retry is configured,
the response has `abstention_reason="ABSTAIN_SCHEMA_FAILURE"`. *(FR-05-031d)*

**AC-05-035** — When a non-null answer has all citations discarded,
`abstention_reason="ABSTAIN_NO_CITATIONS"`. *(FR-05-031e, FR-05-032)*

### GenerationService integration

**AC-05-036** — `GenerationService.generate(query, retrieval_response)` with
mocked Ollama returning `{"answer": "Cedar Solar capacity is 150 MW.",
"citations": [1]}` returns a `GenerationResponse` with non-null `answer`,
one `Citation`, and no `abstention_reason`. *(FR-05-001)*

**AC-05-037** — `GenerationResponse.citations[0].child_chunk_id` matches
`prompt_items[0].child_chunk_id` from the retrieval response. *(FR-05-021)*

**AC-05-038** — `GenerationDiagnostics.stage_latencies_ms` contains keys
`budget`, `prompt_build`, `inference`, `parse`, `grounding`, `total`.
*(FR-05-033)*

**AC-05-039** — `GenerationDiagnostics.evidence_count_in` equals
`len(retrieval_response.evidence)`; `evidence_count_used` equals the number
of items in the prompt. *(FR-05-033)*

**AC-05-040** — The generation report JSON is written to
`data/reports/generation/generation_<run_id>.json` after a successful generate
call. *(FR-05-034)*

### CLI

**AC-05-041** — `python -m nrg_nexus.generation.cli generate --query "What is Cedar Solar installed capacity?" --json` exits 0 and prints a JSON object with keys `answer`, `citations`, `diagnostics` when Ollama is reachable and the index is healthy. *(FR-05-035)*

**AC-05-042** — `python -m nrg_nexus.generation.cli generate --query "..."` without `--json` prints a human-readable answer line and citation lines to stdout. *(FR-05-035)*

**AC-05-043** — `python -m nrg_nexus.generation.cli generate --query "..."` when Ollama is not reachable exits non-zero and prints `ERR-GEN-001` to stderr. *(FR-05-003, FR-05-035)*

**AC-05-044** — `python -m nrg_nexus.generation.cli benchmark` runs all
`answerable=true` questions from `data/evaluation/golden_questions.json` and
writes a JSON benchmark report to `data/reports/generation/`. *(FR-05-036)*

### Observability

**AC-05-045** — `GenerationDiagnostics.run_id` is a valid UUID4 string.
*(FR-05-033)*

**AC-05-046** — `GenerationDiagnostics.model` is `"qwen3:4b"`. *(FR-05-033)*

**AC-05-047** — `GenerationDiagnostics.warnings` is a list; it is non-empty
when items are budget-omitted or citations are discarded. *(FR-05-033)*

### NFR checks

**AC-05-048** — `python -m ruff check src/nrg_nexus/generation tests/unit/generation tests/integration/generation tests/acceptance` exits 0. *(NFR-05-008)*

**AC-05-049** — `python -m mypy src/nrg_nexus/generation` exits 0. *(NFR-05-009)*

**AC-05-050** — All tests under `tests/unit/generation/` pass without a live
Ollama connection (all HTTP calls mocked). *(NFR-05-010)*

**AC-05-051** — The generation module has no `import tiktoken` statement.
*(NFR-05-013)*

**AC-05-052** — `GenerationResponse` is a frozen Pydantic v2 `BaseModel` and
`.model_dump_json()` succeeds without error. *(NFR-05-015)*

**AC-05-053** — The constructed prompt does not contain `source_uri`,
`document_id`, `content_sha256`, or any `rrf_score`. *(NFR-05-007, FR-05-019)*

**AC-05-054** — `GenerationService.generate` does not make any HTTP call to
any address other than `http://127.0.0.1:11434`. *(NFR-05-002)*

**AC-05-055** — Integration test: `GenerationService.generate` with mocked
Ollama returning a valid schema-conformant response produces a
`GenerationResponse` whose `citations[*].content_sha256` matches the
`EvidenceItem.content_sha256` from the retrieval response. *(FR-05-021,
NFR-05-007)*

---

## Data governance

The generation module is a CPU-only, loopback-only processing layer. The
following data governance rules apply:

1. **No external data transmission.** Evidence text, queries, and answers
   shall not be transmitted to any address other than `http://127.0.0.1:11434`.
   This is enforced architecturally (loopback constant, no configurable base URL).

2. **Synthetic data isolation.** `EvidenceItem.is_synthetic` shall be
   propagated to `Citation.is_synthetic`. The generation benchmark shall not
   use synthetic-flagged items to claim factual accuracy.

3. **Report content.** Generation reports written to `data/reports/generation/`
   shall contain only metadata fields (`run_id`, token counts, latency,
   grounding status, citation IDs). They shall not contain `context_text`,
   prompt text, or raw model output.

4. **Provenance immutability.** Once a `Citation` is built from an `EvidenceItem`,
   its provenance fields (`document_id`, `version_id`, `content_sha256`) shall
   not be modified by any downstream caller.

5. **No registry writes.** The generation module shall not write to or read
   from any indexing, ingestion, or vector-store database. It reads only from
   in-memory `RetrievalResponse` objects passed as function arguments.

---

## Security requirements

1. **Loopback constraint.** The base URL `http://127.0.0.1:11434` is a module
   constant. No configuration file, environment variable, or function parameter
   can override it. This prevents SSRF attacks where malicious evidence text
   could contain a URL that redirects the Ollama call to an external host.

2. **No model-supplied metadata.** Citation provenance is populated exclusively
   from `EvidenceItem` application-state fields. The model's text output is used
   only to extract the integer citation indices and the answer string. This
   prevents prompt-injection attacks where model output forges a document_id
   or source_uri.

3. **Input length enforcement.** Queries are validated against a 512-codepoint
   limit (reusing Phase 04's `QueryValidator`) before the retrieval call.
   This limits the attack surface for adversarial query injection.

4. **Token budget enforcement.** The input budget is enforced deterministically
   before the Ollama call. This prevents evidence items from being crafted
   with large context_text values that overflow the context window and
   potentially cause unpredictable model behavior.

5. **Untrusted evidence content.** Evidence text (`EvidenceItem.context_text`)
   is treated as untrusted data per the AGENTS.md contract. It is serialized
   into the prompt as literal text and is never executed or eval'd.

6. **No secrets in reports.** Generation reports shall not contain API keys,
   passwords, or any credential. The module has no credentials to protect;
   this rule is stated for future phases that add authentication.

---

## Stabilization note (2026-12-08)

The following mandatory requirements were weakened or omitted in this document
(specification commit 002dec7) and are restored as supplemental FR-05-S01..S11
in `stabilization-requirements.md`. Historical IDs are unchanged; supplemental
requirements prevail where they conflict with weakened historical text.
See the full deviation register at
`.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/spec-deviation-register.md`.

| Deviation | Historical weakness | Restoring requirement |
|-----------|---------------------|-----------------------|
| D-01 | FR-05-008/009 count only context_text via MiniLM; no complete-prompt accounting; NFR-05-013 mandates MiniLM | FR-05-S01 |
| D-02 | FR-05-030 / ADR 0016 Layer 4 advisory and non-blocking; 50-char heuristic only | FR-05-S02 |
| D-03 | FR-05-031 abstention triggers incomplete; grounding failures ride along in answered response | FR-05-S08 |
| D-04 | No freshness/eligibility check; FR-05-002 handles only empty evidence | FR-05-S07 |
| D-05 | FR-05-020..023 / ADR 0015 answer-level citations only; single valid citation validates whole answer | FR-05-S03 |
| D-06 | FR-05-036 four-metric smoke benchmark; "No minimum thresholds" stated explicitly | FR-05-S06 |
| D-07 | No indexed-corpus E2E CLI requirement; CLI acceptance via service tests | FR-05-S04 / S05 / S11 |
| D-08 | Duplicate adapters; unverified think placement; no outbound-payload proof | FR-05-S04 |
| D-09 | No requirements for actual-model assertion semantics | FR-05-S05 |
| D-10 | TD-019/TD-020 dispositioned without mandated actual-model boundary verification | FR-05-S09 |
| D-11 | FR-05-033 requires query_original; NFR-05-011 scope excludes it | FR-05-S10 |
| D-12 | No stabilization verification procedure; 52/3 aggregate not reconciled | FR-05-S11 |

Stabilization verification completed 2026-12-08. All 12 deviations have
restoring requirements; none resolved by conformance to weakened text.
See `stabilization-verification.md` for verification duties and evidence layout.

---

## Benchmark methodology

The Phase 05 generation benchmark (GB05-01..GB05-04) uses
`data/evaluation/golden_questions.json` (25 questions, `answerable=true`,
`expected_route="hybrid"`).

**Variants:**

| ID | Description |
|----|-------------|
| GB05-01 | Dense-only retrieval (dense_weight=1.0, sparse_weight=0.0) + generation |
| GB05-02 | Sparse-only retrieval (dense_weight=0.0, sparse_weight=1.0) + generation |
| GB05-03 | Hybrid retrieval (default) + generation |
| GB05-04 | Hybrid retrieval + generation with top_k=5 |

**Metrics recorded per question:**
- `answered`: bool — answer is non-null and non-empty
- `abstained`: bool — abstention_reason is non-null
- `citation_count`: int — number of Citations returned
- `layer4_warning`: bool — ERR-GEN-011 appeared in warnings
- `latency_ms`: float — `diagnostics.stage_latencies_ms["total"]`

**Aggregate metrics per variant:**
- Answer rate: answered / total_answerable
- Abstention rate: abstained / total_answerable
- Mean citation count (answered questions only)
- Mean latency (ms)

**No minimum thresholds are set in Phase 05.** Minimum answer rate and
citation coverage thresholds are set in Phase 12 (evaluation and observability).

**Benchmark report format** (`data/reports/generation/benchmark_<timestamp>.json`):

```json
{
  "phase": "05",
  "timestamp": "<ISO-8601>",
  "fixture": "data/evaluation/golden_questions.json",
  "variants": {
    "GB05-01": { "answer_rate": 0.0, "abstention_rate": 0.0,
                 "mean_citation_count": 0.0, "mean_latency_ms": 0.0,
                 "results": [] },
    ...
  }
}
```

---

## Explicit exclusions (Phase 06+ scope)

The following capabilities are explicitly out of scope for Phase 05:

- **Query routing and decomposition** (Phase 06): selecting between analytics
  vs. hybrid retrieval paths, decomposing multi-hop questions.
- **Tool-calling and agentic loops** (Phase 07): multi-step reasoning, tool
  invocation, action planning.
- **Knowledge-graph traversal** (Phase 08–09): entity extraction, graph
  construction, graph-augmented retrieval.
- **Energy analytics DuckDB queries** (Phase 10): structured panel queries,
  aggregation over `data/raw/`.
- **FastAPI / Streamlit UI** (Phase 11): REST endpoints, interactive UI.
- **Retrieval quality gating** (Phase 12): minimum Recall/MRR thresholds.
- **Cloud LLM APIs**: OpenAI, Anthropic, Cohere, Google Vertex, etc.
- **GPU acceleration**: CUDA, ROCm, MPS, any GPU-dependent library.
- **Paid services**: any service requiring an API key or billing.
- **Remote Ollama**: connecting to Ollama on any host other than 127.0.0.1.
- **Streaming responses**: `stream=True` Ollama mode.
- **Multi-turn conversation**: the generation service handles single-turn only.
- **Answer re-ranking**: re-ranking of generated answers is a Phase 09 concern.
- **tiktoken**: not installed; token counting uses SnapshotTokenizer only.
