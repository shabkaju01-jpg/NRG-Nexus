# Tasks: Phase 05 — Grounded Generation

> **Stabilization note (2026-12-08):** Tasks T05-01..T05-28 reflect the
> original Phase 05 delivery. The stabilization run (branch
> `fix/phase-05-stabilization`) introduced additional work items for each
> deviation in the register (D-01..D-12); these are tracked as FR-05-S01..S11
> in `stabilization-requirements.md` and evidenced under
> `.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/`.
> Completed stabilization items:
> - **P05-01** (FR-05-S01): Conservative UTF-8 + special-token upper-bound
>   tokenizer replacing MiniLM-only counting; boundary condition tests pass.
> - **P05-02** (FR-05-S02): Fail-closed extractive support in `grounding.py`;
>   50-char heuristic retained as diagnostic only.
> - **P05-03** (FR-05-S03): Conservative extractive design implemented;
>   response contract versioned in `evidence/extractive-response-v1.md`.
> - **P05-04** (FR-05-S04): `providers/ollama.py` reduced to re-export;
>   `think=False` placed at request top level; outbound payload verified.
>   CLI `generate` completes in both modes against indexed corpus. TD-022
>   closed on evidence.
> - **P05-05** (FR-05-S05): Actual-model assertions corrected (150 MW,
>   synthetic attribution, `answer=None` abstention, injection with
>   malicious evidence).
> - **P05-06** (FR-05-S06): Full metrics evaluation (correctness, coverage,
>   citation validity, faithfulness, abstention recall/precision, latency);
>   development variants complete; held-out awaiting threshold confirmation.
> - **P05-07** (FR-05-S07): Evidence freshness/eligibility checks added.
> - **P05-08** (FR-05-S08): Fail-closed grounding; outcome taxonomy enforced.
> - **TD-019/020** (FR-05-S09): Boundary verification and fallback
>   distinction completed with actual evidence.
> - **Security** (FR-05-S10): Report redaction, loopback, transport checks pass.



Implementation tasks for Phase 05, ordered by dependency. Each task links to
FRs/ACs, lists expected files, and specifies test requirements.

---

## T05-01 — Error taxonomy and config models

Create the generation module structure, error codes, and configuration models.

**Linked FRs/ACs:** FR-05-003, FR-05-012, FR-05-013, NFR-05-013, NFR-05-015

**Files:**
- `src/nrg_nexus/generation/__init__.py`
- `src/nrg_nexus/generation/exceptions.py` — `GenerationError`, `ErrorCode` enum
  (ERR-GEN-001..016 as strings)
- `src/nrg_nexus/generation/config.py` — `GenerationConfig` (frozen Pydantic
  model) with OLLAMA_BASE_URL constant `http://127.0.0.1:11434`, num_ctx=4096,
  num_predict=512, temperature=0.0, think=False
- `src/nrg_nexus/generation/models.py` — `GenerationRequest`,
  `GenerationResponse`, `GenerationDiagnostics`, `Citation` (all frozen
  Pydantic v2 BaseModel)

**Tests:**
- `tests/unit/generation/test_config.py` — verify `GenerationConfig` defaults,
  frozen model, OLLAMA_BASE_URL is loopback
- `tests/unit/generation/test_models.py` — verify all models are frozen,
  `GenerationResponse.model_dump_json()` succeeds, `Citation` has all required
  fields

**Verify:** `python -m pytest tests/unit/generation/test_config.py
tests/unit/generation/test_models.py -v`

---

## T05-02 — Context budgeter

Implement token-budget-aware evidence item selection.

**Linked FRs/ACs:** FR-05-008, FR-05-009, FR-05-010, FR-05-011, AC-05-007..011

**Files:**
- `src/nrg_nexus/generation/budget.py` — `ContextBudgeter` class with
  `select(evidence_items: list[EvidenceItem]) -> tuple[list[EvidenceItem],
  int, list[str]]` returning (selected_items, omitted_count, warnings)

