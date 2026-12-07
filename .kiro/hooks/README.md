# NRG-Nexus Hooks

## Codex delegation (active)

Implementation work is delegated to Codex via the `codex-implement` workflow and the
`engineering/scripts/codex-delegate.ps1` script.

**How to trigger for a phase:**

```powershell
# Kiro runs this workflow when a phase is ready for implementation:
# .kiro/workflows/codex-implement.workflow.json
#
# Inputs:
#   phase    — folder name under .kiro/specs/, e.g. "04-hybrid-retrieval"
#   run_dir  — artifact dir, e.g. ".agents/tasks/nrg-nexus-phase04-2026-01-01/"
```

**What happens:**
1. Kiro's `wf-coder` agent reads the spec and invokes `codex-delegate.ps1`.
2. The script pipes the full spec into `codex exec --approve-for-me --sandbox workspace-write`.
3. Codex implements, tests, records evidence, and writes its report to `run_dir/codex-report.md`.
4. Kiro's `wf-code-reviewer` agent reviews the output against spec requirements.
5. Kiro's `wf-coder` agent runs pytest + ruff and writes acceptance evidence.
6. Kiro (orchestrator) commits, pushes, and opens the PR — Codex never commits or pushes.

**Manual invocation (bypass workflow):**

```powershell
pwsh -File engineering\scripts\codex-delegate.ps1 `
  -Phase "04-hybrid-retrieval" `
  -SpecDir "J:\Android\GenAI\ShabKaju\NRG-Nexus\.kiro\specs\04-hybrid-retrieval"
```

## Native Kiro hooks (not yet configured)

Custom event definitions live in `engineering/hooks`. They are not native Kiro hook files.
Configure native adapters after verifying installed Kiro version.
