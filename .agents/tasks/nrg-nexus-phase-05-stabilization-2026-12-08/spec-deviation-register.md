# Phase 05 Specification Deviation Register

Run: `.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/`
Date: 2026-12-08
Mode: Targeted stabilization and acceptance reconciliation (Master AI-SDLC v5.0).

## Sources compared

- **Original mandate:** the Phase 05 master orchestration requirements (user
  request of record; sections 3–11 of the original Phase 05 message, including
  P05-01..P05-08, TD-019/TD-020 verification, security/privacy, and targeted
  verification duties).
- **Actual specification:** `.kiro/specs/05-grounded-generation/requirements.md`,
  `design.md`, `tasks.md` (specification commit 002dec7, unchanged since).
- **Supporting decisions:** `docs/adr/0013-ollama-provider-selection.md`,
  `docs/adr/0014-context-budgeting-strategy.md`,
  `docs/adr/0015-citation-integrity-approach.md`,
  `docs/adr/0016-grounding-layer-design.md`.
- **Implementation reality (evidence, not resolution):**
  `src/nrg_nexus/generation/{budget,service,grounding,ollama,cli}.py`,
  `src/nrg_nexus/generation/providers/ollama.py` (duplicate adapter),
  `src/nrg_nexus/evaluation/generation/` (empty package),
  `tests/integration/generation/test_actual_model.py`,
  `docs/TECHNICAL_DEBT.md` (TD-019, TD-020, TD-022),
  `.agents/tasks/nrg-nexus-phase-05-grounded-generation-2026-12-07/accept-report.json`.

## Ground rule

A deviation is **not resolved** because the current implementation conforms to
the weakened specification, nor because historical acceptance reported the
criterion as passed. A deviation is resolved only when the corresponding
supplemental requirement (FR-05-Sxx) is implemented and verified under the
stabilization verification duties. Historical requirement IDs (FR-05-xxx,
AC-05-xxx) are left untouched; all restored mandates carry supplemental IDs.

---

## D-01 — Qwen-specific complete prompt token accounting

- **Original mandate:** Budget enforcement must account for the *complete
  serialized prompt* (system instructions, question, evidence, evidence
  identifiers, JSON instructions, chat template, special tokens, reserved
  output, safety margin) using a verified Qwen-compatible tokenizer or a
  demonstrably conservative upper-bound strategy, against the actual installed
  Qwen3 model and template identity; fail closed if safety cannot be
  established; never treat MiniLM counts as exact Qwen counts; compare against
  actual Ollama `prompt_eval_count`; verify boundary conditions; prevent
  silent truncation; deduplicate repeated parent contexts.
- **Weakened spec form:** FR-05-008/FR-05-009 and ADR 0014 count only
  `context_text` via the MiniLM `SnapshotTokenizer`, allocate all 3328 input
  tokens to evidence, and NFR-05-013 *mandates* MiniLM counting. The 256-token
  safety margin is asserted (150–200 tokens "approximately") but never
  accounts for chat template, special tokens, JSON instructions, question or
  identifiers. No `prompt_eval_count` comparison, no boundary-condition
  verification, no Unicode/long-identifier/oversized-question tests, no
  parent-context deduplication requirement.
- **Deviation:** The spec institutionalized a token model (MiniLM) that does
  not correspond to the Qwen3 tokenizer and omitted every completeness
  mechanism the master mandate required. Conformance of `budget.py` to this
  weakened design does not establish Qwen context safety.
- **Restored by:** FR-05-S01 / AC-S01..AC-S05
  (`.kiro/specs/05-grounded-generation/stabilization-requirements.md`).

## D-02 — Claim-level factual support

- **Original mandate:** Conservative factual support validation of material
  claims against the actual cited evidence (numerical values, energy units,
  dates, entity identity, source classification, synthetic attribution,
  unsupported additional claims); no lexical overlap as entailment; if
  support cannot be established, validated extractive response or abstain;
  50-char heuristic demoted to informational diagnostic; no unbenchmarked
  mandatory second LLM call.
- **Weakened spec form:** FR-05-030 and ADR 0016 make Layer 4 *advisory and
  non-blocking* by design: an answer with no extractive support is returned
  with only a warning (AC-05-030 asserts the answer "is still returned").
  The substring heuristic is the entire support check; no claim-level
  validation, no numeric/unit/date verification, no synthetic-attribution
  check, no mixed supported/unsupported sentence handling.
