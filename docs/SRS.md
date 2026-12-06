# Software requirements
- FR-01: Establish reproducible configuration and workflow
- FR-02: Parse and version documents with provenance
- FR-03: Build CPU embeddings and persistent index
- FR-04: Fuse dense and BM25 retrieval and rerank
- FR-05: Generate cited answers and abstain without evidence
- FR-06: Validate filters and bounded decomposition
- FR-07: Route and execute allowlisted tools
- FR-08: Extract validated entities and edges
- FR-09: Retrieve bounded multi-hop evidence
- FR-10: Query Canada and synthetic data separately with coverage
- FR-11: Expose API and Streamlit UI with sources
- FR-12: Measure retrieval and answer quality and latency
- FR-13: Test injection, SSRF, uploads and tool restrictions
- FR-14: Document local deployment and reproducible CI
Targets (not results): recall@5 ≥90%, faithfulness ≥90%, citation validity 100%, abstention ≥95%, coverage ≥85%, zero critical security findings. Establish CPU latency baseline. Each phase must refine acceptance tests before implementation.

## FR-03 acceptance (Phase 03, delivered)
CPU MiniLM 384-dim embeddings, 26 parent / 32 child chunks over 14 eligible
dataset documents, version-aware ChromaDB index (cosine), persistent cache
(32 entries), idempotent repeat runs, reconciliation clean. See
.kiro/specs/03-embedding-and-indexing and docs/TRACEABILITY.md.
