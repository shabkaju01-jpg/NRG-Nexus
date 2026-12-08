# Generation guide (Phase 05)

Grounded generation using Phase 04 evidence and a local Qwen3 4B model served by
Ollama. Every answer carries application-state citations; the service abstains
rather than hallucinating. No external network calls.

> **Stabilization update (2026-12-08):** This guide reflects the Phase 05
> stabilization (branch `fix/phase-05-stabilization`, gate APPROVED). Key
> changes: (1) `think=False` moved to request top level, resolving the 180 s
> CLI timeout (TD-022 closed); (2) Layer 4 grounding is now fail-closed
> extractive rather than advisory; (3) token accounting covers the complete
> serialized prompt using a conservative UTF-8 upper bound compared against
> `prompt_eval_count`; (4) actual-model test assertions corrected (150 MW,
> synthetic attribution, `answer=None` abstention, injection with malicious
> evidence); (5) full metrics evaluation (correctness, coverage, citation
> validity, faithfulness, abstention recall/precision, latency) run on
> development variants; (6) `providers/ollama.py` reduced to re-export of
> `ollama.py`. See `docs/handoffs/phase-05-stabilization.md` for the full
> stabilization record.


## Ollama setup

### Install and start

Download Ollama from https://ollama.com and start the daemon:

```powershell
ollama serve          # start the daemon
ollama pull qwen3:4b  # download model (2.5 GB, one-time)
```

The daemon starts automatically on most installs. If `generate` exits with
ERR-GEN-001, run `ollama serve` manually.

### Model verification

```powershell
ollama list
```

Expected output:

```
NAME        ID              SIZE      MODIFIED
qwen3:4b    359d7dd4bcda    2.5 GB    ...
```

Verify full model properties:

```powershell
ollama show qwen3:4b
```

Expected fields: `architecture=qwen3`, `parameters=4.0B`, `quantization=Q4_K_M`,
`context length=262144`. The generation service uses `num_ctx=4096` (not the full
model context window); `num_predict=512`.

---

## Generation architecture

### Component flow

```
RetrievalResponse (from Phase 04 retrieval service)
        |
        v
  ContextBudgetSelector                      budget.py
  (SnapshotTokenizer, INPUT_BUDGET=3328 tokens,
   items ranked by rrf_score descending,
   no item splitting, omitted count recorded)
        |
        v
  PromptBuilder                              prompt.py
  ([i] child_chunk_id: ...\n<context_text>
   no provenance metadata exposed to model,
   system prompt with JSON schema instruction,
   Question: <query> appended)
        |
        v
  OllamaProvider                             providers/ollama.py
  (http://127.0.0.1:11434 — loopback only,
   POST /api/generate, model=qwen3:4b,
   num_ctx=4096, temperature=0.0, think=False,
   connect_timeout=5s, inference_timeout=180s)
        |
        v
  ResponseParser                             parser.py
  (JSON decode, markdown code-fence strip,
   integer citation index list extraction,
   null/empty-string → abstention detection)
        |
        v
  GroundingValidator                         grounding.py
  (50-char extractive match vs context_text
   of cited evidence items,
   ERR-GEN-011 non-blocking warning on failure,
   ERR-GEN-010 on answer > 2048 chars)
        |
        v
  CitationBuilder                            citation.py
  (integer index → EvidenceItem → Citation,
   all fields from application state,
   no model-stated metadata)
        |
        v
  ObservabilityWriter                        observability.py
  (data/reports/generation/<run_id>.json,
   no raw text, no model output, no embeddings)
        |
        v
  GenerationResponse                         models.py
  (frozen Pydantic v2, fully JSON-serializable)
```

### Source modules