**Dependencies:**
- Reuses `SnapshotTokenizer` from `nrg_nexus.indexing.embeddings.sentence_transformer`
- Budget equation: input_budget = 4096 - 512 - 256 = 3328 tokens
- Sorts items descending by `rrf_score`, never truncates an individual item

**Tests:**
- `tests/unit/generation/test_budget.py` — test suite covering:
  - AC-05-007: selection with items exceeding budget returns subset ≤ 3328 tokens
  - AC-05-008: no item is split
  - AC-05-009: `omitted_count` equals number of dropped items
  - AC-05-010: zero items fitting raises `GenerationError(ERR-GEN-006)`
  - AC-05-011: verify `input_tokens_estimated + 512 + 256 <= 4096` on
    normal-case fixtures

**Verify:** `python -m pytest tests/unit/generation/test_budget.py -v`

---

## T05-03 — Prompt builder

Implement evidence serialization and prompt construction.

**Linked FRs/ACs:** FR-05-016, FR-05-017, FR-05-018, FR-05-019, AC-05-012..015

**Files:**
- `src/nrg_nexus/generation/prompt.py` — `PromptBuilder` class with
  `build(query: str, evidence_items: list[EvidenceItem]) -> str`

**Format:**
- Fixed system prompt (FR-05-016)
- Evidence blocks: `[N] child_chunk_id: <id>\n    text: <context_text>`
- User query: `Question: <query>`
- No provenance metadata in serialized evidence

**Tests:**
- `tests/unit/generation/test_prompt.py` — test suite covering:
  - AC-05-012: first item appears as `[1] child_chunk_id: ...`
  - AC-05-013: prompt does not contain `document_id`, `source_uri`, scores
  - AC-05-014: query appears with prefix `Question:`
  - AC-05-015: system prompt includes citation-by-index instruction, JSON
    schema, abstention instruction

**Verify:** `python -m pytest tests/unit/generation/test_prompt.py -v`

---

## T05-04 — Ollama provider

Implement loopback HTTP client for Ollama `/api/generate`.

**Linked FRs/ACs:** FR-05-001, FR-05-003, FR-05-004, FR-05-005, FR-05-006,
FR-05-012, FR-05-013, FR-05-014, FR-05-015, AC-05-001..006

**Files:**
- `src/nrg_nexus/generation/ollama.py` — `OllamaProvider` class with
  `generate(prompt: str) -> dict[str, Any]` returning parsed JSON response

**Configuration:**
- Base URL: `http://127.0.0.1:11434` (constant, not configurable)
- Request body: `model="qwen3:4b"`, `num_ctx=4096`, `num_predict=512`,
  `temperature=0.0`, `think=False`, `stream=False`, `prompt=<text>`
- Connect timeout: 5 s
- Read timeout: 180 s

**Error handling:**
- No response in 5 s → ERR-GEN-001
- HTTP status != 200 → ERR-GEN-002
- Invalid JSON → ERR-GEN-003
- Timeout > 180 s → ERR-GEN-004

**Tests:**
- `tests/unit/generation/test_ollama.py` — test suite with mocked HTTP
  covering:
  - AC-05-001: __init__ with unreachable Ollama raises ERR-GEN-001
  - AC-05-002: attempt to use non-loopback URL raises ValueError
  - AC-05-003: request body includes all required parameters
  - AC-05-004: HTTP 503 raises ERR-GEN-002
  - AC-05-005: response body `"not json"` raises ERR-GEN-003
  - AC-05-006: timeout > 180 s raises ERR-GEN-004 (mocked)

**Verify:** `python -m pytest tests/unit/generation/test_ollama.py -v`

---

## T05-05 — Response parser

Implement structured output extraction and schema validation (Layer 1).

**Linked FRs/ACs:** FR-05-024, FR-05-025, FR-05-026, FR-05-027, AC-05-021..026