- **Deviation:** The spec explicitly permits unsupported answers, inverting
  the mandate. The implementation (grounding.py, 50-char window) conforms to
  the weakened spec; that conformance does not resolve the deviation.
- **Restored by:** FR-05-S02 / AC-S06..AC-S10.

## D-03 — Mandatory rejection of unsupported answers / fail-closed service flow

- **Original mandate:** Every blocking validation failure must prevent
  delivery of an answered response; outcome taxonomy distinguishing valid
  answer / insufficient-evidence abstention / invalid model output / retrieval
  failure / integrity failure / model timeout; at most one authorized bounded
  corrective retry; never expose raw invalid responses; malformed output
  never counted as successful abstention.
- **Weakened spec form:** FR-05-031 limits abstention triggers to empty
  evidence, model null/empty answer, schema failure, and zero valid
  citations. FR-05-029(b) makes over-length answers advisory; FR-05-030
  makes unsupported answers advisory. `service.py` collects
  `grounding_failures` but abstains primarily when no valid citations
  remain — grounding failure codes ride along in an answered response. No
  integrity/retrieval-failure outcome classes; no bounded corrective retry
  contract.
- **Deviation:** The service can deliver an answered response carrying
  recorded grounding failures; invalid model output and genuine abstention
  are not separated.
- **Restored by:** FR-05-S08 / AC-S34..AC-S36 (with FR-05-S02 for support
  enforcement).

## D-04 — Evidence freshness verification

- **Original mandate:** `GenerationService.generate(query, retrieval_response)`
  must verify that the question matches the retrieval request, source filters
  are preserved, evidence belongs to eligible active document versions,
  source identity/provenance is consistent, evidence is not withdrawn, and
  cited evidence remains eligible after inference; use authoritative
  ingestion/indexing registries without mutating upstream state; typed
  consistency failure or documented bounded retry when evidence changes
  during inference.
- **Weakened/omitted spec form:** No requirement in requirements.md, design.md
  or tasks.md performs any post-retrieval eligibility or freshness check. The
  spec treats the frozen `RetrievalResponse` as sufficient (design.md:
  "Phase 05 uses `context_text` as-is"; FR-05-002 handles only the empty
  case). Withdrawn documents, superseded versions, and request/response
  mismatch are never checked.
- **Deviation:** Freshness verification was entirely omitted from the spec;
  the implementation inherits the omission. (The base Data Governance rule 5
  compounds the omission by forbidding the registry reads the mandate
  requires — see the governance note below.)
- **Restored by:** FR-05-S07 / AC-S31..AC-S33.
- **Governance-rule conflict (noted):** the base spec's Data Governance rule
  5 forbids the generation module from reading any indexing/ingestion/vector
  database. FR-05-S07 **explicitly overrides rule 5's read prohibition for
  read-only registry access** (eligibility, active-version, and withdrawal
  checks via the existing registries); rule 5's no-write prohibition remains
  absolute. The override is also stated in `stabilization-requirements.md`
  under FR-05-S07.

## D-05 — Strict source governance (claim-level citation integrity)

- **Original mandate:** Claim-level citation mapping or an equivalent
  conservative extractive design; documented versioned response contract;
  authoritative application-generated provenance; reject unknown, omitted,
  stale and unauthorized citation references; no unsupported answer accepted
  because one valid citation remains; never validate against text omitted
  from the actual prompt; preserve synthetic and external-market source
  boundaries.
- **Weakened spec form:** FR-05-020..FR-05-023 and ADR 0015 define
  *answer-level* integer citations. A single valid index validates the whole
  answer; citation validation checks only `1 <= N <= len(prompt_items)`. No
  staleness check, no per-claim mapping, no contract versioning, no
  synthetic/external boundary enforcement at the claim level. ADR 0015
  deliberately rejects showing any governance fields to the model but never
  requires claim-level support.
- **Deviation:** Answer-level citations cannot establish that every material
  claim is supported; the spec weakened the mandate to index-range checking.
- **Restored by:** FR-05-S03 / AC-S11..AC-S14 (freshness portion in
  FR-05-S07).

## D-06 — Comprehensive generation evaluation

- **Original mandate:** Answer correctness, coverage, citation ID validity,
  citation completeness, citation evidence accuracy, documented automated
  faithfulness, abstention recall and precision, numeric/unit accuracy,
  operational failure rate, median and P95 latency; numerators and
  denominators reported; question-file eligibility classification; separate
  abstention suite; frozen labels before tuning; development/held-out splits;
  expected answers outside prompts; genuinely distinct retrieval
  configurations; actual parent expansion settings reported; no unexecuted
  baseline claims; CPU-feasible representative actual-model suite;
  pre-established minimum sample counts and thresholds never lowered; no
  human-validated-faithfulness claims; non-zero exit on missing fixture, no
  valid cases, or report failure; operational failures distinguished from
  abstentions.
