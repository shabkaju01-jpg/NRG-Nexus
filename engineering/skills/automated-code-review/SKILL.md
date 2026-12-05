---
name: automated-code-review
description: Inspect diff for correctness, security and regressions once; record findings.
---
# automated-code-review
## Activation
Use when the phase registry selects this skill or the task concerns its description.
## Procedure
1. Read the relevant requirements, design, tasks and steering.
2. Inspect diff for correctness, security and regressions once; record findings.
3. Add or inspect positive, negative and boundary evidence for the specific change.
4. Execute mapped checks; record command, exit code and artifacts.
## Constraints
CPU-first, no paid runtime API, no unapproved data redistribution; respect agent ownership and phase scope.
## Completion
Return requirement IDs, changed files, evidence and blockers; never claim unexecuted checks passed.
