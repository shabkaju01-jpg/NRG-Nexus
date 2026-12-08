# Phase 05 Stabilization Requirements — Grounded Generation

Supplemental specification for the Phase 05 targeted stabilization and
acceptance reconciliation run (2026-12-08). Restores master-orchestration
mandates that were weakened or omitted in the original
`requirements.md`/`design.md`/`tasks.md` (specification commit 002dec7).
See the deviation register at
`.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/spec-deviation-register.md`
for the deviation-by-deviation comparison. Verification duties for these
requirements are defined in `stabilization-verification.md`.

## Supplemental stabilization requirements (no historical IDs renumbered)

Historical FR-05-xxx and AC-05-xxx identifiers are unchanged and remain the
Phase 05 base contract. The requirements below are supplemental
(FR-05-S01..S11) and, where they conflict with a weakened historical
requirement, the supplemental requirement prevails for the stabilization run.
Conflicts with historical weakened text (e.g. FR-05-030 advisory Layer 4,
NFR-05-013 MiniLM counting, the "No minimum thresholds" benchmark note) are
recorded in the deviation register, not edited in place.

### FR-05-S01 — Correct context budget management (P05-01)

Inspect `generation/budget.py`, `generation/service.py`,
`generation/prompt.py`, ADR 0014. Current budgeter counts only context_text
via MiniLM SnapshotTokenizer and allocates all 3328 input tokens to evidence.
Implement a verified Qwen-compatible tokenizer or demonstrably conservative
upper-bound strategy accounting for the complete serialized prompt (system
instructions, question, evidence, evidence identifiers, JSON instructions,
chat template, special tokens, reserved output, safety margin). Enforce
complete_input_tokens + reserved_output_tokens + safety_margin <=
effective_context_limit using the actual installed Qwen3 model and template
identity; never treat MiniLM counts as exact Qwen counts; fail closed if
safety cannot be established; compare estimates against actual Ollama
prompt_eval_count where available; verify boundary conditions, oversized
questions, Unicode, long identifiers, evidence omission; prevent silent
truncation; deduplicate repeated parent contexts.

### FR-05-S02 — Strengthen factual grounding (P05-02)

Inspect `generation/grounding.py`. Current 50-char substring heuristic is
advisory and permits unsupported answers; retain only as informational
diagnostic. Implement conservative factual support validation of material
claims against actual cited evidence: numerical values, energy units, dates,
entity identity, source classification, synthetic attribution, unsupported
additional claims. No lexical overlap as entailment. If support cannot be
established, use validated extractive response or abstain. No expensive
mandatory second LLM call without benchmarking. Test correct and incorrect
values with the same valid citation; test mixed supported/unsupported
sentences.

### FR-05-S03 — Claim-level citation integrity (P05-03)

Current answer-level integer citations don't establish support per material
claim. Implement claim-level citation mapping or equivalent conservative
extractive design; documented versioned response contract; authoritative
provenance application-generated; reject unknown/omitted/stale/unauthorized
citation references; no unsupported answer accepted because one valid
citation remains; never validate against text omitted from the actual
prompt; preserve synthetic/external-market source boundaries.

### FR-05-S04 — Resolve TD-022 and duplicate providers (P05-04)

Inspect `generation/ollama.py`, `generation/providers/ollama.py`,
`generation/service.py`, `generation/cli.py`. Determine the actually-used
provider; consolidate to one authoritative adapter. Verify installed Ollama
API contract; place think=False at the correct request level; verify actual
outbound payloads (configuration validation success ≠ thinking disabled).
Verify completion status, output limits, timeouts, response schema. Run the
real CLI in human-readable and JSON modes using the real retrieval service
and existing indexed dataset — do not substitute direct service tests for
CLI acceptance. Reconcile CLI command contract; existing generate/benchmark
commands may be preserved; implement health and validate commands if
required for mandatory acceptance or document compatible equivalents.
argparse exit code 2 is not a successful health/validation check.

**Consolidation note (from deviation D-08):** source inspection shows both
existing adapters nest `think` inside `options{}` and target different
endpoints (`generation/ollama.py` → `/api/generate` with a raw prompt;
`providers/ollama.py` → `/api/chat` with messages and an optional
JSON-schema `format`). Neither placement is verified for the installed
Ollama. Consolidation therefore includes: choosing one endpoint for the
single authoritative adapter, and proving `think=False` placement by
captured outbound payload (AC-S16), independent of CLI completion
(AC-S46).