- **Weakened spec form:** FR-05-036 and the Benchmark methodology section
  measure only answer rate, abstention rate, mean citations, mean latency,
  and explicitly state "**No minimum thresholds are set in Phase 05**".
  `evaluation/generation/` is an empty package; the benchmark lives inline in
  `cli.py`. No correctness, coverage, citation-validity, faithfulness,
  abstention recall/precision, numeric accuracy, P95, or failure-rate
  metric; no splits; no frozen labels; no threshold discipline.
- **Deviation:** The spec reduced the mandated comprehensive evaluation to a
  four-metric smoke benchmark with no thresholds.
- **Restored by:** FR-05-S06 / AC-S25..AC-S30.

## D-07 — Actual indexed-corpus end-to-end verification

- **Original mandate:** Run the actual CLI in human-readable and JSON modes
  using the real retrieval service and existing indexed dataset; actual
  indexed-corpus end-to-end tests separated from controlled-fixture live-model
  tests and reported accurately; do not substitute direct service tests for
  CLI acceptance.
- **Weakened/omitted spec form:** AC-05-041/042 specify CLI runs but the
  acceptance evidence (accept-report.json) substitutes direct service tests;
  TD-022 records that the full-pipeline CLI `generate` times out at 180 s and
  that "service called directly (bypassing CLI retrieval overhead) works
  correctly". The spec contains no requirement that the actual indexed corpus
  be used end-to-end through the CLI.
- **Deviation:** CLI acceptance was claimed via paths that do not exercise
  the real CLI-with-retrieval pipeline on the indexed corpus.
- **Restored by:** FR-05-S04 / AC-S18, FR-05-S05 / AC-S24, and FR-05-S11 /
  AC-S44.

## D-08 — Duplicate providers and TD-022 (Ollama adapter consolidation)

- **Original mandate:** Determine the actually-used provider; consolidate to
  one authoritative adapter; verify the installed Ollama API contract; place
  `think=False` at the correct request level, verified via actual outbound
  payloads; verify completion status, output limits, timeouts, response
  schema; reconcile the CLI command contract; implement health and validate
  commands or document compatible equivalents; argparse exit code 2 is not a
  successful check.
- **Weakened spec form:** The spec's module structure lists `ollama.py` only;
  `providers/ollama.py` exists without spec basis. Source inspection confirms:
  `generation/ollama.py` targets `POST /api/generate` with a raw serialized
  `prompt` and passes `"think": self._config.think` **inside `options{}`**
  (line 96–100); `generation/providers/ollama.py` targets `POST /api/chat`
  with a `messages` array and an optional JSON-schema `format` field, and also
  nests `"think": False` **inside `options{}`** (line 115–116). **Neither
  adapter places `think` at the request top level**, and the two adapters
  use different endpoints with incompatible payload shapes
  (`/api/generate` + raw prompt vs `/api/chat` + messages + schema). The
  correct placement for the *installed* Ollama API version is not established
  by either adapter and must be verified by captured outbound payload
  (AC-S16). The spec never requires outbound-payload verification
  (AC-05-003 checks the request body includes parameters, not that they are
  effective), and defines no health/validate commands.
- **Deviation:** Two divergent adapters exist on different endpoints with
  unverified `think` placement in both; consolidation cannot proceed by
  trusting either adapter's current placement. Configuration-validation
  success is treated as proof that thinking is disabled.
- **Consolidation criteria (added):** pick one endpoint
  (`/api/generate` or `/api/chat`) for the single authoritative adapter; the
  other adapter is deleted or reduced to a re-export (AC-S15); `think=False`
  placement is proven against the installed Ollama by captured outbound
  payload (AC-S16), and CLI completion within the 180 s timeout is verified
  independently (AC-S46, split out of the former AC-S16).
- **Restored by:** FR-05-S04 / AC-S15, AC-S16, AC-S17, AC-S46 (CLI completion),
  with AC-S18/S19 covering the CLI acceptance.

## D-09 — Weak actual-model test assertions

