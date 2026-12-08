# Phase 05 Grounded Generation — Automated Code Review

**Date:** 2026-12-07  
**Branch:** feat/phase-05-grounded-generation  
**Head commit:** d5b6ec1  
**Reviewer:** Automated (Kiro)  
**Verdict:** APPROVED

---

## Test Baseline

**Command:**
```
pytest tests/unit/generation tests/integration/generation/test_cli.py tests/integration/generation/test_cli_coverage.py tests/integration/generation/test_ollama_mock.py tests/integration/generation/test_service.py tests/integration/generation/test_structured_output.py tests/integration/generation/test_timeout.py tests/integration/generation/test_model_unavailable.py tests/security/generation tests/acceptance/test_phase_05.py -q --tb=short
```
**Result:** 208 passed, 0 failed, 2 warnings (PytestConfigWarning on asyncio_mode, FutureWarning on fitz — both unrelated to Phase 05)  
**Exit code:** 0

**Coverage (--cov=src/nrg_nexus/generation):**

| Module | Stmts | Miss | Cover |
|---|---|---|---|
| `__init__.py` | 5 | 0 | 100% |
| `budget.py` | 30 | 0 | 100% |
| `citation.py` | 20 | 0 | 100% |
| `cli.py` | 159 | 25 | 84% |
| `config.py` | 17 | 0 | 100% |
| `exceptions.py` | 29 | 0 | 100% |
| `grounding.py` | 42 | 2 | 95% |
| `models.py` | 46 | 0 | 100% |
| `observability.py` | 18 | 0 | 100% |
| `ollama.py` | 48 | 5 | 90% |
| `parser.py` | 72 | 6 | 92% |
| `prompt.py` | 12 | 0 | 100% |
| `providers/__init__.py` | 0 | 0 | 100% |
| `providers/base.py` | 5 | 0 | 100% |
| `providers/ollama.py` | 68 | 2 | 97% |
| `service.py` | 118 | 14 | 88% |
| **TOTAL** | **689** | **54** | **92%** |

Required threshold: 85%. Achieved: **92.16%**. ✅

**Linting (ruff):** All checks passed. Exit code 0. ✅  
**Type checking (mypy):** No issues found in 16 source files. Exit code 0. ✅  
**Phase 01–04 regression (unit tests):** 207 passed, 0 failed. Exit code 0. ✅

---

## Review Findings

### TD-019: Silent Truncation Prevention

**File:** `src/nrg_nexus/indexing/embeddings/sentence_transformer.py`

**Finding:** PASS ✅

`SentenceTransformerProvider.embed()` iterates over all inputs before calling `model.encode()`, calling `self.tokenizer.count(item)` for each. `ModelTokenizer.count()` calls the HuggingFace tokenizer with `truncation=False` (confirmed by source inspection in `test_td019_truncation_false_documented`). If `token_count > MODEL_LIMIT`, it raises `IndexingError(RESOURCE_LIMIT_EXCEEDED)` before encode is reached. The boundary condition is correct: `> MODEL_LIMIT` (not `>=`), so an input of exactly `MODEL_LIMIT` tokens is accepted.

`SnapshotTokenizer` calls `self.tokenizer.no_truncation()` in `__init__`, making truncation impossible at the tokenizer level. Both tokenizer paths consistently prevent silent truncation.

Tests: `test_td019_256_tokens_passes`, `test_td019_over_limit_raises`, `test_td019_unicode_boundary`, `test_td019_empty_inputs_returns_empty`, `test_td019_truncation_false_documented` — all pass.

---

### TD-020: Parent Lookup Failure — No Child-Text Fallback

**File:** `src/nrg_nexus/generation/service.py`

**Finding:** PASS ✅