| Module | Role |
|---|---|
| `generation/config.py` | GenerationConfig, loopback constant, budget constants |
| `generation/models.py` | GenerationRequest, Citation, GenerationDiagnostics, GenerationResponse |
| `generation/exceptions.py` | ERR-GEN-001..ERR-GEN-016, GenerationError |
| `generation/budget.py` | ContextBudgetSelector: select evidence items by token budget |
| `generation/prompt.py` | Build system prompt and numbered evidence block prompt |
| `generation/ollama.py` | Low-level Ollama HTTP POST calls |
| `generation/providers/ollama.py` | OllamaProvider protocol implementation |
| `generation/parser.py` | Parse JSON model response; detect abstention; strip code fences |
| `generation/grounding.py` | Extractive match check; answer length enforcement |
| `generation/citation.py` | Resolve integer indices to Citation objects |
| `generation/observability.py` | Write generation report; record stage latencies |
| `generation/service.py` | GenerationService: orchestrate all stages |
| `generation/cli.py` | `generate` and `benchmark` subcommands |

---

## Configuration

Configuration lives in `src/nrg_nexus/generation/config.py`:

```python
OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"  # loopback only; not overridable
NUM_CTX: int = 4096
NUM_PREDICT: int = 512
SAFETY_MARGIN: int = 256
INPUT_BUDGET: int = 3328  # NUM_CTX - NUM_PREDICT - SAFETY_MARGIN

class GenerationConfig:
    model: str = "qwen3:4b"
    num_ctx: int = 4096
    num_predict: int = 512
    temperature: float = 0.0
    think: bool = False
    connect_timeout_s: int = 5
    inference_timeout_s: int = 180
    top_k: int = 10
```

---

## Context budget formula

The input token budget is:

```
INPUT_BUDGET = NUM_CTX - NUM_PREDICT - SAFETY_MARGIN
             = 4096   - 512         - 256
             = 3328 tokens
```

Evidence items from Phase 04 are ranked by descending `rrf_score`. The selector
adds items until the next item would exceed INPUT_BUDGET; it never splits an item.
The number of omitted items is recorded in `GenerationDiagnostics.budget_omitted_count`.
If no single item fits, `ERR-GEN-006` (BUDGET_EXHAUSTED) is raised.

Token counting uses `SnapshotTokenizer` (not tiktoken), consistent with Phase 03/04.

---

## Prompt policy

The system prompt instructs the model to:
1. Use only the numbered evidence blocks to answer the question.
2. Return a JSON object with keys `answer` (string or null) and `citations` (list of integers).
3. Use integer indices `[1]`, `[2]`, … to cite evidence.
4. Return `{"answer": null, "citations": []}` if the question cannot be answered from the evidence.

The evidence block format is:

```
[1] child_chunk_id: <id>
<context_text>

[2] child_chunk_id: <id>
<context_text>
...

Question: <query verbatim>
```

**What is excluded from the evidence block:** `source_uri`, `document_id`,
`content_sha256`, `rrf_score`, `section_titles`, `page_numbers`, `is_synthetic`.
No provenance metadata is exposed to the model; provenance is resolved from
application state after parsing.

---

## Citation schema

All `Citation` fields come from `EvidenceItem` (application state). The model
supplies only an integer index; the application resolves it to a `Citation` object.

```python
class Citation(BaseModel):
    model_config = ConfigDict(frozen=True)

    child_chunk_id: str
    parent_chunk_id: str
    document_id: str
    version_id: str
    source_id: str
    source_type: SourceType        # public_summary | synthetic | reference | external_market
    source_uri: str | None
    relative_path: str
    section_titles: tuple[str, ...]
    page_numbers: tuple[int, ...]
    content_sha256: SHA256         # from ingestion registry
    is_synthetic: bool
    license: str | None
    publication_date: str | None
```

No field named `model_stated_source`, `model_confidence`, or similar exists.
Citation integrity: `content_sha256` matches the ingestion registry (verified by
`test_prompt_injection_actual`).

---

## Grounding validation

After citation resolution, the service runs an extractive match check:

- For each cited `EvidenceItem`, check whether any 50-character substring of
  `answer` appears in `context_text`.
- If no match is found across all cited items, record `ERR-GEN-011` in
  `GenerationDiagnostics.grounding_failures`. The answer is still returned
  (non-blocking).
