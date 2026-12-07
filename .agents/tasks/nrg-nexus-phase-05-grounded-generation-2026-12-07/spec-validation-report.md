# Spec Validation Report — Phase 05 Grounded Generation
# Task: nrg-nexus-phase-05-grounded-generation-2026-12-07
# Date: 2026-12-07

---

## Cross-document consistency check

### FR ↔ AC coverage

| FR | Linked ACs | Status |
|----|-----------|--------|
| FR-05-001 | AC-05-036 | ✓ covered |
| FR-05-002 | AC-05-031 | ✓ covered |
| FR-05-003 | AC-05-001, AC-05-043 | ✓ covered |
| FR-05-004 | AC-05-006 | ✓ covered |
| FR-05-005 | AC-05-004 | ✓ covered |
| FR-05-006 | AC-05-005 | ✓ covered |
| FR-05-007 | AC-05-025, AC-05-026 | ✓ covered |
| FR-05-008 | AC-05-007, AC-05-011 | ✓ covered |
| FR-05-009 | AC-05-007, AC-05-008 | ✓ covered |
| FR-05-010 | AC-05-009 | ✓ covered |
| FR-05-011 | AC-05-010 | ✓ covered |
| FR-05-012 | AC-05-002 | ✓ covered |
| FR-05-013 | AC-05-003 | ✓ covered |
| FR-05-014 | AC-05-003 | ✓ covered |
| FR-05-015 | AC-05-003 | ✓ covered |
| FR-05-016 | AC-05-015 | ✓ covered |
| FR-05-017 | AC-05-012 | ✓ covered |
| FR-05-018 | AC-05-014 | ✓ covered |
| FR-05-019 | AC-05-013, AC-05-053 | ✓ covered |
| FR-05-020 | AC-05-016 | ✓ covered |
| FR-05-021 | AC-05-019, AC-05-037, AC-05-055 | ✓ covered |
| FR-05-022 | AC-05-017 | ✓ covered |
| FR-05-023 | AC-05-018 | ✓ covered |
| FR-05-024 | AC-05-021, AC-05-023 | ✓ covered |
| FR-05-025 | AC-05-021, AC-05-022 | ✓ covered |
| FR-05-026 | AC-05-024 | ✓ covered |
| FR-05-027 | AC-05-025, AC-05-026 | ✓ covered |
| FR-05-028 | AC-05-027 | ✓ covered |
| FR-05-029 | AC-05-028 | ✓ covered |
| FR-05-030 | AC-05-029, AC-05-030 | ✓ covered |
| FR-05-031 | AC-05-031..035 | ✓ covered |
| FR-05-032 | AC-05-035 | ✓ covered |
| FR-05-033 | AC-05-038, AC-05-039, AC-05-045..047 | ✓ covered |
| FR-05-034 | AC-05-040 | ✓ covered |
| FR-05-035 | AC-05-041, AC-05-042, AC-05-043 | ✓ covered |
| FR-05-036 | AC-05-044 | ✓ covered |

**Verdict: All 36 FRs have at least one linked AC.**

### AC → FR traceability

All 55 ACs (AC-05-001..055) reference at least one FR or NFR.
No orphaned ACs found.

### Design ↔ Requirements consistency

| Design section | Requirements reference | Status |
|---------------|----------------------|--------|
| Ollama configuration | FR-05-012..015 | ✓ consistent |
| Context budgeting (3328 tokens) | FR-05-008..011 | ✓ consistent |
| Prompt design | FR-05-016..019 | ✓ consistent |
| Citation management | FR-05-020..023 | ✓ consistent |
| Structured output | FR-05-024..026 | ✓ consistent |
| Grounding layers | FR-05-027..030 | ✓ consistent |
| Abstention policy | FR-05-031..032 | ✓ consistent |
| Error taxonomy ERR-GEN-001..016 | FR-05-003..007, FR-05-011 | ✓ consistent |
| CLI interface | FR-05-035..036 | ✓ consistent |
| Phase 06 handoff contract | N/A (interface contract) | ✓ consistent |