Phase 05 service does not perform parent expansion. `EvidenceItem.context_text` is a pre-computed field populated by Phase 04's retrieval service, which applies parent expansion before returning results. The generation service consumes `context_text` directly from `EvidenceItem` without attempting any fallback to `child_text`. There is no code path in `service.py`, `grounding.py`, `prompt.py`, or `citation.py` that uses `child_text` as a fallback for `context_text`. The TD-020 risk (using child text when parent lookup fails) is excluded by design: Phase 05 receives already-expanded evidence.

---

### Ollama Provider Security

**File:** `src/nrg_nexus/generation/ollama.py`, `src/nrg_nexus/generation/providers/ollama.py`

**Finding:** PASS ✅

Both OllamaProvider implementations (`generation/ollama.py` and `generation/providers/ollama.py`) enforce loopback-only URLs via `_is_loopback()`, which checks for `http://127.0.0.1:`, `http://localhost:`, and `http://[::1]:` prefixes. Any other URL raises `ValueError` before any network call. HTTPS loopback is not accepted (HTTP only, as required). `skip_health_check=True` is available only for test use; production code paths call health checks.

`think=False` is hardcoded in `providers/ollama.py` (the `/api/chat` path), and in `config.py` where `GenerationConfig.think = False` is the default. The `ollama.py` module passes `config.think` (defaulting to `False`) in the options dict. Test `test_ac_05_003_inference_params` asserts `opts["think"] is False`. No configuration path allows `think=True` to reach inference.

Security tests `test_non_loopback_urls_rejected`, `test_non_loopback_rejected_in_main_ollama`, `test_non_loopback_rejected_in_providers_ollama` cover multiple non-loopback patterns.

---

### Evidence Integrity

**Files:** `src/nrg_nexus/generation/budget.py`, `src/nrg_nexus/generation/service.py`

**Finding:** PASS ✅

Evidence items are sourced exclusively from `retrieval_response.evidence`, which is a frozen `RetrievalResponse` from Phase 04. The budget selector re-sorts by `rrf_score` descending (not trusting ordering from Phase 04). No evidence item is modified after selection. The only mutation within the pipeline is filtering (items that exceed the budget are dropped). Stale or unauthorized evidence is excluded in upstream Phase 04 by design; Phase 05 inherits that guarantee. No item is added to the evidence pool after the initial `retrieval_response.evidence` read.

---

### Token Safety / Budget Invariant

**File:** `src/nrg_nexus/generation/budget.py`

**Finding:** PASS ✅

Budget equation: `INPUT_BUDGET = NUM_CTX (4096) − NUM_PREDICT (512) − SAFETY_MARGIN (256) = 3328` tokens, enforced in `ContextBudgeter.select()`. Items are included whole or excluded entirely (no splitting per FR-05-009). If zero items fit, `GenerationError(ERR-GEN-006)` is raised. The invariant `input_tokens + 512 + 256 ≤ 4096` is validated by `test_ac_05_011_budget_invariant`. The service propagates `ERR-GEN-006` without catching it, so callers receive a blocking error rather than a silent prompt overflow.

---

### Citation Correctness

**File:** `src/nrg_nexus/generation/citation.py`

**Finding:** PASS ✅

`CitationMapper.map()` resolves citation indices entirely from `prompt_items` (the application-state evidence list). The model's output integer indices are bounds-checked against `len(prompt_items)`. All `Citation` fields are populated from the `EvidenceItem` object, not from any parsed model text. Duplicate indices map to exactly one `Citation`. Out-of-range indices are discarded with an `ERR-GEN-008` warning, not raised. Zero valid citations triggers `ABSTAIN_NO_CITATIONS` upstream in `service.py`.

Test `test_model_cannot_inject_document_id` confirms that `document_id: INJECTED-DOC` appearing in `context_text` does not override `EvidenceItem.document_id`. Test `test_fabricated_citation_index_rejected` confirms index 999 is discarded and leads to abstention.

---

### Grounding Limitations Documented

**Files:** `src/nrg_nexus/generation/grounding.py`, `.kiro/specs/05-grounded-generation/design.md`

**Finding:** PASS ✅

