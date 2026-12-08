# ADR 0015 — Citation integrity approach (no model-supplied metadata)

Status: Amended (Phase 05 stabilization, 2026-12-08)

> **Stabilization amendment:** The original decision established answer-level
> integer citations, where a single valid index validated the whole answer.
> This was deviation D-05 in the stabilization register. The amendment records
> the corrected claim-level / conservative extractive design; the core
> principle of application-state-only metadata is unchanged and strengthened.

## Stabilization amendment — Claim-level / extractive citation integrity (FR-05-S03)

**Corrected design (conservative extractive):** Every delivered sentence is
derived from cited evidence. A single valid citation index cannot authorize an
unsupported additional claim. Unknown, omitted, stale, and unauthorized
citation references are rejected with recorded reasons, not silently treated as
passing. The response contract is documented and versioned (v1 recorded in
`evidence/extractive-response-v1.md`).

**Synthetic vs external-market source boundaries** are preserved in every
delivered citation; citation validation never references text omitted from the
actual prompt.

**Citation index validation** remains application-state-only: only the integer
index `N` from the model's output is used, looked up in `prompt_items[N-1]`.
All provenance fields come from that `EvidenceItem`. No field from model text
output is used to populate any `Citation` field. This principle is unchanged.

**Evidence:** AC-S11..S14 all PASS on the stabilization run. See
`.agents/tasks/nrg-nexus-phase-05-stabilization-2026-12-08/verification/targeted/`.


## Context

The generation service must return cited answers where each citation links back
to a specific indexed document chunk. The question is: where does citation
metadata (document_id, version_id, source_type, source_uri, relative_path,
section_titles, page_numbers, content_sha256) come from?

Two approaches are possible:

**Option A — Trust model output for metadata:**
Instruct the model to output citation metadata alongside the answer. For
example, include source_uri in the evidence serialization so the model can
echo it back in the structured output. Accept model-stated document IDs, paths,
and dates as authoritative.

**Option B — Application-state-only metadata (no model-supplied metadata):**
Only expose the integer citation index to the model. All citation metadata is
looked up from the application-state `EvidenceItem` by that integer index.
The model's text output is used only to extract: (a) the answer string, and (b)
a list of integer chunk indices.

## Decision

**Option B: Application-state-only metadata.**

The `PromptBuilder` serializes each evidence item with only:
- `[N] child_chunk_id: <id>`
- `    text: <context_text>`

No `document_id`, `source_uri`, `relative_path`, `section_titles`, `page_numbers`,
`content_sha256`, scores, or any other provenance field appears in the prompt.

The `CitationMapper` builds each `Citation` object by:
1. Looking up the integer index `N` from the model's `citations` list.
2. Validating `1 <= N <= len(prompt_items)`.
3. Copying all provenance fields from `prompt_items[N-1]` (an `EvidenceItem`).

No field in `Citation` is derived from the model's text output other than the
integer index. The `Citation` model does not have any "model_stated_*" fields.

## Rationale

- **Prompt injection resistance:** Evidence text (`EvidenceItem.context_text`)
  is untrusted per AGENTS.md. If provenance metadata were serialized into the
  prompt, adversarial evidence text could include `document_id: FAKE_ID`
  content, which the model might echo back as its stated citation. The model
  cannot forge a provenance field it was never shown.
- **Model hallucination prevention:** Even without adversarial input, LLMs
  commonly hallucinate source metadata (they invent document IDs, URLs, dates).
  If the model's stated metadata were trusted, hallucinated citations would
  propagate into the `GenerationResponse`. Application-state lookup eliminates
  this failure mode entirely.
- **Phase 04 provenance already complete:** Every `EvidenceItem` from Phase 04
  carries full provenance: `document_id`, `version_id`, `source_id`,
  `source_type`, `source_uri`, `relative_path`, `section_titles`,
  `page_numbers`, `content_sha256`, `is_synthetic`, `license`,
  `publication_date`. There is no need for the model to supply any of this;
  it is already in the application state.
- **Auditability:** A reviewer can verify any citation by taking the
  `child_chunk_id`, looking it up in the Phase 03/04 indexing registry, and
  confirming the content matches. This verification is deterministic and does
  not depend on the model's honesty.
- **Simplicity:** Option A would require the model to consistently output valid
  JSON with nested metadata objects, increasing schema complexity and the
  probability of schema validation failure. Option B's structured output schema
  is minimal: `{"answer": str | null, "citations": [int, ...]}`.

## Consequences

- The model is never shown `document_id`, `source_uri`, `relative_path`, or
  any provenance metadata. The only link between model output and provenance
  is the integer citation index.
- If the model returns a citation index out of range (e.g., `[7]` when only 3
  items are in the prompt), the index is discarded with a warning
  (`ERR-GEN-008`). No crash, no hallucinated citation.
- The 1-based index scheme means the model must count evidence blocks starting
  from 1. The system prompt explicitly instructs this. Acceptance tests
  verify that out-of-range indices are discarded, not accepted.
- Future phases that add re-ranking or graph traversal may need to update which
  `EvidenceItem` fields appear in `Citation`. Those changes require an ADR
  revision.
- This approach places full trust in the Phase 04 retrieval service's provenance
  annotations. The integrity of citations is bounded by the integrity of Phase 03
  ingestion and indexing. Cross-phase provenance integrity is verified by
  `content_sha256` on each evidence item.
