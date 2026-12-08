# Phase 05 stabilization handoff

The local branch is fix/phase-05-stabilization. The dependency commit 42f7d6a is an ancestor of HEAD. The recorded SHA-256 fingerprints match all 77 files covered by the iteration 2 fingerprint. See [commands, exit codes and hash comparison](recheck-fingerprint.log). This pass adds verification artifacts. The existing implementation and tests remain as fingerprinted.

## Timeout diagnosis and verification

The minimal request completed in 6.40 seconds, including 3.90 seconds of model load. In the controlled Cedar comparison, the request without schema enforcement timed out after 35 seconds. The schema-constrained request completed in 17.65 seconds with a normal stop and 39 output tokens. The second call also reported 191 cached input tokens, so the comparison does not isolate the effect of the schema alone. See [minimal probe](probe-retry.log) and [controlled comparison](compare.log).

The indexed CLI completed in both modes at the existing 180-second inference limit. The human-readable run took 139.97 seconds end to end and the JSON run took 114.37 seconds. The JSON run recorded 70.79 seconds of inference. See [CLI commands and exits](cli-runs.md). The [token-count record](../evidence/token-counts/comparison.md) compares the complete prompt bound with actual Ollama counts across controlled Cedar, indexed Cedar and indexed Canada.

## Acceptance evidence

- [Criterion reconciliation](reconciliation.md) covers the 55 historical criteria and the 46 supplemental criteria.
- [Earlier full regression](final-regression.log) records 583 passed, two Windows symlink skips, eight deselected and 88.39% generation coverage. [Fresh regression, coverage, Ruff and mypy](recheck-offline.log).
- [Fresh actual-model command and results](recheck-actual-model.log). [Earlier controlled and indexed results](actual-model.md).
- [Indexed development evaluation](../evidence/evaluation/development-run.md) records four successful CLI exit codes, 11 cases per variant and all required metrics with denominators. There were two to four operational failures per variant. Correctness among answered cases was 3/6 or 4/7, depending on the variant.
- [Fresh loopback transport and pip consistency checks](../evidence/security/recheck-transport.log) exited 0. [TD-019 and TD-020 evidence](td-019-020.md) and [technical debt dispositions](../../docs/TECHNICAL_DEBT.md) include TD-022.

## Remaining acceptance blockers

AC-S29 and AC-S44 remain partial pending Kiro's confirmation of the frozen held-out split and thresholds. [Threshold proposal](../evidence/evaluation/thresholds-proposal.md). AC-S42 requires a fresh advisory scan and remains partial under the no-network handoff without an offline advisory snapshot. [Audit evidence](dependency-audit.md). The evidence tree is mirrored under phase05-verification because the prescribed .agents directory is read-only. Commit, push and PR operations remain with Kiro.

## Fresh verification results

- Regression, scoped generation coverage, Ruff and mypy each exited 0. Pytest recorded 583 passed, two Windows symlink skips and eight deselections in 305.89 seconds. Fresh generation coverage was 90.33% against the 85% gate. See [command and counts](recheck-offline.log).
- All five Ollama Qwen3 actual-model cases passed in 145.64 seconds, including the indexed Canadian case. See [command, model identity and exit](recheck-actual-model.log).
- Both fresh indexed CLI modes exited 0. Human-readable output had an answer line and a citations section at 91.00 seconds end to end. JSON returned an answer with one citation at 30.69 seconds end to end, including 7.06 seconds of inference. The estimate was 3,119 tokens and Ollama reported 1,055. See [redacted CLI evidence](recheck-cli.log).
- The four archived development reports match the frozen development fixture hash and each contains 11 results. See [development artifact validation](../evidence/evaluation/recheck-development.log).
- The proposed held-out fixture has 10 answerable and 10 unsupported cases and zero overlap with development. See [fixture hash and validation](../evidence/evaluation/recheck-held-out-preparation.log).
- [Git diff check](recheck-diff.log) exited 0.