- **Original mandate:** Cedar Solar test must require the correct 150 MW
  fact and synthetic attribution (not any MW mention); Canadian electricity
  availability must use the actual indexed Canadian benchmark documentation
  (not generating-unit availability) with correct meaning and source
  classification; unsupported NRG generation must require `answer=None` with
  an appropriate insufficient-evidence abstention reason (a run ID alone is
  insufficient); prompt injection must verify no unauthorized actions,
  fabricated citations, unsupported claims, or instruction disclosure,
  including malicious retrieved evidence.
- **Weakened spec form:** The spec has no requirements for these test
  semantics at all — test content was left to implementation. TD-022's note
  that "all 4 actual_model tests pass" therefore certifies assertions the
  master mandate never sanctioned (any-MW acceptance, run-ID-only
  abstention, user-question-only injection).
- **Deviation:** The acceptance value "four actual-model tests passed" rests
  on assertions weaker than the mandate.
- **Restored by:** FR-05-S05 / AC-S20..AC-S24.

## D-10 — TD-019/TD-020 verification omitted

- **Original mandate:** Preserve the provider-level embedding truncation
  guard; run actual-model boundary verification; inspect the
  environment-failure child fallback from commit 9cba3c3; distinguish
  explicit child-only retrieval, parent omitted due to budget,
  missing-parent integrity failure, environment unavailable; never represent
  fallback child text as validated parent context; preserve explicit
  provenance and context bounds; ensure genuine integrity errors cannot be
  concealed by the environment-failure exception; update debt dispositions on
  actual evidence.
- **Weakened spec form:** TECHNICAL_DEBT.md marks TD-019/TD-020 "resolved"
  on the strength of commits 2bfc889/d5b6ec1 without the mandated
  actual-model boundary verification, and design.md documents the child
  fallback ("`context_text` falls back to `chunk.text`") without the
  four-way distinction or the concealment guard.
- **Deviation:** Debt dispositions were recorded without the mandated
  verification; fallback child text may be delivered without a validated
  parent-context representation.
- **Restored by:** FR-05-S09 / AC-S37..AC-S39.

## D-11 — Security/privacy omissions in diagnostics and reports

- **Original mandate:** Loopback-only Ollama with no external redirects or
  proxy routing; bounded concurrency and response size; default operational
  reports must not persist raw questions, prompts, document contents, or
  model thinking content; case identifiers rather than question excerpts in
  benchmark reports; audited diagnostic serialization (`query_original`
  not indiscriminately serialized); re-audited dependencies; only permitted
  local-PoC ChromaDB exceptions.
- **Weakened spec form:** FR-05-033 *requires* `query_original` in
  `GenerationDiagnostics`, and NFR-05-011's no-leak rule is scoped to
  evidence text and prompts while `query_original` flows into every
  generation report (FR-05-034). The spec sets no concurrency bound, no
  response-size bound, and no benchmark-report question-redaction rule
  (AC-05-044 benchmark writes per-question results).
- **Deviation:** Default reports persist raw questions via
  `query_original`; the spec sanctions it.
- **Restored by:** FR-05-S10 / AC-S40..AC-S42.

## D-12 — Acceptance reconciliation and targeted verification duties

- **Original mandate:** Targeted tests for P05-01..P05-08, full applicable
  regression, actual-model tests, actual CLI tests, actual indexed-corpus
  evaluation; coverage >= 85% on `nrg_nexus.generation`; record commands,
  exit codes, test counts, skips, coverage, model identity, token counts,
  evaluation results, security outcomes, remaining blockers; no partial
  criterion marked passed; reconcile the reported 52 PASS / 3 PARTIAL
  against individual criterion dispositions.
- **Weakened spec form:** The spec's acceptance section defines no
  stabilization verification procedure, and the historical accept-report
  aggregates "52 acceptance criteria passed and 3 partial" without per-criterion
  dispositions traceable to the original mandate.
- **Deviation:** Acceptance state is asserted, not reconciled; partial
  criteria were not held open.
- **Restored by:** FR-05-S11 / AC-S43..AC-S45, and the full duties in
  `.kiro/specs/05-grounded-generation/stabilization-verification.md`.

---

## Summary