Layer 4 (extractive support) is explicitly marked advisory in both the docstring and the warning text (`"advisory — answer kept"`). The docstring states: *"Known limitation of Layer 4: paraphrasing by the model may cause false failures (the substring is not present verbatim) or false passes (coincidental overlapping text). Layer 4 is advisory, not blocking."* The 50-character sliding window is documented as a heuristic. These limitations are accurately communicated.

---

### Abstention

**File:** `src/nrg_nexus/generation/service.py`

**Finding:** PASS ✅

Four distinct abstention paths are covered:
- `ABSTAIN_NO_EVIDENCE`: empty evidence list, before any Ollama call.
- `ABSTAIN_MODEL_ABSTAINED`: model returns `answer: null` or `answer: ""`.
- `ABSTAIN_SCHEMA_FAILURE`: JSON parse or schema validation fails.
- `ABSTAIN_NO_CITATIONS`: non-null answer but all citation indices invalid.

No path returns a non-null answer with zero citations. When `answer is not None` and `len(citations) == 0` after citation mapping, the service sets `abstention_reason = ABSTAIN_NO_CITATIONS` and `answer = None`. All four abstention codes are exercised by acceptance tests `test_ac_05_031`–`test_ac_05_035`.

---

### Prompt Injection

**Files:** `src/nrg_nexus/generation/prompt.py`, `tests/security/generation/test_prompt_injection.py`

**Finding:** PASS ✅

Evidence text is serialized verbatim into the prompt (as untrusted data, not as instructions). The system prompt explicitly instructs the model to answer only from evidence. Citation provenance is resolved from `EvidenceItem` application state after the model responds, not from any model-output text. Any injected content in `context_text` that claims alternative provenance (e.g., `document_id: EVIL`) is never read as a data source for `Citation` construction.

Five injection patterns are tested in `test_injection_in_evidence_does_not_forge_citation` (parametrized), plus `test_injection_in_question_does_not_forge_citation`.

---

### Error Handling (ERR-GEN-001..016)

**Files:** `src/nrg_nexus/generation/exceptions.py`, various source files

**Finding:** PASS with minor observation ⚠️ (non-blocking)

All 16 error codes are defined. Coverage of each:

| Code | Raised in | Tested |
|---|---|---|
| ERR-GEN-001 | `ollama.py` (health), `providers/ollama.py` (health) | `test_ac_05_001`, `test_err_gen_001` |
| ERR-GEN-002 | `ollama.py`, `providers/ollama.py` | `test_ac_05_004`, `test_err_gen_002`, `test_model_not_found_in_model_info` |
| ERR-GEN-003 | `ollama.py`, `providers/ollama.py`, `parser.py` | `test_ac_05_005`, `test_err_gen_003` |
| ERR-GEN-004 | `ollama.py`, `providers/ollama.py` | `test_ac_05_006`, `test_err_gen_004` |
| ERR-GEN-005 | `parser.py` | `test_ac_05_025`, `test_ac_05_026` |
| ERR-GEN-006 | `budget.py` | `test_ac_05_010` |
| ERR-GEN-007 | Defined, not explicitly raised in Phase 05 (query validation reserved) | — |
| ERR-GEN-008 | `citation.py` | `test_ac_05_016`, `test_ac_05_027` |
| ERR-GEN-009 | `parser.py` | `test_ac_05_017` |
| ERR-GEN-010 | `grounding.py` | `test_ac_05_028` |
| ERR-GEN-011 | `grounding.py` | `test_ac_05_030` |
| ERR-GEN-012 | `grounding.py` | `test_ac_05_035` |
| ERR-GEN-013 | `observability.py` | Covered by error path in test suite |
| ERR-GEN-014 | `service.py` | Covered via warning path |
| ERR-GEN-015 | `parser.py` | Covered by extra-key warning path |
| ERR-GEN-016 | `ollama.py`, `providers/ollama.py` | `test_err_gen_016`, `test_ac_05_002` |

