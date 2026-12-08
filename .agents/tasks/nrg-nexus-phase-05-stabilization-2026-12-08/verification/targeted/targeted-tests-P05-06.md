# P05-06 — FR-05-S06

AC-S25 through AC-S30. test_benchmark.py and test_cli_coverage.py cover the offline paths. Development run and proposed held-out floors live under evidence/evaluation. Held-out requires Kiro confirmation.

All four indexed development CLI invocations exited 0 with eleven cases
per variant. The [development record](../evidence/evaluation/development-run.md)
links each exact command and report, and gives the numerator and denominator
for each metric. Invalid model output produced two to four operational
failures per variant. AC-S29 remains partial pending Kiro confirmation.

The scoped pytest command, exit code, counts and coverage are in
[targeted-schema.log](targeted-schema.log). The full regression command,
counts and exit are in [regression-workspace.log](regression-workspace.log).
See [actual-model.md](actual-model.md) and [cli-runs.md](cli-runs.md)
for live results. A grouped test pass alone establishes no live criterion.

[Supplemental acceptance dispositions](reconciliation.md) identify the pass and partial criteria. [Final regression](final-regression.log) and [final focused rerun](final-lint-retry.log) supersede the earlier scoped code version where applicable.
