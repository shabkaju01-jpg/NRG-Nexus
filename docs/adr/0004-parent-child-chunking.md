# ADR 0004 — Parent-child chunking strategy

Status: Accepted (Phase 03)

## Context

The retrieval design (Phase 04) will match small, semantically tight child
chunks but serve expanded parent context for grounded answers. Structure
from Phase 02 content segments (headings, paragraphs, pages) must survive.

## Decision

Two-level chunking: structure-aware parent chunks (target 650 tokens, hard
max 800, boundaries preferred at headings, paragraphs and pages; page_break
segments are structural, not content) and token-aware child chunks (target
200, allowed 180–220; overlap 35, allowed 30–40, always < target) computed
with the actual embedding-model tokenizer including special tokens. Only
child chunks are embedded; parent text is stored for context expansion.
Chunk identities are deterministic (version, chunking configuration and
source position), never random. Heading prepended to an embedding input is
derived text, tracked separately from the original child text; the cache
key reflects the exact embedding input. No cross-document or cross-version
chunking; no summarization or paraphrase of source text.

## Consequences

- Retrieval precision of small chunks plus citation quality of full context.
- Every child references exactly one parent of the same document version
  (integrity constraint in the chunk registry).
- Deterministic identity makes indexing idempotent and enables cache reuse.
- Oversized segments are split deterministically; final embedding inputs
  always fit the 256-token model limit.