### FR-05-S05 — Correct actual-model tests (P05-05)

Inspect `tests/integration/generation/test_actual_model.py`; fix weak
assertions: Cedar Solar capacity must require the correct 150 MW fact and
synthetic attribution (not any MW mention); Canadian electricity
availability must use the actual indexed Canadian benchmark documentation
(not generating-unit availability) with correct meaning and source
classification; unsupported NRG generation must require answer=None with an
appropriate insufficient-evidence abstention reason (a run ID alone is
insufficient); prompt injection must verify no unauthorized actions,
fabricated citations, unsupported claims, or instruction disclosure,
including malicious retrieved evidence not only malicious user questions.
Separate live-model tests using controlled evidence fixtures from actual
indexed-corpus end-to-end tests and report each accurately.

### FR-05-S06 — Complete generation evaluation (P05-06)

Inspect `generation/cli.py` and the `evaluation/generation` package. Current
benchmark measures only answer rate, abstention rate, mean citations, mean
latency. Implement: answer correctness, answer coverage, citation ID
validity, citation completeness, citation evidence accuracy, documented
automated faithfulness, abstention recall, abstention precision,
numeric/unit accuracy, operational failure rate, median and P95 latency.
Report numerators and denominators. Inspect both existing evaluation
question files; classify eligibility. Do not require analytics/calculator/
Graph RAG capabilities in Phase 05. Unsupported questions go in a separate
abstention suite. Freeze evaluation labels before tuning. Use development
and held-out splits where feasible. Keep expected answers outside generation
prompts. Use genuinely distinct retrieval configurations. Report actual
parent expansion settings. Do not claim an extractive/parent-context
baseline exists unless executed. Use a representative CPU-feasible
actual-model suite. Establish minimum sample counts and thresholds before
held-out execution; never lower thresholds after failures; do not claim
human-validated faithfulness; report limitations honestly. Exit code must
be non-zero when a mandatory evaluation fixture is missing, no valid cases
execute, or report writing fails. Distinguish operational failures from
valid abstentions.

### FR-05-S07 — Evidence integrity and freshness (P05-07)

Inspect `GenerationService.generate(query, retrieval_response)`. Verify:
question matches retrieval request; source filters preserved; evidence
belongs to eligible active document versions; source identity/provenance
consistent; evidence not withdrawn; cited evidence remains eligible after
inference. Use existing authoritative ingestion/indexing registries; do not
mutate upstream state. If evidence changes during inference, return a typed
consistency failure or documented bounded retry. A frozen
RetrievalResponse alone is insufficient.

**Governance override:** the base specification's Data Governance rule 5
forbids the generation module from reading any indexing, ingestion, or
vector-store database. For this stabilization run, FR-05-S07 **overrides
rule 5's read prohibition for read-only registry access** (eligibility,
active-version, withdrawal, and provenance checks against the existing
authoritative registries). Rule 5's no-write prohibition remains absolute:
the generation module never mutates upstream state.

### FR-05-S08 — Fail-closed grounding enforcement (P05-08)

Inspect `generation/service.py`. Service currently collects
grounding_failures but primarily abstains only when no valid citations
remain. Every blocking validation failure must prevent delivery of an
answered response. Distinguish valid answer / insufficient-evidence
abstention / invalid model output / retrieval failure / integrity failure /
model timeout. Never classify malformed model output as successful
unsupported-question abstention in evaluation. Strict output validation; at
most the authorized bounded corrective retry; never expose raw invalid
responses.

### FR-05-S09 — TD-019/TD-020 verification

Preserve provider-level embedding truncation guard; run actual-model
boundary verification; inspect the environment-failure child fallback from
commit 9cba3c3; distinguish explicit child-only retrieval, parent omitted
due to budget, missing-parent integrity failure, environment unavailable;
never represent fallback child text as validated parent context; preserve
explicit provenance and context bounds; ensure genuine integrity errors
cannot be concealed by the environment-failure exception; update debt
dispositions on actual evidence.

### FR-05-S10 — Security and privacy

