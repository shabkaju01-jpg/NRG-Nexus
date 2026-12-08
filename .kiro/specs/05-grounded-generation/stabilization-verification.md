# Phase 05 Stabilization Verification — Codex Duties

Verification specification for the Phase 05 targeted stabilization run
(`.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/`). Governs how
the supplemental requirements in `stabilization-requirements.md`
(FR-05-S01..S11, AC-S01..S46) are verified. There is no additional
consolidated review; this document defines the targeted verification that
replaces it.

## General duties

1. **Targeted tests, per requirement.** Execute targeted tests for
   FR-05-S01 through FR-05-S11 (one suite or clearly labeled test group per
   requirement; FR-05-S09 and FR-05-S10 are included with their own
   targeted suites, and FR-05-S11 is satisfied by aggregation of the
   others). Each targeted test must fail if the corresponding
   supplemental AC is unmet; tests written to pass against the weakened
   historical spec are not acceptance tests.
2. **Full applicable regression.** Run the full applicable regression suite
   (unit + integration, with live-model suites run separately where the
   environment permits). Record command, exit code, passed/failed/skipped
   counts, and total duration.
3. **Actual-model tests.** Run the corrected actual-model suite
   (FR-05-S05 / AC-S20..AC-S24) against the real installed Ollama Qwen3 4B
   instance, with model identity recorded (`ollama show` output or
   equivalent).
4. **Actual CLI tests.** Execute `python -m nrg_nexus.generation.cli` in
   human-readable and JSON modes, through the real retrieval service and the
   existing indexed dataset — not through direct service calls. Record the
   exact commands, exit codes, and captured stdout (redacted per FR-05-S10).
5. **Actual indexed-corpus evaluation.** Execute the complete generation
   evaluation (FR-05-S06) on the indexed corpus with the frozen labels,
   development/held-out splits, and pre-established minimum sample counts
   and thresholds; record the threshold values as established *before*
   execution and never lower them afterward. Thresholds and minimum
   sample counts are proposed by Codex and recorded and confirmed by Kiro
   under `evidence/evaluation/thresholds.md` before any held-out run;
   conservative floors apply until confirmed (abstention recall >= 0.90
   on the unsupported suite, >= 10 cases per split, or a recorded
   blocker). The automated faithfulness method, formula, and limitations
   are documented under `evidence/evaluation/` before execution.
6. **Coverage.** `nrg_nexus.generation` coverage must remain >= 85%, measured
   with `pytest --cov=nrg_nexus.generation --cov-fail-under=85`; the number
   and the command are recorded.
7. **Dependency/security audit.** Re-run `pip-audit` (or the established
   equivalent) and the dependency review; confirm only the permitted
   local-PoC ChromaDB exceptions remain; confirm loopback-only Ollama and
   the no-external-redirect/proxy property (AC-S40).
8. **No partial passes.** A criterion is marked PASS only when its
   acceptance condition is fully executed and evidenced. Otherwise it stays
   PARTIAL or FAIL and appears in the remaining-blockers list. The
   historical acceptance report's "52 PASS / 3 PARTIAL" must be reconciled
   criterion-by-criterion (AC-S45); any criterion whose evidence does not
   cover the restored mandate is reclassified under the supplemental ACs.

## Evidence layout

All evidence is written under the run directory:

```
.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/
├── spec-deviation-register.md        (written by Kiro, read-only for Codex)
├── verification/
│   ├── targeted-tests-P05-01..08.md  per-requirement: commands, exit codes,
│   │                                 test counts, targeted AC dispositions
│   │                                 (S09/S10 suites listed here too)
│   ├── regression.md                 full regression command + counts
│   ├── actual-model.md               model identity, tests, counts
│   ├── cli-runs.md                   human-readable + JSON CLI runs
│   ├── td-019-020.md                 embedding truncation guard,
│   │                                 actual-model boundary verification,
│   │                                 four-way fallback distinction
│   │                                 (AC-S37/S38), TD dispositions
│   ├── coverage.md                   coverage command + percentage
│   ├── dependency-audit.md           audit output disposition
│   └── reconciliation.md             AC-by-AC reconciliation of 52/3
└── evidence/
    ├── token-counts/                 prompt_eval_count comparisons,
    │                                 tokenizer strategy decision + proof
    ├── outbound-payloads/            captured Ollama request bodies
    │                                 (think placement proof)
    ├── evaluation/                   frozen labels, splits, thresholds,
    │                                 per-metric numerators/denominators,
    │                                 full evaluation report
    └── security/                     loopback/no-redirect checks,
                                      report redaction checks
```

Every file must state the command(s) run, the exit code(s), and the result.
Skipped tests must be listed individually with the skip reason. Record
evidence, not invented results.

## Per-requirement verification map

| Requirement | Targeted verification | ACs |
|---|---|---|
| FR-05-S01 | Budget/tokenizer tests incl. boundary conditions, Unicode, long identifiers, oversized questions, evidence omission, dedup; `prompt_eval_count` comparison recorded | AC-S01..S05 |
| FR-05-S02 | Same-citation correct/incorrect value pair; mixed supported/unsupported sentences; second-call benchmark if applicable | AC-S06..S10 |
| FR-05-S03 | Claim-level mapping/extractive design tests; stale/unknown/omitted/unauthorized reference rejection; synthetic/external boundary tests | AC-S11..S14 |
| FR-05-S04 | Single-adapter confirmation (endpoint selection recorded); outbound payload capture proving `think=False` placement (AC-S16, independent of AC-S46); CLI human + JSON runs on real service + indexed dataset (AC-S18, AC-S46 for completion within timeout); health/validate (or equivalents) exit codes | AC-S15..S19, AC-S46 |
| FR-05-S05 | Corrected actual-model assertions (Cedar 150 MW + synthetic attribution; Canadian benchmark documentation; `answer=None` + abstention reason; injection incl. malicious evidence); fixture vs indexed-corpus separation | AC-S20..S24 |
| FR-05-S06 | Full evaluation run on indexed corpus with all metrics, numerators/denominators, frozen labels, splits, thresholds (recorded and Kiro-confirmed at `evidence/evaluation/thresholds.md` before held-out execution); faithfulness method documented pre-run; non-zero exit on missing fixture/no cases/report failure | AC-S25..S30 |
| FR-05-S07 | Freshness/eligibility checks against registries; typed consistency failure / bounded retry test | AC-S31..S33 |
| FR-05-S08 | Outcome taxonomy tests; blocking-failure prevents answered response; bounded retry; malformed output ≠ abstention | AC-S34..S36 |
| FR-05-S09 | Truncation guard; actual-model boundary verification; four-way fallback distinction; TD dispositions updated on evidence | AC-S37..S39 |
| FR-05-S10 | Loopback/no-redirect; bounded concurrency/response size; report redaction (`query_original`, prompts, thinking content absent) | AC-S40..S42 |
| FR-05-S11 | Aggregation of all of the above; coverage >= 85%; 52/3 reconciliation | AC-S43..S45 |

## Recording requirements

Each verification record must include: command line, exit code, test counts
(passed/failed/skipped with skip reasons), coverage percentage, model
identity and template, token counts (estimated vs actual), evaluation
results with numerators and denominators, security outcomes, and any
remaining blockers. Codex does not commit or push; Kiro owns commit, push,
PR and CI after verification completes.
