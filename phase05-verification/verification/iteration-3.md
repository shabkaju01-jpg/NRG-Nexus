# Phase 05 stabilization iteration 3

The checked-out branch was fix/phase-05-stabilization. The local dependency
check, git merge-base --is-ancestor 42f7d6a HEAD, exited 0. Existing worktree
changes were retained. Commands with exits and output are in the linked logs.

## Correction and targeted acceptance

The service allows one corrective model call after a malformed completion,
invalid citations or an unsupported excerpt. The retry substitutes a shorter
instruction and reuses the original evidence blocks and indices. Both attempts
apply strict parsing, citation mapping, grounding and registry freshness.
The retry replaces the first result only when it yields a validated answer.
This keeps malformed output out of supported-question and unsupported-question
abstention counts. Attempt warnings record only failure codes.

- AC-S34 to AC-S36, together with AC-S07 and AC-S13, are exercised by the
  [focused suite](iteration3-targeted-final.log). It checks recovery,
  preservation of invalid-output classification after a retry abstention,
  absence of raw invalid output, and absence of provenance in both prompts.
- The first focused run exited 1 because the historical provenance test
  expected one request. Its assertions now inspect both requests.
  [First focused run](iteration3-targeted.log)
- [Ruff](iteration3-lint-final.log), [mypy](iteration3-types.log),
  [git diff check](iteration3-diff.log), and [pip check](iteration3-pip-check.log)
  exited 0.
- The [controlled and indexed actual-model suites](iteration3-live.log) exited
  0 with five passes. Qwen3 4B model ID 359d7dd4bcda was reported by
  [Ollama](iteration3-model.log). See the [installed template](iteration3-model-template.log).

## Open verification

- AC-S29 and the held-out portion of AC-S44 remain blocked pending Kiro's
  confirmation of the proposed thresholds. The held-out fixture was not run.
- AC-S42 remains blocked. The repository and evidence inventory yielded no
  offline advisory snapshot. This handoff prohibits remote network operations.
  A fresh vulnerability scan is still required. Local dependency consistency
  and transport tests do not satisfy the vulnerability audit.
- Prior dispositions for unchanged requirements are traceable through
  [the reconciliation](reconciliation.md). Kiro owns evidence mirroring,
  commit, push and PR operations.

## Fresh regression and CLI

- The [full offline regression](iteration3-regression-final.log) exited 0
  with 585 passed, two Windows symlink skips, and eight live deselections.
  Generation coverage was 90.24%, above the 85% gate for AC-S43.
- Both [indexed CLI runs](iteration3-cli.log) exited 0 and returned answers
  with citations. Human-readable elapsed time was 104.71 seconds. JSON
  elapsed time was 77.53 seconds, including 52.55 seconds of inference.
  Ollama reported 1,055 prompt tokens against the 3,119-token upper bound.
  These runs support AC-S03, AC-S18 and AC-S46 on the current tree.

[Health](iteration3-health.log) and [index validation](iteration3-validate.log)
both exited 0 for AC-S19.

## Indexed development comparison

The [benchmark command](../evidence/evaluation/iteration3-development.log)
exited 0. [Report validation](../evidence/evaluation/iteration3-report-validation.log)
exited 0 and verified the frozen fixture SHA-256 and all 44 case outcomes.
The [full report](../evidence/evaluation/iteration3-development.json)
contains per-case outcomes and metric denominators.

| Variant | Previous coverage | Current coverage | Previous correctness | Current correctness | Previous failures | Current failures |
|---|---:|---:|---:|---:|---:|---:|
| GB05-01 | 7/10 | 8/10 | 4/7 | 5/8 | 3/11 | 2/11 |
| GB05-02 | 6/10 | 6/10 | 3/6 | 3/6 | 3/11 | 3/11 |
| GB05-03 | 7/10 | 8/10 | 4/7 | 5/8 | 2/11 | 1/11 |
| GB05-04 | 6/10 | 7/10 | 3/6 | 4/7 | 4/11 | 3/11 |

The retry recovered three additional answers across variants. All three
matched the frozen correctness labels. Operational failures fell from
12/44 to 9/44, and each variant's mean latency increased. Development
correctness still ranges from 50% to 62.5% of answered cases, below the
proposed 80% held-out floor. AC-S44 remains partial and benchmark quality
remains an open stabilization finding at the end of remediation iteration 3.
