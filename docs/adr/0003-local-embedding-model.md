# ADR 0003 — Local embedding model selection

Status: Accepted (Phase 03)

## Context

Phase 03 must embed child chunks on a CPU-only PC with no paid runtime API
and no LLM, while giving Phase 04 a stable, reproducible query-side model.

## Decision

Use `sentence-transformers/all-MiniLM-L6-v2`, pinned to revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41` (safetensors, Apache-2.0),
device CPU, batch size 16, L2-normalized 384-dimensional outputs, trust
remote code disabled, local-files-only after one-time provisioning. The
model identifier alone is not identity: the recorded fingerprint covers
model name, resolved revision, tokenizer, pooling, normalization and the
sentence-transformers/transformers/torch versions. Model identifiers are
allowlisted; the effective sequence limit (256) is verified, never assumed.

## Consequences

- Deterministic, offline, CPU-only inference; ~22.7M parameters keep the
  footprint small and embeddings per second adequate for 14 documents.
- 256-token effective limit requires token-aware child chunking (ADR 0004)
  and prevents silent truncation.
- A model change requires a new index generation; the collection
  compatibility check refuses to mix incompatible embeddings.
- Model name and revision are pinned in configuration; provisioning is an
  explicit command, so ordinary indexing performs no network access.
