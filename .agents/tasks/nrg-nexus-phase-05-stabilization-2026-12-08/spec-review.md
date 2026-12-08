# Phase 05 Stabilization Specification Review — Revision 2

Reviewer: design-review subagent. This is a revision review: the prior
review (2026-12-08, CHANGES_REQUESTED, 8 findings) was re-checked against
the current specification set, then the changes were reviewed fresh.

Scope: `stabilization-requirements.md`, `stabilization-verification.md`,
`spec-deviation-register.md`, base `requirements.md`/`design.md`/`tasks.md`
(confirmed unmodified since commit 002dec7), ADRs 0013–0016, and the
implementation sources the claims rest on (`budget.py`, `grounding.py`,
`ollama.py`, `providers/ollama.py`, `service.py`, `config.py`, `cli.py`,
`indexing/versioning.py`, `docs/TECHNICAL_DEBT.md`).

## Prior findings — disposition

1. **HIGH — D-08 factual error (think placement / endpoint divergence):**
   **Closed.** D-08 now states both adapters nest `think` inside `options{}`
   (`generation/ollama.py` lines 96–100, `providers/ollama.py` lines
   115–116 — both verified against source), records the
   `/api/generate`-vs-`/api/chat` payload-shape divergence, and adds
   endpoint selection plus captured-payload placement as consolidation
   criteria. The FR-05-S04 consolidation note carries the same corrected
   facts.
2. **MEDIUM — governance rule 5 conflict:** **Closed.** FR-05-S07 states the
   override (read-only registry access permitted; no-write absolute), and
   D-04 carries the same governance note. The base `requirements.md` rule 5
   text was verified as quoted.
3. **MEDIUM — threshold floors / confirmation gate:** **Closed.** Open
   decisions now include abstention recall >= 0.90, >= 10 cases per split,
   and the Kiro-confirmation gate at `evidence/evaluation/thresholds.md`
   before held-out execution; mirrored in verification duty 5 and AC-S29.
4. **NIT — targeted-test range:** **Closed.** Duty 1 and AC-S43 now scope
   FR-05-S01..S11 with S09/S10 explicit and S11 by aggregation.
5. **MEDIUM — citation-design open decision:** **Closed.** Conservative
   extractive default recorded in both the requirements open-decisions
   list and the register; claim-level mapping only on AC-S13 evidence.
6. **NIT — AC-S16 bundling:** **Closed.** AC-S16 is now payload placement
   only; new AC-S46 covers CLI completion within the 180 s timeout, with
   explicitly independent dispositions.
7. **NIT — faithfulness documentation location:** **Closed.** AC-S25
   requires the method, formula, and limitations under
   `evidence/evaluation/` before execution; mirrored in duty 5 and the
   verification map.
8. **NIT — TD-019/020 evidence file:** **Closed.**
   `verification/td-019-020.md` added to the evidence layout.

## Mandate coverage re-check

- All seven weakened/omitted mandates are restored as mandatory
  (FR-05-S01..S11, AC-S01..AC-S46, all IDs present and unique). PASS.
- No historical requirement ID renumbered: base spec files show no commit
  after 002dec7 and no working-tree modifications; all restored mandates
  carry supplemental S-IDs. PASS.
- Register ground rule forbids conformance-based resolution; every D-entry
  ends unresolved until FR-05-Sxx verification; the response section does
  not convert any deviation to resolved. PASS.
- Verification duties cover targeted P05-01..P05-08 suites (S01..S11), full
  regression, actual-model, actual CLI human+JSON, indexed-corpus
  evaluation, coverage >= 85% with `--cov-fail-under=85`. PASS.
- Open decisions documented with conservative defaults. PASS (two residual
  polish items below).

## New findings (from the revision)

1. **MEDIUM — `docs/TECHNICAL_DEBT.md` TD-022 still records the false
   claim the register corrected, and the spec never requires fixing it.**
   TD-022's entry states "providers/ollama.py correctly passes think at
   top level" and its summary repeats it — the exact error the prior review
   found in D-08, now corrected in the register but still live in the debt
   ledger. Worse, TD-022's remediation plan ("Move think=False to
   top-level in ollama.py") may itself be wrong for the installed Ollama
   version (the register correctly says placement must be proven by
   captured payload). P05-04's mandate is "Resolve TD-022", yet
   `stabilization-requirements.md` requires debt-disposition updates on
   actual evidence only for TD-019/020 (AC-S39); nothing requires
   correcting or closing TD-022's entry, so a coder resolving P05-04
   could finish with the contradictory record intact.
   **Fix:** add to FR-05-S04 an AC (e.g. AC-S47): "TD-022's
   `docs/TECHNICAL_DEBT.md` entry is corrected on captured-payload
   evidence — the false 'providers/ollama.py passes think top-level' claim
   is removed, the verified placement is recorded, and the entry is closed
   or reclassified with the actual remediation" and list it in the
   D-08/FR-05-S04 verification map row.