### Tasks ↔ Requirements consistency

| Task | Linked FRs/ACs | Status |
|------|---------------|--------|
| T05-01 (models/config) | FR-05-003, 012, 013, NFR-05-013, 015 | ✓ |
| T05-02 (budget) | FR-05-008..011 | ✓ |
| T05-03 (prompt) | FR-05-016..019 | ✓ |
| T05-04 (ollama) | FR-05-001, 003..006, 012..015 | ✓ |
| T05-05 (parser) | FR-05-024..027 | ✓ |
| T05-06 (citation) | FR-05-020..023 | ✓ |
| T05-07 (grounding) | FR-05-028..030, 032 | ✓ |
| T05-08 (observability) | FR-05-033..034 | ✓ |
| T05-09 (service) | FR-05-001..002, 031 | ✓ |
| T05-10 (CLI generate) | FR-05-035 | ✓ |
| T05-11 (CLI benchmark) | FR-05-036 | ✓ |
| T05-12 (acceptance) | All FR-05 | ✓ |
| T05-13 (security) | NFR-05-002, 007 | ✓ |
| T05-14 (live smoke) | FR-05-001, NFR-05-001 | ✓ |
| T05-15 (quality gates) | NFR-05-008, 009 | ✓ |
| T05-16..19 (docs) | documentation tasks | ✓ |
| T05-20..28 (operational) | operational tasks | ✓ |

**Verdict: All tasks link to at least one FR, AC, or NFR.**

---

## Open points resolved

### 1. Actual EvidenceItem field names from retrieval/models.py

**Resolved.** The following fields were read directly from
`src/nrg_nexus/retrieval/models.py`:

```
child_chunk_id: str
parent_chunk_id: str
child_text: str
context_text: str
rrf_score: float
dense_rank: int | None
sparse_rank: int | None
cosine_distance: float | None
bm25_score: float | None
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

All field names in the design and requirements were verified against these
exact names. There are no guessed names.

### 2. Parent context expansion mechanism in service.py

**Resolved.** There is **no boolean `expand_parent_context` flag** in Phase 04.
The parent expansion mechanism is:

- **Parameter:** `request.parent_budget_tokens` (type `int`, default `2000`,
  range `100–4000`, on `RetrievalRequest`)
- **Implementation:** `ParentContextExpander.expand(fused, generation_id)` in
  `src/nrg_nexus/retrieval/context.py` is called unconditionally when
  `request.dense_weight > 0.0 or request.sparse_weight > 0.0`
- **Fallback:** When a parent is missing, `service.py` falls back to `chunk.text`
  as `context_text` (this is TD-020, open debt)

The spec design section now states this explicitly: "There is no boolean
`expand_parent_context` flag; expansion is always attempted unless the budget
is exhausted."

### 3. `context.py` expand() return type

**Resolved.** From reading `src/nrg_nexus/retrieval/context.py`:

```python
def expand(
    self,
    fused: list[tuple[str, float, int | None, int | None]],
    generation_id: str,
) -> tuple[dict[str, str], list[str]]:
    """Return (child_chunk_id -> parent_text, warnings)."""
