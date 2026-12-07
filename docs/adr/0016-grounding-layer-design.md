# ADR 0016 — Grounding layer design

Status: Accepted (Phase 05)

## Context

The generation service must decide how to validate the model's output before
returning a `GenerationResponse`. The key design question is: what validations
are required, and which are blocking (raise an error or trigger abstention) vs.
advisory (record a warning but continue)?

The failure modes to guard against are:
1. The model's JSON output does not match the expected schema.
2. The model cites chunk indices that do not exist in the prompt.
3. The model returns an answer that fails deterministic sanity checks (empty
   string, over-long answer, no citations).
4. The model returns an answer that is not supported by any cited evidence
   (hallucination).

An earlier design considered a single monolithic validation function. The
four-layer design was chosen to separate concerns and to allow each layer to
have a distinct failure policy.

## Decision

Four grounding layers, applied in order:

### Layer 1 — Schema validation (blocking)

Verify the JSON object from the model has:
- Key `"answer"` present, value is `str | None`
- Key `"citations"` present, value is `list`

Failure: raise `GenerationError(ERR-GEN-005)`, set
`abstention_reason=ABSTAIN_SCHEMA_FAILURE`. Do not proceed to later layers.

### Layer 2 — Citation integrity (non-blocking, discard)

For each integer index in the `citations` list:
- Verify `1 <= index <= len(prompt_items)`
- If valid, include in `resolved_citations`
- If invalid, discard and record `ERR-GEN-008` in `grounding_failures`
- After processing all indices, if `len(resolved_citations) == 0` and
  `answer` is non-null → trigger `ABSTAIN_NO_CITATIONS`

Layer 2 is non-blocking per individual invalid index because over-eager citation
(citing an index that is 1 too high) should not invalidate an otherwise correct
answer. The aggregate case of zero valid citations is blocking.

### Layer 3 — Deterministic checks (mixed policy)

When `answer` is non-null:
- (a) `len(answer.strip()) > 0` — an empty-after-strip answer is treated as
  `ABSTAIN_MODEL_ABSTAINED` by the parser (handled before Layer 3)
- (b) `len(answer) <= 2048` — over-length answer records `ERR-GEN-010` in
  `grounding_failures` but does not discard the answer (advisory)
- (c) `len(resolved_citations) >= 1` — zero valid citations triggers
  `ABSTAIN_NO_CITATIONS` (blocking)

The 2048-character limit is advisory because a detailed multi-sentence answer
may legitimately approach this limit. The check records the event without
rejecting the answer.

### Layer 4 — Extractive support (advisory)

When `answer` is non-null and `resolved_citations` is non-empty:
- Normalize answer and all cited `context_text` values: lowercase, collapse
  all whitespace to single spaces.
- Slide a 50-character window over the normalized answer text.
- For each window position, check if the 50-character substring appears in
  any cited `context_text`.
- If a match is found, the check passes (no warning).
- If no match is found after exhausting all windows and all citations, emit
  `ERR-GEN-011` in `warnings`. The answer is not discarded.

The 50-character threshold was chosen to avoid false positives from short
common phrases (e.g., "the capacity is"), while catching genuine extractive
support (e.g., "installed capacity is 150 MW"). A 50-character substring is
long enough to be specific to the evidence.

Layer 4 is advisory because:
- Paraphrasing is legitimate and common. The model may correctly answer
  "Cedar Solar has 150 MW capacity" even though the evidence says "Cedar Solar
  installed capacity: 150 MW" — the rephrase may not produce a 50-char verbatim
  match.
- Phase 05 is a PoC; false positive rejections (correct answers discarded) are
  worse than false negatives (hallucinated answers not caught) at this stage.
- Phase 12 (evaluation and observability) is the right place to tighten
  grounding thresholds once baselines are established.

## Rationale

- **Four layers, not one:** Each layer has a distinct concern and failure policy.
  Combining them into a monolith would make it impossible to independently
  configure the blocking policy for each concern.
- **Layer 1 blocking:** A schema-invalid response cannot be safely processed by
  Layers 2–4. Schema failure must abort immediately.
- **Layer 2 non-blocking per index:** A model that consistently cites index `N+1`
  instead of `N` (off-by-one) should not cause total abstention on otherwise
  correct answers. Per-index discard is more robust.
- **Layer 3 mixed policy:** `len > 2048` is not a hallucination indicator; it is
  an output length guard. Discarding a correct 2049-character answer would be
  counterproductive. Recording it as a monitoring event is the right policy.
- **Layer 4 advisory:** Extractive support is a recall-precision tradeoff. At
  Phase 05 PoC scale, minimizing false rejections takes priority. The advisory
  warning enables monitoring without blocking valid paraphrased answers.
- **50-character threshold for Layer 4:** Empirically, factual answers about
  energy assets include numeric values and unit strings that appear verbatim in
  the evidence (e.g., "150 MW", "capacity factor of 20.00%"). A 50-character
  window is long enough to capture these while avoiding accidental matches on
  short connective phrases.

## Consequences

- Layer 1 failure produces `ABSTAIN_SCHEMA_FAILURE`, not an exception visible
  to CLI callers. The CLI handles this as a valid abstention, not an error exit.
- Layer 2 warnings accumulate in `grounding_failures` as `ERR-GEN-008` per
  discarded index. The CLI reports these in `--json` output.
- Layer 3 `ERR-GEN-010` is recorded in `grounding_failures`, not in `warnings`.
  This distinction allows operators to filter grounding failures separately from
  budget and citation warnings.
- Layer 4 `ERR-GEN-011` is recorded in `warnings`, not in `grounding_failures`,
  because it is advisory, not a confirmed failure.
- Phase 06 and later phases shall inspect `grounding_failures` and `warnings`
  to decide whether to retry with a different query decomposition.
- If the 50-character threshold proves too low (too many false negatives in
  Phase 12 evaluation), it shall be increased with an ADR revision.