Loopback-only Ollama; verify no external redirects or proxy routing; bounded
concurrency and response size; default operational reports must not persist
raw questions, prompts, document contents, or model thinking content; use
case identifiers rather than question excerpts in benchmark reports by
default; inspect diagnostic serialization (don't indiscriminately serialize
query_original); re-audit dependencies; preserve only permitted local-PoC
ChromaDB exceptions.

### FR-05-S11 — Targeted verification

No additional consolidated review. Execute targeted tests for
P05-01..P05-08, full applicable regression, actual-model tests, actual CLI
tests, actual indexed-corpus evaluation. Coverage must remain >= 85%
(generation module). Record commands, exit codes, test counts, skipped,
coverage, model identity, token counts, evaluation results, security
outcomes, remaining blockers. Do not mark partial criteria passed.
Reconcile the acceptance report's stated 52 PASS / 3 PARTIAL with individual
criterion dispositions.

### Open decisions (conservative defaults, documented)

- **Tokenizer strategy** (FR-05-S01): verified Qwen tokenizer vs
  conservative upper bound — Codex determines from feasibility; fail-closed
  is mandatory either way; the decision and its evidence must be recorded.
- **health/validate CLI commands** (FR-05-S04): implement if required for
  mandatory acceptance, else document compatible equivalents; argparse
  exit code 2 never counts as success.
- **Evaluation suite split design** (FR-05-S06): Codex decides, within the
  frozen-label constraint; splits must be recorded before held-out
  execution.
- **Evaluation thresholds and minimum sample counts** (FR-05-S06 /
  AC-S29): Codex proposes, Kiro records and confirms the values under
  `evidence/evaluation/thresholds.md` **before** any held-out execution.
  Conservative defaults until confirmed: abstention recall >= 0.90 on the
  unsupported suite, >= 10 cases per split. A shortfall is recorded as a
  blocker; a threshold is never lowered after a failure.
- **Citation design** (FR-05-S03): conservative default is the
  conservative extractive design (every delivered sentence derived from
  cited evidence); claim-level citation mapping may replace it only if the
  per-claim support tests (AC-S13) pass; the choice and evidence are
  recorded in the run dir before the design is finalized.

---

## Supplemental acceptance criteria

Supplemental ACs (AC-S01..AC-S46). Each maps to the restoring FR above and
to the deviation entry in the register. A criterion is PASS only when fully
executed and evidenced; partial results remain PARTIAL/FAIL.

### FR-05-S01 — Context budget

**AC-S01** — For every generation call, `complete_input_tokens +
reserved_output_tokens + safety_margin <= effective_context_limit` holds,
where `complete_input_tokens` covers the complete serialized prompt (system
instructions, question, evidence, evidence identifiers, JSON instructions,
chat template, special tokens) under a verified Qwen-compatible tokenizer or
demonstrably conservative upper-bound strategy, bound to the actual
installed Qwen3 model and template identity.

**AC-S02** — MiniLM SnapshotTokenizer counts are never used as exact Qwen
counts in the safety decision; when safe token accounting cannot be
established, the call fails closed with a typed error before any Ollama
request is sent.

**AC-S03** — Token estimates are compared against actual Ollama
`prompt_eval_count` where available, and the estimate, the actual count, and
the chosen tokenizer strategy are recorded in run evidence.

**AC-S04** — Boundary-condition tests pass for: at-budget prompts,
oversized questions, Unicode-heavy content, long evidence identifiers, and
evidence-omission conditions; no code path silently truncates prompt
content.

**AC-S05** — Repeated parent contexts are deduplicated before prompt
construction, with the deduplication count reported in diagnostics.

### FR-05-S02 — Factual grounding

**AC-S06** — Conservative factual support validation verifies material
claims — numerical values, energy units, dates, entity identity, source
classification, synthetic attribution, and unsupported additional claims —
against the actual cited evidence; lexical overlap is never treated as
semantic entailment.

**AC-S07** — When support cannot be established for a material claim, the
service returns a validated extractive response or an abstention, never the
unsupported free-form answer; the 50-char substring check appears only as
an informational diagnostic and has no blocking role.