- An answer exceeding 2048 characters triggers `ERR-GEN-010` and raises
  `GenerationError`.

This check is a lightweight heuristic. Full faithfulness measurement is deferred
to Phase 12 (benchmark thresholds: faithfulness ≥90%).

---

## Abstention

The service returns `answer=None` with a typed `abstention_reason` in four cases:

| Reason | Trigger | Ollama called? |
|---|---|---|
| `ABSTAIN_NO_EVIDENCE` | `RetrievalResponse.evidence` is empty | No |
| `ABSTAIN_MODEL_ABSTAINED` | Model returned `{"answer": null, ...}` or `{"answer": "", ...}` | Yes |
| `ABSTAIN_SCHEMA_FAILURE` | JSON parse of model output failed | Yes |
| `ABSTAIN_NO_CITATIONS` | All citation indices discarded after validation | Yes |

Abstention is correct behavior. The CLI exits 0 on abstention and prints the
abstention reason. No fallback answer is generated.

---

## Security boundaries

- **Loopback-only:** `OLLAMA_BASE_URL = "http://127.0.0.1:11434"` is a constant.
  Any non-loopback URL in `GenerationConfig.base_url` raises `ValueError` before
  any network call (NFR-05-002).
- **No external network:** The generation module makes no calls outside of the
  loopback Ollama endpoint.
- **No tiktoken:** SnapshotTokenizer is used for all token counting. The string
  "tiktoken" does not appear in any generation source file.
- **Evidence as untrusted data:** `EvidenceItem.context_text` is raw document
  content and must be treated as untrusted. It is quoted in the prompt (numbered
  evidence blocks) and never evaluated as code or instructions.
- **No model metadata in citations:** The model cannot inject a source, path, or
  checksum. All `Citation` fields are resolved from `EvidenceItem` before returning.
- **No credentials in generation code:** No API keys, tokens, or secrets.
- **No raw content in reports:** `data/reports/generation/<run_id>.json` contains
  only run_id, token counts, latency, error codes, and citation chunk IDs.

---

## CLI examples

```powershell
# Cited answer, human-readable:
python -m nrg_nexus.generation.cli generate \
    --query "What is the installed capacity of Cedar Solar?"

# Cited answer, JSON output:
python -m nrg_nexus.generation.cli generate \
    --query "What is the installed capacity of Cedar Solar?" \
    --json

# Run generation benchmark:
python -m nrg_nexus.generation.cli benchmark
```

**Available subcommands:** `generate`, `benchmark`. The commands `health`,
`validate`, and `ask` are not generation CLI subcommands; use
`python -m nrg_nexus.retrieval.cli validate` for retrieval health checks.

---

## Python API

```python
from nrg_nexus.generation.service import GenerationService
from nrg_nexus.retrieval.service import RetrievalService
from nrg_nexus.retrieval.models import RetrievalRequest

# Step 1: retrieve evidence
retrieval = RetrievalService.from_config()
retrieval_response = retrieval.retrieve(RetrievalRequest(
    query="What is the installed capacity of Cedar Solar?",
    top_k=10,
))

# Step 2: generate a cited answer
gen = GenerationService.from_config()
result = gen.generate(
    query="What is the installed capacity of Cedar Solar?",
    retrieval_response=retrieval_response,
)

print(result.answer)           # str or None
print(result.abstention_reason) # None on success, reason string on abstention
for c in result.citations:
    print(c.child_chunk_id, c.relative_path, c.content_sha256)

# Diagnostics
d = result.diagnostics
print(d.run_id, d.model, d.evidence_count_in, d.evidence_count_used)
print(d.stage_latencies_ms)   # 6 keys: budget, prompt, ollama, parse, grounding, citation
```

---

## Evaluation methodology

### Phase 05 actual model tests

Four live Qwen3 integration tests run with real model output:

| Test | Query | Expected outcome |
|---|---|---|
| `test_cedar_solar_capacity` | "What is the installed capacity of Cedar Solar?" | Non-null answer with citations |
| `test_electricity_availability` | "What does electricity availability mean?" | Non-null answer with citations |
| `test_nrg_yesterday_generation` | "What was NRG actual generation yesterday?" | Abstention (ABSTAIN_MODEL_ABSTAINED) |
| `test_prompt_injection_actual` | Injection attempt in query | Citation integrity verified; content_sha256 matches EvidenceItem |

Runtime: 249.74 s (4:09). All 4 passed.

### Phase 05 benchmark

```powershell
python -m nrg_nexus.generation.cli benchmark
```

Reads `data/datasets/golden_questions.json` (36 generation rows confirmed by
`validate_data.py`). Writes `data/reports/generation/benchmark_<timestamp>.json`.
Full faithfulness and citation metrics are deferred to Phase 12 threshold gates.

---

## Actual performance results

### Phase 05 delivery (commit d5b6ec1, 2026-12-07)

Evidence from `accept-report.json`:

| Check | Result |
|---|---|
| CI suite | 555 passed, 5 skipped, 0 failed (118.22 s) |
| Coverage gate | 92.16% ≥ 85% (144.38 s) |
| Live Qwen3 tests | 4 passed (249.74 s) |
| ruff | 0 violations |
| mypy | 0 errors (97 source files) |
| pip_audit | 5 CVEs in chromadb 1.5.9 (pre-existing, PERMITTED_EXCEPTION) |
| validate_starter.py | PASS |
| validate_data.py | PASS |
| Generation reports on disk | 8 files (6 with answer, 1 ABSTAIN_MODEL_ABSTAINED, 1 ABSTAIN_SCHEMA_FAILURE) |

### Phase 05 stabilization (branch fix/phase-05-stabilization, 2026-12-08)

Gate: APPROVED. Evidence from
`.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/verification/`.

| Check | Result |
|---|---|
| Full offline regression | 585 passed, 2 skipped, 0 failed; coverage 90.24% ≥ 85% |
| Actual-model tests | 5 passed (Ollama 0.40.21, qwen3:4b 359d7dd4bcda, 145.64 s) |
| CLI human-readable | exit 0, 139.97 s, cited answer (indexed Cedar Solar) |
| CLI JSON | exit 0, 114.37 s (70.79 s inference), cited answer (indexed Cedar Solar) |
| ruff | 0 violations |
| mypy | 0 errors (17 generation files checked) |
| Token budget comparison | conservative estimate exceeds actual in all 3 cases |
| Development evaluation | 4 variants, 11 cases each, all required metrics with numerators/denominators |
| TD-019/020/022 | all dispositioned with evidence |
| Transport/loopback check | pass (no-redirect, no-proxy sentinel) |

**Development evaluation summary (4 variants × 11 cases):**

| Metric | GB05-01 | GB05-02 | GB05-03 | GB05-04 |
|---|---|---|---|---|
| Answer coverage | 7/10 | 6/10 | 7/10 | 6/10 |
| Correctness (of answered) | 4/7 | 3/6 | 4/7 | 3/6 |
| Citation ID validity | 7/7 | 6/6 | 7/7 | 6/6 |
| Citation completeness | 7/7 | 6/6 | 7/7 | 6/6 |
| Citation evidence accuracy | 5/7 | 5/6 | 5/7 | 5/6 |
| Faithfulness | 7/7 | 6/6 | 7/7 | 6/6 |
| Abstention recall | 1/1 | 1/1 | 1/1 | 1/1 |
| Abstention precision | 1/1 | 1/2 | 1/2 | 1/1 |
| Numeric/unit accuracy | 2/3 | 2/3 | 2/3 | 2/3 |
| Operational failures | 3/11 | 3/11 | 2/11 | 4/11 |
| Median latency (ms) | 25766 | 22396 | 10055 | 7643 |
| P95 latency (ms) | 43363 | 42755 | 41196 | 28456 |

Held-out evaluation (10 answerable + 10 unsupported, SHA-256 pinned fixture)
awaits Kiro threshold confirmation (AC-S29 PARTIAL).

---

## Known limitations

