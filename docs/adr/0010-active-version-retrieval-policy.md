# ADR 0010 — Active-version retrieval policy

Status: Accepted (Phase 04)

## Context

The Phase 03 index contains chunks from multiple document versions. When a
document is re-ingested, its previous indexed version is marked `retired` in
`indexed_document_versions` and a new version is staged and activated.

The retrieval subsystem must decide which chunks to serve. The options were:
1. Serve any chunk present in ChromaDB regardless of its registry status.
2. Serve only chunks whose `index_entries.status = 'active'`.
3. Serve only chunks that are both active in the index AND whose indexed version
   matches the ingestion registry's current version for that document.

Additionally, the retrieval layer must decide how to handle stale documents
(indexed version ≠ ingestion current version): raise an exception, silently
skip, or return with a warning.

## Decision

Apply two checks in sequence after each retrieval stage (both dense and sparse):

**Check 1 — Active index entries (FR-04-007):**
Discard any returned chunk not in `index_entries WHERE status='active'`
for the active generation.

**Check 2 — Active document versions (FR-04-008, FR-04-015):**
For each document_id in the active indexed set, compare
`indexed_document_versions.version_id` to
`documents.current_version_id` (from the Phase 02 ingestion registry).
If they differ, exclude all chunks from that document and record an
`ERR-RET-004` diagnostic in `RetrievalDiagnostics.warnings`.

ERR-RET-004 is a diagnostic warning, not a raised exception. Retrieval
continues and returns whatever active, non-stale chunks remain.

## Rationale

- **Correctness over availability:** Serving a chunk from an older indexed
  version while the ingestion registry shows a newer version would silently
  give the user outdated content without any indication. The active-version
  check prevents this.
- **Warn, don't fail:** When a stale document is detected, the system has a
  choice between raising an exception (refusing to answer) or warning and
  continuing. Raising an exception for one stale document would block all
  other results; a targeted warning allows the caller (Phase 05) to inspect
  `diagnostics.warnings` and decide whether to proceed.
- **Both retrievers apply the same policy:** Applying the check to both dense
  (FR-04-007, FR-04-008) and sparse (FR-04-020, FR-04-022) results ensures
  the policy is consistent regardless of which retriever produced the candidate.
- **No automatic re-indexing:** The retrieval layer detects the stale condition
  but does not trigger re-indexing. That responsibility belongs to the operator
  (see OPERATIONS.md).

## Consequences

- Stale documents are excluded from results; callers should inspect
  `diagnostics.warnings` for `ERR-RET-004` entries.
- If all documents are stale, `evidence` will be empty; Phase 05 must handle
  this case and abstain.
- Running `python -m nrg_nexus.indexing.cli update` followed by
  `python -m nrg_nexus.retrieval.cli sync` resolves stale conditions.
- The policy is verified by AC-04-012 and AC-04-022 (integration tests).