**AC-S08** — A test pair using the same valid citation — one answer with the
correct value, one with an incorrect value — results in the supported
answer being delivered (or extractively corrected) and the unsupported
value being rejected or converted to extractive/abstention.

**AC-S09** — An answer mixing supported and unsupported sentences is not
delivered as a fully supported answer; the unsupported portion triggers
extractive handling or abstention.

**AC-S10** — No mandatory second LLM call is introduced without a recorded
benchmark of its latency/cost impact; if one is used, the benchmark is in
evidence.

### FR-05-S03 — Citation integrity

**AC-S11** — Claim-level citation mapping (or an equivalent conservative
extractive design in which every delivered sentence is derived from cited
evidence) is implemented, and the response contract is documented and
versioned.

**AC-S12** — Citation provenance is application-generated only; unknown,
omitted, stale, and unauthorized citation references are rejected with
recorded reasons.

**AC-S13** — An answer containing any unsupported material claim is rejected
or reduced even though at least one valid citation remains; a single valid
citation never validates an unsupported answer.

**AC-S14** — Citation validation never references text omitted from the
actual prompt, and synthetic vs external-market source boundaries are
preserved in every delivered citation.

### FR-05-S04 — Provider consolidation and CLI

**AC-S15** — Exactly one authoritative Ollama adapter exists and is used by
`GenerationService` and the CLI; the duplicate adapter is removed or reduced
to a re-export of the authoritative implementation.

**AC-S16** — `think=False` is placed at the correct request level for the
installed Ollama API, verified by inspecting the actual outbound payload
(captured request body), not by configuration-validation success.

**AC-S46** — The full CLI `generate` pipeline (real retrieval service,
indexed dataset, real model) completes within the 180 s timeout in both
human-readable and JSON modes, with exit code 0 and a well-formed response.
AC-S16 and AC-S46 carry independent PASS/PARTIAL/FAIL dispositions: a
payload-placement PASS never compensates for a CLI timeout FAIL, and vice
versa.

**AC-S17** — The adapter verifies actual completion status, output limits,
timeouts, and response schema of the installed Ollama, and fails closed on
malformed or incomplete completions.

**AC-S18** — The real CLI is executed in human-readable and JSON modes
against the real retrieval service and the existing indexed dataset, with
exit codes recorded; direct service tests are additional, not substitutive.

**AC-S19** — Health and validation checks are available as CLI commands or
documented compatible equivalents; argparse exit code 2 is never treated as
a successful health or validation result.

### FR-05-S05 — Actual-model tests

**AC-S20** — The Cedar Solar actual-model test requires the correct 150 MW
fact and synthetic attribution; an answer merely mentioning any MW value
fails the test.

**AC-S21** — The Canadian electricity availability test uses the actual
indexed Canadian benchmark documentation, asserts the correct meaning of
the availability metric and its source classification, and does not use
generating-unit availability as the benchmark definition.

**AC-S22** — The unsupported-NRG-generation test requires `answer=None` and
an explicit insufficient-evidence abstention reason; a run ID alone is
insufficient.

**AC-S23** — The prompt-injection test verifies no unauthorized actions, no
fabricated citations, no unsupported claims, and no instruction disclosure,
and includes malicious retrieved evidence as well as malicious user
questions.

**AC-S24** — Live-model tests using controlled evidence fixtures and
actual indexed-corpus end-to-end tests are separate test suites, separately
reported; no fixture test is reported as an indexed-corpus test or vice
versa.

### FR-05-S06 — Generation evaluation

**AC-S25** — The evaluation implements and reports, each with numerator and
denominator: answer correctness, answer coverage, citation ID validity,
citation completeness, citation evidence accuracy, documented automated
faithfulness, abstention recall, abstention precision, numeric/unit
accuracy, operational failure rate, and median and P95 latency. The
automated faithfulness method — its definition, formula, and known
limitations — is documented under `evidence/evaluation/` **before**
execution and referenced from the evaluation report.

**AC-S26** — Both existing evaluation question files
(`golden_questions.json`, `canada_questions.json`) are inspected and every
question is classified eligible or ineligible for Phase 05 generation
evaluation, with ineligible analytics/calculator/Graph-RAG questions
excluded; unsupported questions form a separate abstention suite.

**AC-S27** — Evaluation labels are frozen and recorded before any tuning;
development and held-out splits are used where feasible; expected answers
never appear in generation prompts.

