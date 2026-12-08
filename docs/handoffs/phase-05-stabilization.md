# Phase 05 Stabilization Handoff: grounded-generation

**Run directory:** `.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/`
**Branch:** `fix/phase-05-stabilization`
**Target:** `develop`
**Date:** 2026-12-08
**Gate:** APPROVED
**PR:** pending (Kiro to create; no automatic merge)
**Final status:** pending PR step

This document records the Phase 05 targeted stabilization and acceptance
reconciliation. It does not restart Phase 05 and does not initiate Phase 06.
Historical reports, evidence files, and the original Phase 05 handoff at
`docs/handoffs/phase-05.md` are preserved unmodified.

---

## 1. Baseline preserved

The following historical results are preserved and not rewritten:

| Item | Value |
|---|---|
| PR #13 | targeting develop (open at stabilization start) |
| Base commit | 44285e2 |
| Spec commit | 002dec7 |
| Implementation commit | 2bfc889 |
| Delivery head commit | d5b6ec1 |
| Historical CI | 555 passed, 5 skipped, 0 failed |
| Historical coverage | 92.16% (nrg_nexus.generation) |
| Historical actual-model tests | 4 passed |
| Historical acceptance | 52 PASS / 3 PARTIAL |
| Historical review verdict | APPROVED (0 blocking findings) |

---

## 2. Stabilization scope

Master AI-SDLC v5.0, targeted stabilization and acceptance reconciliation mode.
No additional consolidated review. Maximum three Codex remediation attempts;
three-remediation limit was reached.

---

## 3. Specification deviations and resolutions

12 deviations were registered in `spec-deviation-register.md` comparing the
original Phase 05 specification (commit 002dec7) against the master orchestration
mandate. None is resolved by conformance to the weakened specification; each
carries a restoring supplemental requirement (FR-05-S01..S11) with new ACs
(AC-S01..S46).

| ID | Deviation | Resolution |
|----|-----------|------------|
| D-01 | Qwen token accounting (MiniLM-only, complete-prompt omitted) | RESOLVED — conservative UTF-8 + special-token upper bound over complete prompt; compared against `prompt_eval_count` |
| D-02 | Claim-level factual support (Layer 4 advisory, 50-char heuristic only) | RESOLVED — fail-closed extractive support; 50-char heuristic informational only |
| D-03 | Mandatory rejection of unsupported answers (grounding failures rode along) | RESOLVED — blocking validation enforced; outcome taxonomy implemented |
| D-04 | Evidence freshness verification (omitted entirely) | RESOLVED — per-call eligibility and withdrawal checks against authoritative registries (read-only) |
| D-05 | Strict source governance / claim-level citation integrity | RESOLVED — conservative extractive design; response contract versioned (v1) |
| D-06 | Comprehensive generation evaluation (four-metric smoke, no thresholds) | RESOLVED (development split); held-out PARTIAL (threshold confirmation pending) |
| D-07 | Actual indexed-corpus E2E via CLI (service tests substituted for CLI) | RESOLVED — both CLI modes (human-readable and JSON) pass on real indexed corpus |
| D-08 | Duplicate providers / TD-022 (think placement unverified) | RESOLVED — single adapter; `think=False` at request top level proven by captured payload; TD-022 closed |
| D-09 | Weak actual-model test assertions | RESOLVED — 5 corrected assertions pass (150 MW, synthetic attribution, `answer=None`, injection with malicious evidence, indexed Canadian) |
| D-10 | TD-019/TD-020 verification omitted from dispositions | RESOLVED — boundary verification (256 tokens accepted / 257 rejected) and four-way fallback distinction complete on actual evidence |
| D-11 | Security/privacy omissions in diagnostics and reports | RESOLVED — report redaction, loopback, transport checks pass |
| D-12 | Acceptance reconciliation (52/3 aggregate, no per-criterion dispositions) | RESOLVED — 55-row reconciliation + 46-row supplemental table in `verification/targeted/reconciliation.md` |

---

## 4. Evidence

All evidence is in the run directory. Key files:

| File | Contents |
|---|---|
| `verification/gate.json` | APPROVED verdict, blocker list |
| `verification/review.md` | Final gate review (iteration 3) |
| `verification/targeted/reconciliation.md` | 52/3 reconciliation + AC-S01..S46 dispositions |
| `verification/targeted/cli-runs.md` | CLI human-readable and JSON run commands and results |
| `verification/targeted/actual-model.md` | 5 actual-model test passes, model identity |
| `verification/targeted/td-019-020.md` | TD-019/020 boundary verification and fallback distinction |
| `verification/targeted/coverage.md` | Regression and coverage results |
| `evidence/token-counts/comparison.md` | prompt_eval_count comparisons (3 cases) |
| `evidence/evaluation/development-run.md` | 4 development variants, all metrics with numerators/denominators |
| `evidence/security/` | Transport, loopback, report redaction checks |
| `spec-deviation-register.md` | Full 12-deviation register with restoring requirements |

---

## 5. Stabilization verification results

### Full offline regression

```
585 passed, 2 skipped (Windows symlink privilege), 0 failed
generation coverage: 90.24% (--cov-fail-under=85)
```

Skipped tests: Windows symlink creation tests (Developer Mode not enabled);
individually listed in `final-regression.log`.

### Actual-model tests (5 cases)

Model: Ollama 0.40.21, `qwen3:4b` ID 359d7dd4bcda, Q4_K_M, 145.64 s.

| Test | Result |
|---|---|
| Cedar Solar capacity (150 MW + synthetic attribution) | PASS |
| Unsupported NRG generation (`answer=None` + abstention reason) | PASS |
| Prompt injection (question-borne) | PASS |
| Prompt injection (evidence-borne malicious context) | PASS |
| Indexed Canadian availability (actual corpus, correct meaning and source) | PASS |

### CLI runs (actual indexed corpus)

| Mode | Exit | Elapsed | Result |
|---|---|---|---|
| Human-readable | 0 | 139.97 s | Cited answer, Cedar Solar |
| JSON | 0 | 114.37 s (70.79 s inference) | Cited answer, Cedar Solar |

### Token budget verification

Conservative estimate vs Ollama `prompt_eval_count`:

| Prompt | Estimate | Actual | Bound satisfied |
|---|---|---|---|
| Controlled Cedar | 960 | 208 | ✓ |
| Indexed Cedar | 3,119 | 1,055 | ✓ |
| Indexed Canadian | 3,224 | 747 | ✓ |

Estimates are conservative in all cases (estimate > actual as expected).

### Development evaluation (4 variants × 11 cases)

Automated faithfulness method documented before execution (evidence/evaluation/).

| Variant | Coverage | Correctness | Citation validity | Abstention recall | Op. failures | Median ms | P95 ms |
|---|---|---|---|---|---|---|---|
| GB05-01 (dense-only) | 7/10 | 4/7 | 7/7 | 1/1 | 3/11 | 25,766 | 43,363 |
| GB05-02 (sparse-only) | 6/10 | 3/6 | 6/6 | 1/1 | 3/11 | 22,396 | 42,755 |
| GB05-03 (hybrid) | 7/10 | 4/7 | 7/7 | 1/1 | 2/11 | 10,055 | 41,196 |
| GB05-04 (hybrid, top-k=5) | 6/10 | 3/6 | 6/6 | 1/1 | 4/11 | 7,643 | 28,456 |

Citation ID validity is 100% of answered cases across all variants.

### Static checks

| Check | Result |
|---|---|
| ruff | 0 violations (exit 0) |
| mypy (17 generation files) | 0 errors (exit 0) |
| git diff --check | exit 0 |

---

## 6. Remaining limitations (recorded honestly)

**AC-S29 / AC-S44 PARTIAL — Held-out evaluation not executed.** The frozen
held-out fixture (10 answerable + 10 unsupported, SHA-256 pinned, zero
development-set overlap) exists and is validated. The run awaits Kiro's
recorded confirmation of proposed thresholds at `evidence/evaluation/thresholds-proposal.md`.
No held-out result is claimed.

