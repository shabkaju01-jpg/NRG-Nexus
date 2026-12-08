# Phase 05 stabilization follow-up

## Setup and inspection

| Command | Exit | Result |
|---|---:|---|
| `git branch --show-current` | 0 | `fix/phase-05-stabilization` |
| `git merge-base --is-ancestor 42f7d6a HEAD` | 0 | Phase 04 dependency gate satisfied |
| `git status --short` | 0 | Existing stabilization changes and local verification records present |
| `rg --files --hidden .kiro/steering .kiro/specs/05-grounded-generation .agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08` | 1 | Executable unavailable |
| `Get-ChildItem .kiro/steering,.kiro/specs/05-grounded-generation,.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08,phase05-verification -Recurse -File` | 0 | Located steering, specifications and previous verification evidence |

The local run records remain in `phase05-verification/` because the prescribed
`.agents` directory is read-only in this session.

## Changes and criterion evidence

- AC-S12, AC-S14 and AC-S31. Reject repeated child IDs before integrity checks
  or inference. A citation index now resolves to a unique evidence identity.
- AC-S03, AC-S17 and AC-S34. Reject non-integer reported prompt token counts
  with a typed response failure. The controlled cases cover booleans, strings
  and fractional values. Real estimate-to-actual comparison remains pending.
- AC-S25, AC-S30 and AC-S36. An attempted answer rejected by grounding is an
  invalid model output in the benchmark. It contributes to operational
  failures and cannot improve abstention recall. The operational failure
  denominator covers answerable and unsupported cases.

The current Ruff, mypy, and scoped test logs contain exact commands and exit
codes. The Ruff retry fixed a test line-length violation. The scoped suite
passed 232 tests with 89.89% generation coverage. Its five live deselections
are listed in the existing README in this directory.

Full offline regression passed 579 tests with 2 skipped and 8 deselected in
94.10 seconds. See `current-regression.log` for the command, exit code 0 and
the two individual Windows symlink skip reasons. Live deselections are
listed in `phase05-livecollection.log`. `git diff --check` exited 0 with
line-ending notices recorded in `current-diff-check.log`.

## Outstanding verification

The previous live CLI runs both returned ERR-GEN-004, and the actual-model
Cedar test reached the same timeout. See `phase05-cli.log` and
`phase05-actual-model.log` for the commands and exit codes. No completed
Qwen3 response was available to substantiate token-count comparison.
Kiro-confirmed held-out thresholds and split approval are pending. A
fresh dependency audit remains unavailable under the no-network instruction.