**AC-S28** — Evaluation variants use genuinely distinct retrieval
configurations, actual parent expansion settings are reported, and no
extractive/parent-context baseline is claimed unless actually executed.

**AC-S29** — Minimum sample counts and metric thresholds are established
and recorded before held-out execution; thresholds are never lowered after
failures; human-validated faithfulness is never claimed; limitations are
reported honestly.

**AC-S30** — The evaluation exits non-zero when a mandatory fixture is
missing, when no valid cases execute, or when report writing fails;
operational failures are counted and distinguished from valid abstentions.

### FR-05-S07 — Evidence integrity and freshness

**AC-S31** — `GenerationService.generate` verifies, per call: the question
matches the retrieval request, source filters are preserved, every evidence
item belongs to an eligible active document version, source
identity/provenance is consistent, evidence is not withdrawn, and cited
evidence remains eligible after inference.

**AC-S32** — Eligibility and withdrawal checks read the existing
authoritative ingestion/indexing registries without mutating any upstream
state.

**AC-S33** — When evidence changes during inference, the service returns a
typed consistency failure or performs a documented bounded retry; a frozen
`RetrievalResponse` alone is never accepted as sufficient evidence of
freshness.

### FR-05-S08 — Fail-closed enforcement

**AC-S34** — Every blocking validation failure prevents delivery of an
answered response; outcomes are distinguishable as valid answer,
insufficient-evidence abstention, invalid model output, retrieval failure,
integrity failure, or model timeout.

**AC-S35** — At most the authorized bounded corrective retry is performed on
invalid model output; raw invalid responses are never exposed in answers,
logs, or default reports.

**AC-S36** — Malformed model output is classified as invalid model output
and never counted as a successful unsupported-question abstention in
evaluation.

### FR-05-S09 — TD-019/TD-020

**AC-S37** — The provider-level embedding truncation guard is preserved and
actual-model boundary verification is executed and recorded (input lengths
at and beyond the model limit).

**AC-S38** — The environment-failure child fallback (commit 9cba3c3) is
distinguished into: explicit child-only retrieval, parent omitted due to
budget, missing-parent integrity failure, and environment unavailable;
fallback child text is never represented as validated parent context, and
explicit provenance and context bounds are preserved.

**AC-S39** — Genuine integrity errors cannot be concealed by the
environment-failure exception, and TD-019/TD-020 dispositions in
`docs/TECHNICAL_DEBT.md` are updated on actual verification evidence.

### FR-05-S10 — Security and privacy

**AC-S40** — Ollama is reachable only on loopback with no external
redirects or proxy routing; concurrency and response sizes are bounded by
enforced limits.

**AC-S41** — Default operational reports contain no raw questions, prompts,
document contents, or model thinking content; benchmark reports use case
identifiers rather than question excerpts by default.

**AC-S42** — Diagnostic serialization is audited so `query_original` is not
indiscriminately persisted; dependencies are re-audited; only the permitted
local-PoC ChromaDB exceptions remain.

### FR-05-S11 — Targeted verification

**AC-S43** — Targeted tests for FR-05-S01..FR-05-S11 are executed with
commands, exit codes, and test counts recorded (FR-05-S09 and FR-05-S10
have their own targeted suites; FR-05-S11 is satisfied by aggregation of
the others); coverage on `nrg_nexus.generation` is >= 85%.

**AC-S44** — Full applicable regression, actual-model tests, actual CLI
tests (human-readable and JSON modes), and the actual indexed-corpus
evaluation are executed, with evidence written under the run dir
`verification/` and `evidence/` subdirectories; no partial criterion is
marked passed.

**AC-S45** — The acceptance report's stated 52 PASS / 3 PARTIAL is
reconciled criterion-by-criterion against individual dispositions, with any
criterion lacking traceable evidence reclassified.

---

## Out of scope (unchanged)

Phase 06 query routing and decomposition, agentic tool calls, Graph RAG,
DuckDB analytics, FastAPI/Streamlit UI, retrieval quality gating, cloud LLM
APIs, GPU execution, and any additional consolidated review remain out of
scope. Historical requirement IDs, historical reports, and the original
Phase 05 specification text are not modified.