2. **NIT — `effective_context_limit` and `reserved_output_tokens` are
   never defined numerically.** FR-05-S01 and AC-S01 use them as free
   variables; ADR 0014 pins `num_ctx=4096`, `num_predict=512`, margin 256.
   A coder could assume the model's full 262 144 window or reuse the
   weakened 3328 evidence budget.
   **Fix:** one sentence in FR-05-S01: "effective_context_limit = the
   configured `num_ctx` (currently 4096, per ADR 0014), reserved_output_
   tokens = `num_predict` (512), safety margin 256; changing any of these
   is recorded with rationale."

3. **NIT — AC-S46's 180 s bound has no stated remediation path.** TD-022
   records the pipeline currently times out at 180 s; the expected fix is
   the think-placement repair, but the spec does not say that raising
   `inference_timeout_s` (config.py, default 180) alone does not satisfy
   the AC, nor that an unmet 180 s bound is an acceptable recorded blocker
   rather than a mandate to tune the timeout.
   **Fix:** append to AC-S46: "the 180 s bound is the default
   `inference_timeout_s`; satisfying this AC by raising the timeout
   without fixing the underlying cause is not acceptance; if 180 s remains
   unmet after think-placement repair, record it as a blocker."

4. **NIT — D-09 internal AC-range inconsistency.** D-09's body says
   "Restored by: FR-05-S05 / AC-S20..AC-S24" while the summary table lists
   "AC-S20..AC-S23"; AC-S24 is assigned to D-07 in the same table.
   **Fix:** change D-09's body to "AC-S20..AC-S23" (fixture-vs-corpus
   separation, AC-S24, belongs to D-07), or note the shared AC explicitly.

5. **NIT — the evaluation split-design open decision has no conservative
   default.** The other decisions carry one; this entry says only "Codex
   decides, within the frozen-label constraint."
   **Fix:** append: "conservative default if held-out splitting is
   infeasible on CPU: development-only evaluation with the held-out
   deferral recorded as a blocker, never a claimed held-out result."

## Verified Assumptions

- `generation/ollama.py` targets `/api/generate` with `"think"` nested in
  `options{}` (lines 91–100); `providers/ollama.py` targets `/api/chat`
  with `messages` and optional `format`, `"think": False` nested in
  `options{}` (lines 110–116). D-08's corrected description matches source.
- `service.py` imports `.ollama.OllamaProvider`; `providers/ollama.py` is
  not referenced by the service. "Actually-used provider" claim holds.
- `budget.py` counts only `context_text` with the injected SnapshotTokenizer
  under `INPUT_BUDGET`/`SAFETY_MARGIN`; no complete-prompt accounting. D-01
  accurate.
- `grounding.py` implements the advisory 50-character substring window
  (Layer 4, ERR-GEN-011 warning). D-02 accurate.
- Base `requirements.md` Data Governance rule 5 reads "shall not write to
  or read from any indexing, ingestion, or vector-store database" — the
  override text in FR-05-S07/D-04 addresses it accurately.
- Base spec's benchmark note "No minimum thresholds are set in Phase 05"
  exists as quoted; FR-05-S06/AC-S29 restore threshold discipline.
- `indexing/versioning.py` exposes `active_versions()` (line 20) and
  `retire_document()` (line 131); read-only eligibility/withdrawal checks
  (FR-05-S07/AC-S32) are feasible.
- Base spec files unmodified since 002dec7; stabilization files are the
  only additions in the spec directory.
- `inference_timeout_s: int = 180` is the config default (config.py line
  35), so AC-S46's 180 s is a configurable bound, not a constant.

## Unverified/Wrong Assumptions

- **Wrong (in `docs/TECHNICAL_DEBT.md`, finding 1):** TD-022 asserts
  "providers/ollama.py correctly passes think at top level" — contradicted
  by source (line 116) and by the corrected register.
- **Unverified:** whether top-level or `options{}` placement is correct
  for the installed Ollama — the spec correctly defers this to
  captured-payload proof (AC-S16); neither the register nor this review
  settles it.
- **Unverified:** Qwen-compatible tokenizer availability under the
  no-tiktoken constraint — covered by the open decision with fail-closed
  mandatory either way.
- **Unverified:** that the CLI pipeline will complete within 180 s after
  think-placement repair — this is exactly what AC-S46 tests; failure is
  permitted to surface as a recorded blocker.

## Verdict

Prior findings: 8/8 closed. New findings: 0 HIGH, 1 MEDIUM (finding 1),
4 NIT. Any MEDIUM > 0 → **CHANGES_REQUESTED**.
Finding 1 is a localized edit (one new AC plus a verification-map row, plus
the register's D-09 range fix); findings 2–5 can ride along in the same
edit pass.
