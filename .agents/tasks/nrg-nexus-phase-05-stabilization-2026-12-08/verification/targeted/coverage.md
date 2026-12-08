# Coverage and regression

[Scoped current-tree results](targeted-schema.log) contain the command,
exit, test counts and coverage against the 85% floor.
[Full offline regression](regression-workspace.log) records the command
and counts. The first invocation used the default pytest temp location
and had setup errors. The workspace retry uses a fresh basetemp.

[Final regression after table-cell support](final-regression.log) includes the new positive and negative table-cell tests and the final lint and typing checks.

Final regression exited 0 with 583 passed, two Windows symlink skips, eight live deselections and 88.39% generation coverage. The final Ruff retry and 16 stabilization tests passed. See final-lint-retry.log.
# Scoped remediation rerun

[The scoped generation test command](remediation-offline.log) exited 0.
It passed 236 tests with five live cases deselected and achieved 90.08%
generation coverage against the 85% floor. The full regression and the live
checks are recorded separately.

