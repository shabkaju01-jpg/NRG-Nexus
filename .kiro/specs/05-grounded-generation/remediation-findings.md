# Phase 05 Stabilization — Remediation Findings (iteration 3)

Source: verification gate `CHANGES_REQUESTED` (`.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/verification/gate.json`) and the referenced review (`.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/verification/review.md`, remediation iteration 2).

Codex: address the actionable items below within the existing stabilization scope (P05-01..P05-08, TD-019/TD-020, security/privacy items in `stabilization-requirements.md`). Do NOT commit or push. Where an item requires user input or an orchestration step outside your sandbox, record it as blocked-with-reason in your report instead of guessing.

## Gate findings

1. **AC-S42 dependency/security audit incomplete:** fresh pip-audit vulnerability scan never executed (Codex sandbox has no network; no current offline advisory snapshot). pip check and transport checks passed, but the vulnerability audit is a named verification duty; approval condition "security checks pass" is not met. *Actionable part:* none inside the sandbox — record the blocker; if any local/offline advisory snapshot (e.g. a vendored OSV cache) exists in the repo, use it; otherwise mark blocked pending a network-enabled run outside your sandbox.
2. **AC-S29/AC-S44 held-out evaluation never executed:** the frozen held-out fixture exists (10 answerable + 10 unsupported, disjoint, SHA-256 pinned) but the run awaits Kiro-recorded threshold confirmation. Verification duty 5 requires development AND held-out splits. *Actionable part:* the underlying risk is finding 5 (INVALID_MODEL_OUTPUT failures); stabilize that path so both splits can pass. Do not execute the held-out run on unconfirmed thresholds.
3. **Verified state is uncommitted:** the Kiro commit step pins the verified tree after blockers clear. Not a Codex item.
4. **Evidence layout deviation:** Codex could not write into `.agents` (read-only in its sandbox); evidence landed under `phase05-verification/` and was mirrored by Kiro. Continue writing evidence under `phase05-verification/` and state the paths explicitly in the report so Kiro can mirror.
5. **Risk note (primary actionable item):** development evaluation quality is materially below the proposed held-out floors — answer coverage 6–7/10, correctness 3–4 of answered, 3–4/11 INVALID_MODEL_OUTPUT operational failures per variant vs proposed floors of 0 failures and correctness ≥ 0.80. *Action:* stabilize the invalid-output path (parsing/retry/contract) so operational failures trend to 0 and correctness rises, without weakening any validation or test. Also re-check answer coverage/correctness failures for grounding or retrieval-assembly defects fixable within P05-01..P05-08 scope.

## Review findings (detail)

- Dependency audit (AC-S42): pip-audit never ran; permitted exceptions are only the ChromaDB ones (TD-021 PERMITTED_EXCEPTION). Recorded blocker in `verification/targeted/dependency-audit.md`.
- Held-out (AC-S29/S44): thresholds proposal at `phase05-verification/evidence/evaluation/thresholds-proposal.md` (abstention recall ≥ 0.90, citation ID validity = 1.00, operational failure rate = 0, correctness ≥ 0.80) awaits user confirmation; do not run held-out until confirmed.
- Uncommitted verified state: HEAD == ab797dd (`fix/phase-05-stabilization`); the 35+ modified/new files exist in the working tree only; Kiro commits after this gate clears.
- Evidence layout: mirror handled by Kiro.
- Quality floors: INVALID_MODEL_OUTPUT dominates the failure budget (3–4 of 11 answerable cases per variant); the held-out run is expected to fail without further stabilization of the invalid-output path.

## Constraints

- Source in `src/nrg_nexus`, tests in `tests/`.
- Do not weaken tests, validations, or acceptance criteria to reach thresholds.
- Do not treat lexical overlap as entailment; authoritative provenance stays application-generated.
- Do not commit or push.
- Record evidence, not invented results.
