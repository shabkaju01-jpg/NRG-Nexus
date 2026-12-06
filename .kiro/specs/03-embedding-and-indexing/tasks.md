# Tasks: embedding-and-indexing

Dependency-ordered implementation tasks for Codex. Each task: ID,
requirement refs, dependencies, skills, expected implementation, acceptance
criteria, test requirements. Tests are written alongside each task and must
pass before the next task starts. Deviations are recorded in the phase
handoff with evidence.

- [x] 03.01 Package scaffold and configuration
  Refs: FR-03-025, NFR-03-007. Deps: none. Skills: python-engineering,
  embedding-engineering. Create src/nrg_nexus/indexing/{__init__,config,
  models,exceptions}.py: IndexingConfig with validated ranges (child 180â€“220,
  overlap 30â€“40 < target, parent_max â‰¥ target), typed error codes
  (REGISTRY_UNAVAILABLE â€¦ RESOURCE_LIMIT_EXCEEDED per design Â§12), pydantic
  contracts ParentChunk, ChildChunk, EmbeddingRecord, IndexRecord,
  IndexingReport per spec Â§15. Acceptance: config rejects out-of-range
  values; error codes complete. Tests: unit/indexing/test_config.py,
  test_models.py.

- [x] 03.02 Registry adapter and artifact reader
  Refs: FR-03-001, FR-03-002, security. Deps: 03.01. Skills:
  python-engineering, security-engineering. Read-only
  IngestionRegistryAdapter (list_documents, get_current_version,
  list_versions, reconcile passthrough, no writes); ArtifactReader derives
  the canonical artifact path from registry identity
  (processed_root/<document_id>/<version_id>.json) and accepts a stored
  registry path (absolute or relative) only when it canonically resolves to
  that exact location; rejects traversal, foreign absolute paths,
  symlink/junction escape. Validates NormalizedDocument v1.0 and
  identity/hash consistency against the registry. Acceptance: AC-03-001,
  AC-03-002, AC-03-027 (path part), all 14 existing registry records
  readable.
  Tests: unit/indexing/test_registry_adapter.py, test_artifact_reader.py;
  security/indexing/test_path_security.py.

- [x] 03.03 Eligibility policy
  Refs: FR-03-003, data governance. Deps: 03.02. Skills: data-validation.
  EligibilityPolicy: success-only by default (partial only with explicit
  documented policy, failed excluded), approved source classifications,
  explicit skip reasons, evaluation-data and unauthorized-source rejection.
  Acceptance: AC-03-003, AC-03-028. Tests: unit/indexing/test_eligibility.py,
  security/indexing/test_data_exclusion.py.

- [x] 03.04 Tokenizer abstraction and chunking
  Refs: FR-03-004..FR-03-010. Deps: 03.01. Skills: embedding-engineering,
  performance-optimization. Tokenizer interface (injectable deterministic
  double for tests; real implementation uses the model tokenizer, counts
  include special tokens); ParentChunker and ChildChunker per design Â§4
  (structure-aware 500â€“800 parents, 180â€“220 children, overlap 30â€“40,
  page_break structural, oversized deterministic splitting, no empty
  chunks, no cross-document/version mixing); deterministic chunk IDs;
  provenance fields; source position/segment references. Acceptance:
  AC-03-004..AC-03-010, AC-03-007 (no silent truncation â€” verified against
  effective 256 limit), AC-03-008 determinism. Tests:
  unit/indexing/test_tokenizer.py, test_parent_chunking.py,
  test_child_chunking.py, test_chunk_identity.py.

- [x] 03.05 Embedding provider, fingerprint, validation
  Refs: FR-03-011..FR-03-013, FR-03-007. Deps: 03.04. Skills:
  embedding-engineering, security-engineering. EmbeddingProvider protocol +
  SentenceTransformerProvider (all-MiniLM-L6-v2 @ pinned revision, CPU,
  batch 16, normalized, trust_remote_code=false, local_files_only,
  MODEL_NOT_AVAILABLE when missing, allowlisted model names);
  ModelFingerprint (model+revision+tokenizer+pooling+normalization+deps);
  EmbeddingValidator (384 finite dims, nonzero norm, normalization
  tolerance). Acceptance: AC-03-011..AC-03-013. Tests:
  unit/indexing/test_fingerprint.py, test_validation.py (NaN/inf/dimension
  rejection); integration/indexing/test_model_smoke.py (marked `model`,
  actual model, offline, mandatory locally).

- [x] 03.06 Embedding cache
  Refs: FR-03-014, FR-03-015, FR-03-026 (cache stats). Deps: 03.05. Skills:
  python-engineering, data-validation. SQLite cache repository: key =
  sha256(input_sha + model_fingerprint); float32 BLOB vectors + checksum;
  hit validation (shape, finite, fingerprint, checksum); invalidation on
  any fingerprint change; cache-status and cleanup CLI support; source
  identity isolation (cache holds only vectors keyed by input+fingerprint).
  Acceptance: AC-03-014..AC-03-016. Tests: unit/indexing/test_cache.py,
  security/indexing/test_cache_corruption.py; integration cache reuse
  across sources.