**Files:**
- `src/nrg_nexus/generation/parser.py` — `ResponseParser` class with
  `parse(raw_text: str) -> tuple[str | None, list[int], list[str]]` returning
  (answer, citations, warnings)

**Logic:**
- Extract first valid JSON object (strip markdown code fences)
- Validate keys `answer` and `citations` present
- `answer=""` → answer=None, abstention
- `answer=null` → answer=None, abstention
- Missing key → raises ERR-GEN-005

**Tests:**
- `tests/unit/generation/test_parser.py` — test suite covering:
  - AC-05-021: valid JSON object extracted correctly
  - AC-05-022: markdown code fences stripped
  - AC-05-023: `{"answer": null, "citations": []}` returns answer=None
  - AC-05-024: `{"answer": "", "citations": []}` triggers abstention
  - AC-05-025: missing `answer` key raises ERR-GEN-005

**Verify:** `python -m pytest tests/unit/generation/test_parser.py -v`

---

## T05-06 — Citation mapper

Implement citation index resolution from application state (Layer 2).

**Linked FRs/ACs:** FR-05-020, FR-05-021, FR-05-022, FR-05-023, AC-05-016..020

**Files:**
- `src/nrg_nexus/generation/citation.py` — `CitationMapper` class with
  `map(citations_raw: list[int], prompt_items: list[EvidenceItem]) ->
  tuple[list[Citation], list[str]]` returning (citations, warnings)

**Logic:**
- Validate `1 <= index <= len(prompt_items)`
- Discard out-of-range indices → warning
- Discard non-integers → warning
- Deduplicate by `child_chunk_id`
- Build `Citation` from `EvidenceItem` at `prompt_items[index-1]`
- Copy all provenance fields (FR-05-021)

**Tests:**
- `tests/unit/generation/test_citation.py` — test suite covering:
  - AC-05-016: index 0, negative, > len(prompt_items) discarded with warning
  - AC-05-017: non-integer values discarded with warning
  - AC-05-018: duplicate index → one Citation
  - AC-05-019: Citation fields match EvidenceItem exactly
  - AC-05-020: Citation has no model-sourced fields

**Verify:** `python -m pytest tests/unit/generation/test_citation.py -v`

---

## T05-07 — Grounding checker (Layers 3–4)

Implement deterministic checks and extractive support validation.

**Linked FRs/ACs:** FR-05-028, FR-05-029, FR-05-030, FR-05-032, AC-05-027..030,
AC-05-035

**Files:**
- `src/nrg_nexus/generation/grounding.py` — `GroundingChecker` class with
  `check(answer: str | None, citations: list[Citation], prompt_items:
  list[EvidenceItem]) -> tuple[list[str], list[str]]` returning
  (grounding_failures, warnings)

**Layer 3 checks (when answer non-null):**
- (a) `len(answer.strip()) > 0`
- (b) `len(answer) <= 2048`
- (c) `len(citations) >= 1` → else ERR-GEN-012 (triggers ABSTAIN_NO_CITATIONS)

**Layer 4 check (advisory):**
- Normalize answer and cited `context_text`: lowercase, collapse whitespace
- Slide 50-character window over answer, check if substring present in any
  cited context
- If no match, emit ERR-GEN-011 in warnings (answer not discarded)

**Tests:**
- `tests/unit/generation/test_grounding.py` — test suite covering:
  - AC-05-027: Layer 2 tested in citation mapper
  - AC-05-028: answer length > 2048 records ERR-GEN-010
  - AC-05-029: 50-char substring present → no warning
  - AC-05-030: no substring match → ERR-GEN-011 in warnings, answer kept
  - AC-05-035: zero citations → ABSTAIN_NO_CITATIONS

**Verify:** `python -m pytest tests/unit/generation/test_grounding.py -v`

---

## T05-08 — Generation observability

Implement report writing for generation responses.