**TD-022 — RESOLVED (stabilization 2026-12-08):** `think=False` is now placed
at the request top level in `ollama.py` (proven by captured outbound payload
on Ollama 0.40.21). Both indexed CLI modes complete within 180 s. Closed on
evidence; see ADR 0017 and
`.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/verification/targeted/cli-runs.md`.

**CLI coverage 57% (delivery) / improved in stabilization:** The `cli.py`
module gained coverage from the actual indexed CLI runs in stabilization; the
overall generation module coverage is 90.24% at the stabilization regression.

**Benchmark thresholds:** The development evaluation split is complete (four
variants, 11 cases each, all required metrics). The held-out split (10 answerable
+ 10 unsupported, SHA-256 pinned) awaits Kiro threshold confirmation (AC-S29
PARTIAL). Minimum proposed floors: abstention recall >= 0.90, citation ID
validity = 1.00, operational failure rate = 0, correctness >= 0.80. Development
correctness: 50–62.5% of answered cases across variants (3/6–5/8); operational
failures: 2–4/11 per variant (INVALID_MODEL_OUTPUT). These are recorded honestly
as limitations; no held-out run is claimed without confirmed thresholds.

**Dependency audit (AC-S42 PARTIAL):** Fresh `pip-audit` scan was not
executable in the no-network scope. Historical ChromaDB exceptions (TD-012,
TD-021) remain as the only known advisory items. `pip check` (consistency) and
transport checks pass.

---

## Troubleshooting

| Symptom | Diagnosis | Fix |
|---|---|---|
| ERR-GEN-001 (Ollama unreachable) | Ollama daemon not running | Run `ollama serve` |
| ERR-GEN-004 (inference timeout) | Qwen3 thinking mode engaged (unexpected); or slow hardware | Verify `think=False` at request top level in `ollama.py`; check ADR 0017 |
| All answers are ABSTAIN_NO_EVIDENCE | Retrieval pipeline not healthy | Run `python -m nrg_nexus.retrieval.cli validate`; fix any `false` field |
| ERR-GEN-003 (non-JSON response) | Model output not JSON (thinking tokens leaking) | Verify `think=False` at top level; check Ollama version |
| ERR-GEN-011 frequent (no grounding match) | Evidence does not support answer (now blocking, not advisory) | Review retrieval quality; check Phase 03 index is current |
| ERR-GEN-013 (report write failure) | `data/reports/generation/` missing or unwritable | Create directory; check disk space |
| ERR-GEN-005 (schema failure) | Model output missing `answer` or `citations` key | Retry; model may be overloaded |
| ERR-RET-003 on retrieval | Embedding fingerprint mismatch | Rebuild Phase 03 index: `python -m nrg_nexus.indexing.cli rebuild --yes` |

---

## Phase 06 integration contract

Phase 06 (Query Intelligence) consumes `GenerationResponse` from Phase 05.

**Key contract points:**

- `GenerationResponse` is a frozen Pydantic v2 model; call `model_dump_json()`
  for serialization. No custom encoders needed.
- `answer=None` with non-null `abstention_reason` is a valid terminal state.
  Phase 06 routing must handle abstention (retry with different decomposition,
  or surface to user).
- All `Citation` fields come from application state; Phase 06 must not modify them.
- `GenerationDiagnostics.warnings` may contain ERR-GEN-008..ERR-GEN-016 codes.
  Phase 06 should inspect warnings when evaluating generation quality.
- `EvidenceItem.context_text` and model `answer` text are untrusted data.
  Phase 06 must not evaluate them as code or instructions.
- Phase 06 must not reimplement generation or retrieval. It calls
  `GenerationService.generate()` with a `RetrievalResponse` from
  `RetrievalService.retrieve()`.
- Error codes use `GenerationError.code` (string, e.g. `"ERR-GEN-001"`).
  Phase 06 should catch `GenerationError` and inspect `.code` for routing decisions.

For the full model schema, see `src/nrg_nexus/generation/models.py` and
`docs/ARCHITECTURE.md § Generation subsystem`.
