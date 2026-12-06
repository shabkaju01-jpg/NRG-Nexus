# Architecture
Streamlit â†’ FastAPI â†’ router â†’ hybrid retrieval (Chroma/BM25/RRF), NetworkX graph or DuckDB tools â†’ evidence fusion â†’ Ollama Qwen3 4B â†’ citation validation. SQLite document registry delivered (Phase 02); embedding and vector indexing delivered (Phase 03). CPU MiniLM 384 dimensions, 200-token child chunks (35 overlap), 4096 context, one concurrent request. No arbitrary SQL or shell. Localhost only until authentication is designed. Public, synthetic and Canada data isolated. Neo4j optional later.
Development: ChatGPT plans; Kiro specifies, creates branch, orchestrates, documents, commits, pushes and opens PR; Codex implements, tests, performs one consolidated review and verifies acceptance. No routine human review. Maximum three remediation attempts; stop on persistent blockers. Never force push, merge, bypass permissions, weaken tests or commit secrets. No automatic merge. Next phase waits for dependencies on main. Record evidence, not invented results.

## Indexing subsystem (Phase 03)

`src/nrg_nexus/indexing`: read-only Phase 02 registry adapter -> canonical
artifact reader and validation -> eligibility (success extraction status
only, approved source types) -> structure-aware parent chunking (650/800
tokens) -> token-aware child chunking (200 tokens, overlap 35) with
deterministic IDs and full provenance -> local
sentence-transformers/all-MiniLM-L6-v2 (revision 1110a243, 384-dim, CPU,
L2-normalized, offline after provisioning) with a persistent
input+fingerprint-keyed embedding cache -> version-aware staged
publication into ChromaDB (cosine, `data/indexes/chroma`) and the SQLite
indexing registry (`data/databases/indexing.sqlite3`), with
reconciliation, recovery, explicit rebuild, dry run and a CLI
(`python -m nrg_nexus.indexing.cli ...`). Decisions recorded in ADRs
0003-0007; usage in docs/INDEXING.md.

### Phase 04 output contract (retrieval consumes, never reimplements)

- Active collection: `nrg_nexus_<model_fingerprint>_v1` under
  `data/indexes/chroma`; active generation ID and model fingerprint come
  from `indexing_meta` (the SQLite indexing registry is the publication
  authority).
- Query embeddings MUST use the same pinned model, revision and
  normalization: 384 dimensions, cosine distance.
- Serve only `index_entries.status = 'active'` of the active generation;
  exclude retired, pending and staging vectors, and any document whose
  active indexed version differs from the ingestion registry's current
  version (such documents need reindexing).
- Resolve parent context via `parent_chunks` typed JSON payload by
  `parent_chunk_id`; citation metadata rides on the child payload:
  source_type, source_uri, relative_path, section_titles, page_numbers,
  content_sha256, is_synthetic, license, publication_date.
- Run `indexing reconcile` (or consume its status) before serving; the
  index must be free of missing or orphaned vectors.