**Linked FRs/ACs:** FR-05-033, FR-05-034, AC-05-038, AC-05-039, AC-05-040,
AC-05-045..047

**Files:**
- `src/nrg_nexus/generation/observability.py` — `GenerationObserver` class
  with `record(response: GenerationResponse) -> None`

**Report structure:**
- Path: `data/reports/generation/generation_<run_id>.json`
- Contents: `GenerationResponse.model_dump_json(indent=2)`
- No prompt text, no context_text — only metadata

**Tests:**
- `tests/unit/generation/test_observability.py` — test suite covering:
  - AC-05-040: report file created after generate call
  - AC-05-045: `run_id` is valid UUID4
  - AC-05-046: `model` is `"qwen3:4b"`
  - AC-05-047: `warnings` is list, non-empty when items omitted

**Verify:** `python -m pytest tests/unit/generation/test_observability.py -v`

---

## T05-09 — Generation service integration

Implement top-level orchestrator that calls budget, prompt, ollama, parser,
citation, grounding, observability.

**Linked FRs/ACs:** FR-05-001, FR-05-002, FR-05-031, AC-05-031..039, AC-05-055

**Files:**
- `src/nrg_nexus/generation/service.py` — `GenerationService` class with
  `generate(query: str, retrieval_response: RetrievalResponse) ->
  GenerationResponse`

**Logic flow:**
1. If `evidence` empty → return ABSTAIN_NO_EVIDENCE (FR-05-002)
2. Budget: select items within 3328 tokens
3. Prompt: build from selected items
4. Ollama: call generate, measure latency
5. Parse: extract JSON
6. Citation: map indices to Citations
7. Grounding: check Layers 3–4
8. Observability: write report
9. Return `GenerationResponse`

**Tests:**
- `tests/integration/generation/test_service.py` — integration test suite with
  mocked Ollama covering:
  - AC-05-031: empty evidence → ABSTAIN_NO_EVIDENCE
  - AC-05-032: model returns `answer=null` → ABSTAIN_MODEL_ABSTAINED
  - AC-05-033: model returns `answer=""` → ABSTAIN_MODEL_ABSTAINED
  - AC-05-034: schema failure → ABSTAIN_SCHEMA_FAILURE
  - AC-05-035: all citations invalid → ABSTAIN_NO_CITATIONS
  - AC-05-036: valid response with citations returns non-null answer
  - AC-05-037: `citations[0].child_chunk_id` matches `prompt_items[0]`
  - AC-05-038: `stage_latencies_ms` has all keys
  - AC-05-039: `evidence_count_in` and `evidence_count_used` correct
  - AC-05-055: `citations[*].content_sha256` matches EvidenceItem

**Verify:** `python -m pytest tests/integration/generation/test_service.py -v`

---

## T05-10 — CLI generate command

Implement `generate` subcommand with human-readable and JSON output modes.

**Linked FRs/ACs:** FR-05-035, AC-05-041..043

**Files:**
- `src/nrg_nexus/generation/cli.py` — CLI with `generate` subcommand

**Arguments:**
- `--query "<text>"` (required)
- `--top-k N` (default 10)
- `--json` (flag: JSON output mode)

**Behavior:**
- Instantiate `RetrievalService`, call `retrieve`
- Instantiate `GenerationService`, call `generate`
- Without `--json`: print `Answer: <text>` or `ABSTAIN: <reason>`, then
  `Citations:` section
- With `--json`: print `GenerationResponse.model_dump_json(indent=2)`
- Exit 0 on success, non-zero on `GenerationError` (print code to stderr)

**Tests:**
- `tests/integration/generation/test_cli.py` — test suite with mocked services
  covering:
  - AC-05-041: `--json` exits 0, prints JSON with keys `answer`, `citations`,
    `diagnostics`
  - AC-05-042: without `--json`, prints human-readable output
  - AC-05-043: Ollama unreachable → exit non-zero, stderr contains ERR-GEN-001