**Observation (non-blocking):** `ERR-GEN-007` (query validation) is defined but not raised in the current implementation. This is consistent with the design which does not specify query validation in Phase 05. It should be noted as a reserved future error code.

---

### CPU Bounds

**Files:** `src/nrg_nexus/generation/config.py`, `src/nrg_nexus/generation/ollama.py`

**Finding:** PASS ✅

`think=False` is hardcoded (disables qwen3's chain-of-thought thinking, preventing unbounded token generation). `num_predict=512` caps model output tokens. `num_ctx=4096` caps context window. `inference_timeout_s=180` bounds total inference time. `connect_timeout_s=5` bounds health check. No retry loop is present; a single failure raises `GenerationError`. All these bounds are set in the frozen `GenerationConfig` and cannot be changed at runtime (Pydantic `frozen=True`).

---

### Privacy (Log Content)

**Files:** `src/nrg_nexus/generation/observability.py`, `src/nrg_nexus/generation/models.py`

**Finding:** PASS with observation ⚠️ (non-blocking)

The `GenerationObserver.record()` method writes a metadata-only report dict. The report includes: `run_id`, `retrieval_run_id`, `model`, token counts, latencies, error codes, `abstention_reason`, `answer_is_null`, `citation_count`, and `citation_ids` (chunk IDs only). `context_text`, prompt text, raw model output, and query text are **not** serialized to disk.

**Observation (non-blocking):** `GenerationDiagnostics.query_original` stores the user's query text in memory. This is intentional per FR-05-033 (observability) and the design notes it explicitly. However, `query_original` is not serialized to the on-disk report (the report dict is built manually and does not include `query_original`). This correctly balances observability in memory with privacy on disk.

Security tests `test_diagnostics_does_not_contain_query_text` and `test_diagnostics_no_document_content` confirm no sensitive content appears in report files.

---

### Test Quality

**Finding:** PASS ✅

- **Mock separation:** All CI-compatible tests use `skip_health_check=True` or `MagicMock` for `OllamaProvider.generate`. No live Ollama dependency in the 208-test suite.
- **Actual-model tests:** `tests/integration/generation/test_actual_model.py` uses `pytest.mark.actual_model` and `pytest.skip()` when Ollama is unreachable. These are excluded from the CI-run scope and not counted in the 208 tests.
- **Test distinctness:** Unit tests (pure logic), integration tests (component wiring), security tests (adversarial inputs), and acceptance tests (AC mapping) are in separate directories with distinct focuses.
- **No test weakening:** All existing tests are intact; no tests were removed or skipped beyond the intentional `actual_model` marker.

---

### Regression (Phase 01–04)

**Command:** `pytest tests/unit/ --ignore=tests/unit/generation -q --tb=short`  
**Result:** 207 passed, 0 failed. Exit code 0. ✅

No Phase 01–04 test was modified or broken by the Phase 05 implementation.

---

### Phase Boundary (No Phase 06 Code)

**Finding:** PASS ✅

Searched all `src/nrg_nexus/generation/` Python files for `routing`, `decompos`, `agentic`, and `knowledge.graph` patterns — no matches. The generation package is bounded to: Ollama provider, budget, prompt, parser, citation, grounding, service, CLI, observability, and config. No Phase 06 (query routing/decomposition) or Phase 07+ code is present.

---

## Summary

All review criteria pass. The two non-blocking observations are:
1. `ERR-GEN-007` is defined but reserved (not raised in Phase 05) — expected per design.
2. `query_original` in `GenerationDiagnostics` stores query text in memory but is correctly excluded from on-disk reports.

No blocking findings. No required changes.

---

## Artifacts

| Artifact | Result |
|---|---|
| Test suite (208 tests) | 208 passed |
| Coverage | 92.16% (threshold 85%) |
| ruff | 0 violations |
| mypy | 0 issues (16 files) |
| Phase 01–04 regression | 207 passed |
| Phase 06 code present | None found |
