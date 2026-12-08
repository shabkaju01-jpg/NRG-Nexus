# ADR 0017 — Ollama provider consolidation and conservative tokenizer strategy

Status: Accepted (Phase 05 stabilization, 2026-12-08)

## Context

Phase 05 stabilization (deviation D-08 in the register) discovered that two
divergent Ollama adapter implementations existed side-by-side:

- `generation/ollama.py`: targets `POST /api/generate` with a raw serialized
  `prompt` string; passes `"think": self._config.think` **inside `options{}`**
  (lines 96–100 at stabilization time).
- `generation/providers/ollama.py`: targets `POST /api/chat` with a `messages`
  array and an optional JSON-schema `format` field; passes `"think": False`
  **inside `options{}`** (lines 115–116 at stabilization time).

Neither adapter placed `think` at the request top level. Source inspection of
`service.py` confirmed that only `generation/ollama.py` was imported and used;
`providers/ollama.py` was unreferenced from the production path.

Concurrently, deviation D-01 established that the MiniLM `SnapshotTokenizer`
does not correspond to the Qwen3 tokenizer and that complete-prompt token
accounting required a Qwen-compatible strategy. Two options were available:

1. Install and use the Qwen3 Hugging Face tokenizer.
2. Use a demonstrably conservative upper-bound strategy (UTF-8 byte count
   plus fixed special-token overhead over the complete serialized prompt).

The no-tiktoken constraint (NFR-05-013) and the PoC scope make the tokenizer
choice consequential.

## Decisions

### Decision 1 — Single authoritative Ollama adapter

**Chosen:** `generation/ollama.py` targeting `POST /api/generate` with a raw
serialized `prompt`. `generation/providers/ollama.py` is reduced to a re-export
of the authoritative implementation (not deleted, to preserve any import
references in test code).

**`think` placement:** `think=False` placed at the **request top level** (not
inside `options{}`), proven by captured outbound payload inspection on the
installed Ollama 0.40.21 with `qwen3:4b`. The correct placement was confirmed
by a live probe: the controlled Cedar request timed out without the schema and
top-level `think=False`, and completed with them.

Evidence: `.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/verification/targeted/`
`phase05-outbound-payload.log`, `cedar-True.json`, `cedar-False.json`,
`structured-probe-request.json`.

### Decision 2 — Conservative UTF-8 upper-bound tokenizer strategy

**Chosen:** Conservative UTF-8 byte count plus fixed special-token overhead
over the complete serialized prompt. The Qwen3 Hugging Face tokenizer was
considered; installation was not feasible within the PoC environment constraints
and the no-tiktoken constraint. The conservative upper-bound strategy is
demonstrably safe: the UTF-8 byte count is always ≥ the Qwen3 BPE token count
for the same text, so the bound is never violated.

**Fail-closed:** When model identity cannot be verified, the call fails with a
typed error before any Ollama request.

**Verification:** Conservative estimate compared against actual Ollama
`prompt_eval_count` for three real prompts (controlled Cedar, indexed Cedar,
indexed Canadian); in all cases the estimate exceeded the actual count.

Evidence: `.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/evidence/token-counts/comparison.md`.

## Rationale

### Provider consolidation

- Two adapters targeting different endpoints with incompatible payload shapes
  make it impossible to reason about the actual outbound request at review time.
  One authoritative adapter is the smallest change that resolves D-08.
- `/api/generate` with a raw prompt was the originally-spec'd endpoint (ADR
  0013, FR-05-001); `/api/chat` was introduced without an ADR and was never
  wired to the production path. Keeping `/api/generate` is the least disruptive
  change.
- `think` placement at the top level was confirmed by live probe; placement
  inside `options{}` was confirmed not to disable thinking on Ollama 0.40.21.
  The original `providers/ollama.py` claim ("correctly passes think at top
  level") was false; source lines 115–116 placed it inside `options{}`.

### Conservative tokenizer strategy over Qwen3 tokenizer

- The Qwen3 Hugging Face tokenizer would require a new dependency and model
  download. The PoC environment has no network access in automated runs.
- A conservative upper bound (UTF-8 bytes ÷ average Qwen3 BPE token length)
  is simpler, dependency-free, and guaranteed safe by construction: if the
  estimate says the prompt fits, it always fits in the actual Qwen3 context.
- The comparison against `prompt_eval_count` provides empirical confirmation
  that the estimate is conservative (not just theoretically so).
- If a tighter estimate is needed in a future phase (e.g., to allow more
  evidence items), the Qwen3 tokenizer should be installed and used instead;
  that change requires a new ADR revision.

## Consequences

- `generation/ollama.py` is the single authoritative Ollama adapter for
  `GenerationService` and the CLI.
- `generation/providers/ollama.py` exists as a re-export; it is not a
  separate implementation.
- `think=False` appears at the request top level in the outbound JSON body.
  This placement is specific to Ollama 0.40.21 + `qwen3:4b`; a different
  Ollama version or model must re-verify the placement.
- The budget invariant `complete_input_tokens + reserved_output_tokens +
  safety_margin <= 4096` is enforced using the conservative UTF-8 upper bound,
  not the MiniLM SnapshotTokenizer count. The SnapshotTokenizer count is
  retained for the item-selection loop within ContextBudgeter but is never
  used as the safety decision.
- TD-022 is closed: the duplicate-adapter and think-placement findings are
  resolved on the evidence in this ADR. The 180 s CLI timeout, which was the
  primary symptom of the think-placement bug, no longer occurs on
  Ollama 0.40.21 with the corrected payload.
- If the installed Ollama version changes, the outbound-payload verification
  (AC-S16) must be re-executed and this ADR updated.