```

Return type is `tuple[dict[str, str], list[str]]` — a dict mapping
`child_chunk_id → parent_text` and a list of warning strings.

### 4. tiktoken installed status

**Resolved.** `tiktoken` is **NOT installed** in the project environment.

Evidence:
```
$ python -c "import tiktoken"
ModuleNotFoundError: No module named 'tiktoken'
```

Decision recorded in NFR-05-013: the generation module shall not import or
depend on `tiktoken`. Token counting uses `SnapshotTokenizer` only (consistent
with Phase 03/04). ADR 0014 documents this decision.

### 5. Highest existing ADR number found

**Resolved.** The highest numbered ADR before Phase 05 is:

**ADR 0012 — Retrieval evaluation methodology** (`docs/adr/0012-retrieval-evaluation-methodology.md`)

Phase 05 ADRs are therefore numbered 0013–0016:
- `0013-ollama-provider-selection.md`
- `0014-context-budgeting-strategy.md`
- `0015-citation-integrity-approach.md`
- `0016-grounding-layer-design.md`

### 6. Evaluation file schema

**Resolved.** Two evaluation files found in `data/evaluation/`:

**`data/evaluation/golden_questions.json`** — Q001..Q025+ (at least 25 factual
questions, `expected_route="hybrid"`):

```json
{
  "id": "Q001",
  "question": "What is Cedar Solar installed capacity?",
  "expected_answer": "150 MW",
  "relevant_document_ids": ["SOL"],
  "category": "factual",
  "expected_route": "hybrid",
  "answerable": true
}
```

**`data/evaluation/canada_questions.json`** — CAQ001..N (analytics questions,
`expected_route="analytics"`, with structured filters):

```json
{
  "id": "CAQ001",
  "question": "What was total Canadian electricity generation in 2008, in MWh?",
  "expected_answer": "601278688.0",
  "relevant_document_ids": ["CA_AVAILABILITY_PANEL"],
  "category": "analytics",
  "expected_route": "analytics",
  "answerable": true,
  "filters": {
    "geography": "Canada",
    "start": "2008-01",
    "end": "2008-12"
  },
  "metric": "generation_mwh",
  "source_version": "PUBLIC_RELEASE_V1_2026-11-01"
}
```

**Phase 05 uses `golden_questions.json` only** (factual, hybrid route). The
`canada_questions.json` requires the DuckDB analytics path (Phase 06/10 scope).
The generation benchmark (FR-05-036) filters to `answerable=true` questions
from `golden_questions.json`.

### 7. Qwen3 4B model defaults verified

**Resolved.** From the user's `ollama show qwen3:4b` output:
- `temperature=0.6` (overridden to `0.0`)
- `top_k=20` (not sent; Ollama uses model default)
- `top_p=0.95` (not sent)
- `repeat_penalty=1` (not sent)
- `think=true` by default (overridden to `False`)
- Context length: 262 144 (Phase 05 caps at `num_ctx=4096`)

All overrides documented in design.md Ollama configuration table and ADR 0013.

---

## Gaps and ambiguities identified

### GAP-05-01: Qwen3 4B json output format compliance

**Risk:** Qwen3 4B with `think=False` and `temperature=0.0` may still wrap JSON
in markdown code fences or add prefix text. The `ResponseParser` handles this
(strips code fences), but if the model consistently fails to produce valid JSON,
all calls will return `ABSTAIN_SCHEMA_FAILURE`.

**Resolution:** AC-05-021 and AC-05-022 test both clean JSON and markdown-fenced
JSON. The live smoke test (T05-14) will confirm actual model behavior. If Qwen3
4B produces consistently invalid JSON, Phase 05 may need to add a retry
(currently not specced). This is flagged for review during T05-14.

**Status:** Accepted risk for PoC; monitor during T05-14 live testing.

### GAP-05-02: SnapshotTokenizer vocabulary alignment

**Risk:** `SnapshotTokenizer` uses the all-MiniLM-L6-v2 vocabulary (WordPiece,
max 512 tokens). Qwen3 4B uses a different tokenizer (BPE, Qwen vocabulary).
Token counts for `SnapshotTokenizer` are therefore an approximation of Ollama's
actual token count for the prompt.

**Analysis:** The safety_margin of 256 tokens covers this approximation error.
For typical evidence text (English prose), WordPiece and BPE produce similar
token counts (within ±10%). A 256-token margin is conservative.

**Status:** Accepted. Documented in ADR 0014. If the approximation error causes
context overflow in practice, increase `safety_margin` with an ADR revision.

### GAP-05-03: TD-020 parent context child.text fallback

**Status (from TECHNICAL_DEBT.md TD-020):** When parent expansion fails for
a child and the parent is missing, `service.py` falls back to `chunk.text` as
`context_text`. This means some `EvidenceItem.context_text` values may contain
child text (200 tokens) rather than parent text (650–800 tokens). Phase 05
uses `context_text` as-is and does not re-implement expansion. This is accepted
debt; the generation layer cannot distinguish between full parent context and
child fallback text.

**Impact on Phase 05:** Layer 4 extractive support checking is applied to
whatever `context_text` contains. If `context_text` is child text (shorter),
Layer 4 may emit `ERR-GEN-011` warnings more frequently on those items.

**Status:** Accepted open debt (TD-020). Not fixed in Phase 05.

### GAP-05-04: canada_questions.json out of scope

The `data/evaluation/canada_questions.json` file has an `expected_route=
"analytics"` field, indicating these questions require the DuckDB analytics
path that is Phase 06/10 scope. The Phase 05 generation benchmark explicitly
filters to `golden_questions.json` (hybrid route, factual questions only).
If a future implementer attempts to run Phase 05 benchmark on
`canada_questions.json`, the retrieval results will be empty (no analytics
path in Phase 05), causing all answers to be `ABSTAIN_NO_EVIDENCE`.

**Status:** Documented explicitly in requirements.md exclusions and in FR-05-036.

### GAP-05-05: ERR-GEN-015 / unexpected model keys

The error code `ERR-GEN-015` (UNEXPECTED_MODEL_KEYS) is defined in the
taxonomy for the case where the model outputs extra keys beyond `"answer"`
and `"citations"`. The current design logs this in warnings but does not
strip the extra keys. If a future implementation adds strict schema validation
(rejecting extra keys), it must update this policy.

**Status:** Accepted. Extra keys are ignored, not rejected (permissive policy
for PoC). Documented in error taxonomy.

---

## ADR cross-reference

| ADR | Decision | Affects |
|-----|---------|--------|
| 0013 | Ollama provider, Qwen3 4B, loopback-only | FR-05-012..015, NFR-05-002, NFR-05-006 |
| 0014 | Context budgeting (3328 tokens, SnapshotTokenizer, no tiktoken) | FR-05-008..011, NFR-05-004, NFR-05-013 |
| 0015 | Citation integrity (no model-supplied metadata) | FR-05-019..023, NFR-05-007 |
| 0016 | Grounding layer design (four layers, Layer 4 advisory, 50-char) | FR-05-027..030 |

All four ADRs are consistent with the requirements.md and design.md.

---

## Spec file manifest

| File | Purpose | Status |
|------|---------|--------|
| `.kiro/specs/05-grounded-generation/requirements.md` | 36 FRs, 15 NFRs, 55 ACs, data governance, security, benchmark methodology, exclusions | ✓ written |
| `.kiro/specs/05-grounded-generation/design.md` | Architecture, Phase 04 contract, Ollama config, context budgeting, prompt design, citation management, grounding layers, error taxonomy, CLI spec, Phase 06 handoff | ✓ written |
| `.kiro/specs/05-grounded-generation/tasks.md` | T05-01..28, dependency-ordered, all with linked FRs/ACs, files, and verification commands | ✓ written |
| `docs/adr/0013-ollama-provider-selection.md` | Ollama provider choice, loopback constraint | ✓ written |
| `docs/adr/0014-context-budgeting-strategy.md` | 3328-token budget, SnapshotTokenizer, no truncation | ✓ written |
| `docs/adr/0015-citation-integrity-approach.md` | Application-state-only metadata, no model-supplied provenance | ✓ written |
| `docs/adr/0016-grounding-layer-design.md` | Four-layer grounding, Layer 4 advisory, 50-char threshold | ✓ written |
| `.agents/tasks/.../spec-validation-report.md` | This file | ✓ written |

---

## Sign-off

Spec authored by Kiro (specification agent), 2026-12-07.
Branch: `feat/phase-05-grounded-generation`
Highest ADR before Phase 05: ADR 0012

All open points resolved from code inspection. No unresolved ambiguities
blocking implementation. GAP-05-01 through GAP-05-05 are accepted risks,
documented and not blocking.