**Verify:** `python -m pytest tests/integration/generation/test_cli.py -v`

---

## T05-11 — CLI benchmark command

Implement `benchmark` subcommand that runs golden-question fixture and writes
report.

**Linked FRs/ACs:** FR-05-036, AC-05-044

**Files:**
- `src/nrg_nexus/generation/cli.py` — add `benchmark` subcommand

**Arguments:**
- `--fixture PATH` (default `data/evaluation/golden_questions.json`)
- `--variant all|GB05-01|GB05-02|GB05-03|GB05-04` (default `all`)

**Behavior:**
- Load fixture, filter `answerable=true`
- For each variant (GB05-01..04), run `generate` for each question
- Collect per-question metrics: `answered`, `abstained`, `citation_count`,
  `layer4_warning`, `latency_ms`
- Compute aggregate: `answer_rate`, `abstention_rate`, `mean_citation_count`,
  `mean_latency_ms`
- Write JSON report to `data/reports/generation/benchmark_<timestamp>.json`
- Print aggregate summary to stdout
- Exit 0 always (failures recorded, not raised)

**Tests:**
- `tests/integration/generation/test_benchmark.py` — test suite covering:
  - AC-05-044: benchmark runs, writes report with expected structure
  - Verify report contains keys `variants`, `GB05-01`, aggregate metrics
  - Verify no crash when Ollama unavailable (all results = abstained)

**Verify:** `python -m pytest tests/integration/generation/test_benchmark.py -v`

---

## T05-12 — Acceptance tests

Implement Phase 05 acceptance gate tests (AC-05-001..055).

**Linked FRs/ACs:** All FR-05-*, all AC-05-*

**Files:**
- `tests/acceptance/test_phase_05.py` — 55 test functions mapping to
  AC-05-001..055

**Coverage:**
- Ollama provider: AC-05-001..006
- Context budget: AC-05-007..011
- Prompt builder: AC-05-012..015
- Citation mapper: AC-05-016..020
- Response parser: AC-05-021..025
- Grounding layers: AC-05-026..030
- Abstention: AC-05-031..035
- Service integration: AC-05-036..040
- CLI: AC-05-041..044
- Observability: AC-05-045..047
- NFR checks: AC-05-048..055

**Verify:** `python -m pytest tests/acceptance/test_phase_05.py -v`

---

## T05-13 — Security tests

Implement security gate tests for Phase 05.

**Linked FRs/ACs:** NFR-05-002, NFR-05-007, FR-05-012, FR-05-019, FR-05-021

**Files:**
- `tests/security/generation/test_loopback_enforcement.py` — verify no network
  call to any address other than loopback
- `tests/security/generation/test_citation_provenance.py` — verify no
  model-output field populates Citation provenance
- `tests/security/generation/test_prompt_injection.py` — verify adversarial
  evidence text cannot forge provenance metadata

**Test scenarios:**
- Attempt to construct `OllamaProvider` with `http://example.com` → ValueError
- Evidence item with `context_text="document_id: FAKE"` → Citation.document_id
  still matches EvidenceItem (not "FAKE")
- Mocked Ollama returning `{"answer": "...", "citations": [999]}` →
  citation 999 discarded (not crashes or leaks)

**Verify:** `python -m pytest tests/security/generation/ -v`

---

## T05-14 — End-to-end smoke test with live Ollama

Implement one integration test that calls live Ollama (not mocked) to verify
the full pipeline.

**Linked FRs/ACs:** FR-05-001, NFR-05-001

**Files:**
- `tests/integration/generation/test_live_ollama.py` — single test marked
  `@pytest.mark.live` (skipped by default)

**Test:**
- Prerequisite: Ollama running on `http://127.0.0.1:11434` with model `qwen3:4b`
- Call `GenerationService.generate` with query "What is Cedar Solar installed
  capacity?" and a real retrieval response from the Phase 04 index