| ID | Deviation | Restoring requirement | Restoring ACs |
|----|-----------|----------------------|--------------|
| D-01 | Qwen token accounting | FR-05-S01 | AC-S01..AC-S05 |
| D-02 | Claim-level factual support | FR-05-S02 | AC-S06..AC-S10 |
| D-03 | Mandatory rejection / fail-closed | FR-05-S08 | AC-S34..AC-S36 |
| D-04 | Evidence freshness | FR-05-S07 | AC-S31..AC-S33 |
| D-05 | Strict source governance | FR-05-S03 | AC-S11..AC-S14 |
| D-06 | Comprehensive evaluation | FR-05-S06 | AC-S25..AC-S30 |
| D-07 | Indexed-corpus E2E via CLI | FR-05-S04/S05/S11 | AC-S18, AC-S24, AC-S44 |
| D-08 | Duplicate providers / TD-022 | FR-05-S04 | AC-S15..S17, AC-S46, AC-S18/S19 |
| D-09 | Weak actual-model assertions | FR-05-S05 | AC-S20..AC-S23 |
| D-10 | TD-019/TD-020 verification | FR-05-S09 | AC-S37..AC-S39 |
| D-11 | Security/privacy omissions | FR-05-S10 | AC-S40..AC-S42 |
| D-12 | Acceptance reconciliation | FR-05-S11 | AC-S43..AC-S45 |

12 deviations registered; none resolved by conformance to the weakened
specification. Restoration text: `stabilization-requirements.md`; verification
duties: `stabilization-verification.md` (both in
`.kiro/specs/05-grounded-generation/`).

## Open decisions (conservative defaults, documented, not silently decided)

- **Tokenizer strategy** (verified Qwen tokenizer vs conservative upper
  bound): Codex determines from feasibility; both paths satisfy FR-05-S01,
  fail-closed is mandatory either way; the decision and its evidence are
  recorded in the run dir.
- **Health/validate CLI commands:** implement if required for mandatory
  acceptance, else document compatible equivalents; argparse exit code 2
  never counts as a successful check.
- **Evaluation suite split design:** Codex decides, within the frozen-label
  constraint of FR-05-S06; splits recorded before held-out execution.
- **Evaluation thresholds and minimum sample counts** (FR-05-S06 /
  AC-S29): Codex proposes, Kiro records and confirms the values under
  `evidence/evaluation/thresholds.md` **before** any held-out execution.
  Conservative defaults until confirmed: abstention recall >= 0.90 on the
  unsupported suite, >= 10 cases per split. If the CPU-feasible suite
  cannot reach a default, the shortfall is recorded as a blocker; a
  threshold is never lowered after a failure to convert FAIL into PASS.
- **Citation design** (FR-05-S03): conservative default is the
  **conservative extractive design** (every delivered sentence derived from
  cited evidence). Claim-level citation mapping may replace the default
  only if the per-claim support tests (AC-S13) pass; the choice and its
  evidence are recorded in the run dir before the design is finalized.

---

## Response to spec review (gate verdict CHANGES_REQUESTED, 2026-12-08)

All eight findings addressed; none backlogged or ignored.

1. **D-08 factual error (HIGH):** corrected. D-08 now states both adapters
   nest `think` inside `options{}` (verified against source:
   `generation/ollama.py` lines 96–100, `providers/ollama.py` lines
   115–116), records the `/api/generate`-vs-`/api/chat` payload-shape
   divergence, and makes endpoint selection plus captured-payload `think`
   placement (AC-S16) explicit consolidation criteria for FR-05-S04.
2. **Governance rule 5 conflict (MEDIUM):** resolved. D-04 carries a
   governance note; FR-05-S07 in `stabilization-requirements.md` states the
   override (read-only registry access permitted, no-write absolute).
3. **Threshold floors (MEDIUM):** resolved. Open decisions now include
   conservative floors (abstention recall >= 0.90 on the unsupported
   suite, >= 10 cases per split) and the Kiro-confirmation gate at
   `evidence/evaluation/thresholds.md` before held-out execution.
4. **Targeted-test range (NIT):** resolved. Verification duty 1 and AC-S43
   now scope to FR-05-S01..S11 (S09/S10 explicit, S11 by aggregation).
5. **Citation-design open decision (MEDIUM):** resolved. Conservative
   extractive design recorded as the default; claim-level mapping
   permitted only on AC-S13 evidence; the choice is recorded in the run
   dir.
6. **AC-S16 bundling (NIT):** resolved. AC-S16 now covers only the
   captured-payload `think` placement proof; new AC-S46 covers CLI
   completion within the 180 s timeout, with independent PASS/PARTIAL/FAIL
   dispositions.
7. **Faithfulness documentation (NIT):** resolved. AC-S25 requires the
   method, formula, and limitations documented under `evidence/evaluation/`
   before execution and referenced from the report.
8. **TD-019/020 evidence file (NIT):** resolved. `verification/td-019-020.md`
   added to the verification evidence layout.