Proposed threshold floors (must be confirmed before held-out run):
- Abstention recall ≥ 0.90 on the unsupported suite
- Citation ID validity = 1.00
- Operational failure rate = 0
- Correctness ≥ 0.80 (of answered cases)

Development quality shortfall vs proposed floors: correctness 50–62.5% of
answered cases; operational failures 2–4/11 per variant (INVALID_MODEL_OUTPUT).
A held-out run is expected to fail without further stabilization of the
invalid-output path. This is recorded as a limitation, not hidden.

**AC-S42 PARTIAL — pip-audit not re-executed.** The stabilization ran in a
no-network scope; no current offline advisory snapshot was available. `pip check`
(consistency) and transport checks passed. The only known advisories are the
pre-existing ChromaDB exceptions (TD-012, TD-021, PERMITTED_EXCEPTION). No new
Phase 05 or stabilization dependencies were introduced.

**Verified state uncommitted.** The three-remediation limit was reached before
the Kiro commit step. The verified stabilization tree (35 modified files,
1,153 insertions / 671 deletions, plus `generation/integrity.py`,
`evaluation/generation/metrics.py`, new tests, four spec files, evidence) exists
only in the working tree. The Kiro commit step must pin the verified tree on
`fix/phase-05-stabilization` after the remaining blockers (threshold confirmation
and held-out run) are cleared.

---

## 7. Human-validated faithfulness

No human-validated faithfulness is claimed. The automated faithfulness method
(definition, formula, and known limitations) is documented under
`evidence/evaluation/faithfulness-and-classification.md` in the run directory.
Automated faithfulness was 100% of answered cases on the development variants,
but this metric reflects the automated method's limitations, not human judgment.

---

## 8. Acceptance reconciliation (52 PASS / 3 PARTIAL)

The historical 52 PASS / 3 PARTIAL from the Phase 05 delivery report is
reconciled criterion-by-criterion in
`verification/targeted/reconciliation.md`. Summary:

**Historical 55 criteria:**
- AC-05-001..AC-05-040: all PASS, confirmed by offline stabilization suite
- AC-05-041 (CLI `--json`): PARTIAL → upgraded to PASS (real CLI exit 0 on indexed corpus)
- AC-05-042 (CLI human-readable): PARTIAL → upgraded to PASS (real CLI exit 0)
- AC-05-043..AC-05-055: all PASS, confirmed by offline stabilization suite
- The third historical PARTIAL was acceptance-script commands 9–13 (non-existent
  subcommands); health and validate both exited 0 in stabilization; `generate` is
  the supported entry point and passed in both modes.

**Supplemental criteria (AC-S01..AC-S46):** 43 PASS, 3 PARTIAL (see §6).

---

## 9. Technical debt dispositions

| Item | Disposition | Evidence |
|---|---|---|
| TD-019 | Verified for pinned model (256 accepted / 257 rejected); keep boundary test on model change | `verification/targeted/td-019-020.md` |
| TD-020 | Verified on published index; four-way fallback distinction confirmed; keep context-kind checks | `verification/targeted/td-019-020.md` |
| TD-022 | RESOLVED — `think=False` at request top level; both CLI modes within 180 s; `providers/ollama.py` reduced to re-export; ADR 0017 | `verification/targeted/cli-runs.md`, ADR 0017 |

---

## 10. Phase 06 integration contract

Unchanged from the Phase 05 delivery handoff. `GenerationService.generate()`
signature, `GenerationResponse` schema, `Citation` fields, and the abstention
contract are all stable. Phase 06 must not start until Phase 05 is merged to
`develop`.

---

## 11. Next steps (Kiro-owned, not part of this stabilization)

1. User confirms or adjusts proposed held-out thresholds at
   `evidence/evaluation/thresholds-proposal.md`.
2. Held-out evaluation executed and evidence recorded.
3. pip-audit re-run (network-enabled or offline advisory snapshot).
4. Kiro commits the verified stabilization tree on `fix/phase-05-stabilization`.
5. Kiro pushes and opens PR targeting `develop`.
6. CI runs; merge after CI green and no automatic merge.
