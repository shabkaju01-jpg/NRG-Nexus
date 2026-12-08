# Delegation context — Phase 05 stabilization (orchestrator instructions)

This file is operational hand-off context from the Kiro orchestrator to Codex. It is not a requirement change. Where it clarifies how the specification applies on this run, follow it.

## Branch and dependency gate — do not block on `main`

- The authorized working branch for this run is `fix/phase-05-stabilization`, already checked out. Do not create branches or worktrees.
- The dependency-on-`main` rule does not gate this run. This is a targeted stabilization of Phase 05, explicitly authorized to proceed on the stabilization branch by the orchestrator and the user's phase brief. Phase 05 is not being restarted; Phase 06 is not being started.
- Verified remote state (orchestrator, 2026-12-08): `origin/main` is at Phase 02 (`e3fad5a`); Phase 04 stabilization commit `42f7d6a` is merged on `origin/develop` (`ab797dd`). PR #13 targets `develop` and has not been merged; no automatic merge is permitted. This state is expected. Treat ancestry of `42f7d6a` under `HEAD` as the satisfied dependency gate for this run.
- Do not run network operations (`git ls-remote`, `git fetch`, HTTP to GitHub). Your sandbox has no network; the orchestrator has already verified remote state above. Use the local repository only.

## Working rules for this run

- Implement on the checked-out branch in the existing working tree. Preserve unrelated uncommitted changes that are already present.
- Do not commit or push. The orchestrator commits.
- Source in `src/nrg_nexus`, tests in `tests/`, immutable data in `data/raw`.
- Record evidence (command, exit code, counts, artifact path) for every check.
- If a genuine blocker appears (failing tests you cannot fix within three attempts, missing dependency), stop and report it in your final message rather than guessing.
