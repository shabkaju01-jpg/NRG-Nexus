# P05-04 — FR-05-S04

AC-S15 through AC-S19 and AC-S46. test_ollama.py and test_stabilization.py cover the adapter and captured payload. See cli-runs.md for actual exit codes.

The scoped pytest command, exit code, counts and coverage are in
[targeted-schema.log](targeted-schema.log). The full regression command,
counts and exit are in [regression-workspace.log](regression-workspace.log).
See [actual-model.md](actual-model.md) and [cli-runs.md](cli-runs.md)
for live results. A grouped test pass alone establishes no live criterion.

[Supplemental acceptance dispositions](reconciliation.md) identify the pass and partial criteria. [Final regression](final-regression.log) and [final focused rerun](final-lint-retry.log) supersede the earlier scoped code version where applicable.