- [x] 03.07 ChromaDB vector store adapter
  Refs: FR-03-016, FR-03-017. Deps: 03.01. Skills: python-engineering.
  ChromaVectorStore: PersistentClient, explicit embeddings, cosine,
  collection metadata with compatibility check (COLLECTION_INCOMPATIBLE),
  generation-qualified deterministic IDs, idempotent bounded upserts,
  retire/delete operations, count/get for reconciliation; no network, no
  arbitrary deletion. Acceptance: AC-03-017, AC-03-018 (part â€” persistence
  verified in integration). Tests: unit/indexing/test_metadata_conversion.py;
  integration/indexing/test_vector_store.py (real ChromaDB, restart
  persistence, incompatible collection rejection).

- [x] 03.08 Chunk and index registry
  Refs: FR-03-018, FR-03-022 (basis). Deps: 03.01. Skills: python-engineering,
  safe-sql. SQLite indexing registry per design Â§8: schema versioning, PKs,
  FKs, unique constraints, parameterized SQL, explicit transactions, WAL,
  busy timeout, single-writer lock row, generation manifest, active state
  queries. Acceptance: schema enforced by integration tests; registry
  failure paths typed. Tests: unit/indexing/test_registry.py (temp dirs),
  integration restart persistence.

- [x] 03.09 Version-aware index manager and service
  Refs: FR-03-019..FR-03-024, NFR-03-002/003. Deps: 03.02â€“03.08. Skills:
  embedding-engineering, performance-optimization, python-engineering.
  IndexingService + IndexManager: unchanged-skip; staged generation writes;
  completeness validation; re-check upstream version; atomic publication in
  SQLite; stale retirement (Chroma delete + registry status); failed
  replacement preserves previous state; explicit rebuild with staged
  generation and --yes; concurrent-writer guard; startup recovery of stale
  staging generations. Acceptance: AC-03-019..AC-03-025. Tests:
  integration/indexing/test_incremental.py, test_version_replacement.py,
  test_failed_replacement.py, test_rebuild.py, test_recovery.py (injected
  failures between persistence operations).

- [x] 03.10 Reconciliation
  Refs: FR-03-022, FR-03-023. Deps: 03.09. Skills: data-validation,
  python-engineering. Reconciler: compare registry/chunk/Chroma IDs; detect
  missing, orphaned, duplicate, inconsistent; repair policy (upsert missing
  from chunk+cache data, retire orphans, dedupe); --prune for withdrawn
  sources (registry-driven, never file-access-inferred). Acceptance:
  AC-03-024, AC-03-022 (stale active vectors). Tests:
  integration/indexing/test_reconciliation.py (missing and orphan vectors
  injected).

- [x] 03.11 Reporting and observability
  Refs: FR-03-026, NFR-03-006. Deps: 03.09. Skills: rag-observability.
  IndexingReport with reconciling count semantics (unchanged â‰  cache hit),
  per-document outcomes, structured events, durations, storage size, cache
  stats; no content/embedding logging. Acceptance: AC-03-030. Tests:
  unit/indexing/test_reporting.py.

- [x] 03.12 CLI
  Refs: FR-03-025, FR-03-024. Deps: 03.09â€“03.11. Skills: python-engineering.
  Commands: plan, build, update, status, validate, reconcile, rebuild,
  cache-status, provision-model; flags --config, --dry-run, --json,
  --verbose; exit codes per design Â§12; dry-run loads no model and persists
  nothing. Acceptance: AC-03-026, CLI documented in usage guide. Tests:
  integration/indexing/test_cli.py, test_dry_run.py.

- [x] 03.13 Consolidated review
  Refs: all. Deps: 03.01â€“03.12. Skills: automated-code-review,
  acceptance-verification. Codex performs exactly one consolidated review
  (correctness, tokenization/chunking, fidelity, model compatibility, cache,
  vector-store integrity, version transitions, recovery, security,
  resources, test quality, phase boundary). Remediation â‰¤ 3 attempts,
  targeted verification only afterwards.

- [x] 03.14 Kiro: ADRs, usage guide, docs, traceability
  Refs: FR-03-027, NFR-03-005. Owner: Kiro (not Codex). ADRs 0003â€“0007;
  indexing usage guide (provisioning, offline, config, build, update,
  cache, inspection, reconcile, recovery, rebuild, limitations); update
  README, PRD, SRS, ARCHITECTURE, TRACEABILITY (Phase 03 requirement
  level), PHASE_STATUS, Phase 04 output contract section; handoff report.

- [x] 03.15 Kiro: local dataset verification and delivery
  Owner: Kiro. Run actual-model indexing on the eligible Dataset v2.0
  artifacts (expect 14 eligible, counts from registry), repeat run for
  idempotency (0 new embeddings, 0 duplicates), measure performance, run
  all gates (starter, data, pytest, coverage â‰¥ 85% on nrg_nexus.indexing,
  ruff src tests, mypy, pip-audit, diff check), stage explicit files,
  commit, push, open PR against develop, watch CI.

## Completion state

All tasks complete. 03.01-03.13 by Codex (evidence in .state/03/codex-to-kiro.json); 03.14-03.15 by Kiro: ADRs, usage guide, docs, traceability, dataset verification (14 indexed / 14 unchanged repeat), quality gates green, PR #7 against develop, CI passed (actions run 47598564474, commit ec8fc8c). Merge pending owner approval.