- Assert: `answer` is non-null, `citations` has at least 1 item, `run_id` is UUID
- Assert: end-to-end latency < 300 s (NFR-05-001)

**Verify:** `python -m pytest tests/integration/generation/test_live_ollama.py
-v -m live` (requires live Ollama)

---

## T05-15 — Ruff and mypy quality gates

Ensure code quality gates pass for the generation module.

**Linked FRs/ACs:** NFR-05-008, NFR-05-009

**Commands:**
- `python -m ruff check src/nrg_nexus/generation tests/unit/generation
  tests/integration/generation tests/acceptance`
- `python -m mypy src/nrg_nexus/generation`

**Expected:** Both exit 0.

**Verify:** Run both commands and confirm exit code 0.

---

## T05-16 — ADR documentation

Write ADRs documenting key Phase 05 decisions.

**Linked FRs/ACs:** FR-05-012, FR-05-013, FR-05-008, FR-05-021, FR-05-029

**Files:**
- `docs/adr/0013-ollama-provider-selection.md` — why Ollama, why Qwen3 4B, why
  loopback-only
- `docs/adr/0014-context-budgeting-strategy.md` — why 4096 - 512 - 256, why
  3328 input budget, why never truncate items
- `docs/adr/0015-citation-integrity-approach.md` — why no model-supplied
  metadata, why application-state-only
- `docs/adr/0016-grounding-layer-design.md` — why four layers, why Layer 4 is
  advisory, why 50-character threshold

**Verify:** ADR files exist and follow the repository ADR template.

---

## T05-17 — Update TECHNICAL_DEBT.md

Record any Phase 05 technical debt or open limitations.

**Linked FRs/ACs:** N/A

**Files:**
- `docs/TECHNICAL_DEBT.md` — add new TD entries if applicable (e.g., TD-022
  for any known limitation)

**Known items to document:**
- If tiktoken installation is attempted and fails, record as TD
- If Layer 4 extractive support has known false positives, record as TD

**Verify:** `docs/TECHNICAL_DEBT.md` updated with Phase 05 entries if any exist.

---

## T05-18 — Phase 05 handoff documentation

Write the Phase 05 handoff document summarizing delivery, acceptance, and
Phase 06 integration contract.

**Linked FRs/ACs:** N/A (handoff documentation)

**Files:**
- `docs/handoffs/phase-05.md` — Phase 05 delivery report including:
  - Acceptance gate status (all AC-05-* pass/fail)
  - Benchmark baseline results (GB05-01..04)
  - Known limitations (TD entries)
  - Phase 06 handoff contract (GenerationService API, GenerationResponse schema)

**Verify:** `docs/handoffs/phase-05.md` exists and contains all required sections.

---

## T05-19 — Update README and OPERATIONS

Update repository-level documentation to reflect Phase 05 completion.

**Linked FRs/ACs:** N/A (documentation)

**Files:**
- `README.md` — update phase status to reflect Phase 05 completion
- `docs/OPERATIONS.md` — add generation CLI usage examples

**Examples to add:**
```bash
# Generate an answer
python -m nrg_nexus.generation.cli generate \
  --query "What is Cedar Solar installed capacity?"

# Run generation benchmark
python -m nrg_nexus.generation.cli benchmark
```

**Verify:** Documentation updated and accurate.

---

## T05-20 — Commit and PR preparation

Prepare all Phase 05 deliverables for commit and PR.

**Files to stage:**
- All `src/nrg_nexus/generation/` files
- All `tests/unit/generation/` files
- All `tests/integration/generation/` files
- All `tests/security/generation/` files
- `tests/acceptance/test_phase_05.py`
- ADR files `docs/adr/0013-*.md` through `0016-*.md`
- Updated `docs/TECHNICAL_DEBT.md`
- `docs/handoffs/phase-05.md`
- Updated `README.md` and `docs/OPERATIONS.md`

