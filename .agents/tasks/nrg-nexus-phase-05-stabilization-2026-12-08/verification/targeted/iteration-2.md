# Phase 05 stabilization iteration 2

This record applies to the working tree on fix/phase-05-stabilization.
The prescribed verification and evidence subdirectories are mirrored under
phase05-verification because the .agents run directory is read-only.

- Regression and coverage are in final-regression.log. Pytest exited 0
  with 583 passed, two Windows symlink skips and 88.39% coverage. The
  initial Ruff run flagged three test line lengths. The corrected Ruff
  and targeted test rerun exited 0 in final-lint-retry.log. Mypy exited 0.
- Four controlled Qwen3 cases passed in actual-model-schema-retry.log.
  The indexed Canadian case passed in canada-final.log. The three
  actual MiniLM retrieval smoke tests passed in retrieval-live-enabled.log.
- cli-runs.md links the indexed human and JSON output. Each invocation
  exited 0. Both returned a cited answer within 180 seconds.
- td-019-020.md links the embedding boundary and indexed context checks.
  TD-022 disposition uses the two successful CLI runs.
- dependency-audit.md records transport and dependency evidence. Network
  restrictions prevent a fresh vulnerability scan.
- reconciliation.md records historical and supplemental dispositions.
  Held-out thresholds remain pending Kiro confirmation.
