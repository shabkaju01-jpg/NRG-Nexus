# Coverage and regression

[Scoped current-tree results](targeted-schema.log) contain the command,
exit, test counts and coverage against the 85% floor.
[Full offline regression](regression-workspace.log) records the command
and counts. The first invocation used the default pytest temp location
and had setup errors. The workspace retry uses a fresh basetemp.

[Final regression after table-cell support](final-regression.log) includes the new positive and negative table-cell tests and the final lint and typing checks.