**Commit message:**
```
feat(phase-05): grounded generation with Ollama Qwen3 4B

- Ollama provider (loopback-only, http://127.0.0.1:11434)
- Context budgeter (3328-token input budget, SnapshotTokenizer)
- Prompt builder (evidence serialization, system prompt)
- Citation mapper (application-state-only provenance)
- Grounding layers (schema, citation integrity, deterministic checks,
  extractive support)
- Abstention policy (5 abstention reasons)
- Generation CLI (generate and benchmark subcommands)
- Observability (generation_<run_id>.json reports)
- 55 acceptance tests (AC-05-001..055)
- Security tests (loopback enforcement, citation provenance)
- ADRs 0013-0016

Closes #<issue-number>
```

**Verify:** `git status` shows all expected files staged.

---

## T05-21 — PR creation and merge

Create PR for Phase 05 and await CI pass.

**Steps:**
1. Push branch `feat/phase-05-grounded-generation` to origin
2. Open PR to `develop` branch
3. Verify GitHub Actions CI passes (all tests, ruff, mypy)
4. Await approval (no routine human review per AGENTS.md)
5. Merge to `develop` after CI green

**Verify:** PR merged, Phase 05 on `develop` branch.

---

## T05-22 — Post-merge baseline capture

After merge, capture Phase 05 benchmark baseline for future regression
detection.

**Commands:**
```bash
# Requires live Ollama with qwen3:4b and healthy Phase 04 index
python -m nrg_nexus.generation.cli benchmark --variant all

# Capture baseline
cp data/reports/generation/benchmark_<timestamp>.json \
   docs/baselines/phase-05-baseline.json
```

**Verify:** Baseline captured and committed to `docs/baselines/`.

---

## T05-23 — Phase 05 closure verification

Final verification that all Phase 05 deliverables are complete and all gates
pass.

**Checklist:**
- [ ] All 55 acceptance tests pass (AC-05-001..055)
- [ ] Ruff exits 0 on generation module
- [ ] Mypy exits 0 on generation module
- [ ] Security tests pass
- [ ] Live Ollama smoke test passes (when Ollama available)
- [ ] CLI `generate` and `benchmark` commands work end-to-end
- [ ] ADRs 0013-0016 written and reviewed
- [ ] `docs/handoffs/phase-05.md` complete
- [ ] `docs/TECHNICAL_DEBT.md` updated
- [ ] README and OPERATIONS updated
- [ ] PR merged to `develop`
- [ ] Baseline captured

**Verify:** All checklist items checked off.

---

## T05-24 — Dependency audit

Run `pip-audit` on the Phase 05 environment and document any new advisories.

**Linked FRs/ACs:** N/A (security gate)

**Commands:**
```bash
pip-audit --format json > .agents/tasks/nrg-nexus-phase-05-grounded-generation-2026-12-07/pip-audit.json
```

**Expected:** No new vulnerabilities introduced by Phase 05 dependencies. If
any new advisory appears, document in `docs/TECHNICAL_DEBT.md`.

**Verify:** `pip-audit.json` written, reviewed, and no blocking CVEs.

---

## T05-25 — pytest-cov coverage report

Generate test coverage report for the generation module.

**Commands:**
```bash
python -m pytest tests/unit/generation tests/integration/generation \
  --cov=src/nrg_nexus/generation --cov-report=term --cov-report=html
```

**Expected:** Coverage ≥ 80% for all generation module files. If coverage <
80%, add missing tests or document as TD.

**Verify:** Coverage report generated and reviewed.

---

## T05-26 — Integration with Phase 04 retrieval smoke test

Verify that the Phase 05 generation service correctly consumes Phase 04
retrieval responses in a chained test.

**Files:**
- `tests/integration/test_phase_04_to_phase_05.py` — integration test calling
  `RetrievalService.retrieve` → `GenerationService.generate` with mocked Ollama

**Test:**
- Call retrieval with query "What is Cedar Solar capacity factor?"
- Pass `RetrievalResponse` to `GenerationService.generate`
- Assert: `diagnostics.retrieval_run_id` matches
  `retrieval_response.diagnostics.run_id`
- Assert: `citations[*].child_chunk_id` subset of
  `retrieval_response.evidence[*].child_chunk_id`

**Verify:** `python -m pytest tests/integration/test_phase_04_to_phase_05.py -v`

---

## T05-27 — Update config/skill_registry.json

Verify that `config/skill_registry.json` already lists
`["llm-integration", "prompt-engineering", ...]` for phase 05. If not, update it.

**Files:**
- `config/skill_registry.json` — ensure `"05"` key contains
  `["llm-integration", "prompt-engineering", "automated-testing",
  "acceptance-verification", "automated-code-review"]`

**Verify:** Skill registry entry for phase 05 is correct.

---

## T05-28 — Final spec cross-document consistency check

Verify that all FRs in `requirements.md` are linked to at least one AC, all
ACs are linked to at least one FR, and all tasks reference their linked FRs/ACs.

**Files:**
- `.kiro/specs/05-grounded-generation/requirements.md`
- `.kiro/specs/05-grounded-generation/design.md`
- `.kiro/specs/05-grounded-generation/tasks.md`

**Checks:**
- FR-05-001..036 all have at least one AC reference
- AC-05-001..055 all reference at least one FR
- T05-01..28 all list linked FRs/ACs
- Design.md sections all reference an FR or AC

**Verify:** No orphaned FRs, ACs, or tasks; all cross-references valid.

---

## Dependency order summary

```
T05-01 (models, exceptions, config)
  ↓
T05-02 (budget) ← depends on models
  ↓
T05-03 (prompt) ← depends on models
  ↓
T05-04 (ollama) ← depends on exceptions
  ↓
T05-05 (parser) ← depends on exceptions
  ↓
T05-06 (citation) ← depends on models
  ↓
T05-07 (grounding) ← depends on models, citation
  ↓
T05-08 (observability) ← depends on models
  ↓
T05-09 (service) ← depends on T05-02..08
  ↓
T05-10 (CLI generate) ← depends on T05-09
  ↓
T05-11 (CLI benchmark) ← depends on T05-10
  ↓
T05-12 (acceptance tests) ← depends on T05-01..11
  ↓
T05-13 (security tests) ← depends on T05-04, T05-06
  ↓
T05-14 (live smoke test) ← depends on T05-09
  ↓
T05-15 (ruff/mypy) ← depends on T05-01..11
  ↓
T05-16 (ADRs) ← independent, can run anytime
T05-17 (TECHNICAL_DEBT) ← after T05-12..15
T05-18 (handoff doc) ← after T05-12..15
T05-19 (README/OPERATIONS) ← after T05-12..15
  ↓
T05-20 (commit prep) ← depends on T05-01..19
T05-21 (PR creation) ← depends on T05-20
  ↓
T05-22 (baseline capture) ← after T05-21 merged
T05-23 (closure verification) ← final gate
T05-24 (pip-audit) ← independent, can run anytime
T05-25 (coverage report) ← after T05-01..11
T05-26 (phase 04→05 integration) ← depends on T05-09
T05-27 (skill registry) ← independent
T05-28 (spec consistency) ← final validation
```

---

## Notes

- **tiktoken:** Not installed; use `SnapshotTokenizer` only (NFR-05-013).
- **context_text:** Always populated by Phase 04's parent expansion; fallback
  to `child_text` is TD-020 (open debt, not fixed in Phase 05).
- **Ollama availability:** Unit tests mock all HTTP; integration tests require
  live Ollama only for `test_live_ollama.py` (marked `@pytest.mark.live`).
- **Benchmark fixture:** `data/evaluation/golden_questions.json` has 25
  `answerable=true` questions; baseline metrics captured in T05-22.
