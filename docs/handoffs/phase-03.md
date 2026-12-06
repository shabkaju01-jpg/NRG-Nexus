# Phase 03 Handoff: embedding-and-indexing

**Branch:** `feat/phase-03-embedding-and-indexing`
**Base commit:** `4ed6c63` (origin/develop, develop-integration policy)
**Status:** delivered (PR created, CI pending at handoff write time)
**Date:** 2026-12-06

---

## Phase objective

Secure, deterministic, CPU-efficient, persistent embedding and indexing
subsystem consuming actual Phase 02 normalized artifacts, with provenance,
incremental version-aware indexing, recovery, and a published Phase 04
consumption contract. No LLM, no paid runtime API, no Phase 04+ features.

## Phase 02 dependency verification

- PR #4 (feat/phase-02-ingestion) MERGED into main at commit `e3fad5a`
  (2026-12-05T23:48:05Z); ancestry confirmed in origin/main and develop.
- Integration policy changed post-merge (PR #6): phase PRs target
  `develop`; Phase 03 branches from origin/develop.
- Reconciliation completed at the start of this phase: requirement-level
  traceability added for Phase 02 (docs/TRACEABILITY.md), technical-debt
  register created (docs/TECHNICAL_DEBT.md), scoped Ruff policy recorded
  (src tests; scripts/ = TD-001), original failed Codex report preserved
  (`.state/02/codex-to-kiro.json`, status failed, RUFF-REPOSITORY exit 1).
- Phase 02 regressions re-verified on this phase's stack: 81 passed, 1
  skipped.

## Environment

- Python 3.12.10 (pyenv-win global; no venv — recorded as TD-004 deviation,
  consistent with Phase 02 operation)
- Codex CLI 0.174.0 (authenticated; invoked via scripts/run_phase.py with
  the npm `codex.cmd` shim fix)
- Windows, 31.9 GB RAM, 71.9 GB free disk
- Dependencies: sentence-transformers 6.3.0, torch 2.15.0+cpu,
  transformers 5.26.0, tokenizers 0.23.3, chromadb 1.5.9, numpy 2.5.5,
  pydantic 2.10.3 (pinned; see Review), PyMuPDF 2.2
- Delegation: two `invoke 03` runs (first paused on a spec question,
  answered via addendum; second completed), plus one targeted remediation
  run; one `verify 03` gate — all successful

## Specification

- 27 functional requirements, 10 non-functional requirements,
  35 acceptance criteria, 15 tasks (13 Codex, 2 Kiro)
- Spec validation: `python scripts/validate_starter.py` PASS
- Design decision recorded mid-phase: canonical artifact-path rule
  (registry-stored absolute paths accepted only when they canonically
  resolve to `processed_root/<document_id>/<version_id>.json`)

## Model

- sentence-transformers/all-MiniLM-L6-v2, revision
  `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` (safetensors, Apache-2.0)
- Model fingerprint: `13ec09d6b2f1c4fa`
- Tokenizer: BERT uncased (tokenizer.json), effective max sequence 256
  (verified at load; final embedding inputs ≤ 200 tokens)
- Dimension 384, device CPU, batch 16, L2 normalization enabled,
  trust_remote_code disabled, offline after one-time provisioning

## Dataset indexing (AC-03-031, local Dataset v2.0)

- Discovered/eligible: 14 (3 public_summary, 7 synthetic, 1 reference,
  3 external_market — counts from the registry, matching Phase 02 evidence)
- Indexed: 14, skipped: 0, failed: 0
- Parent chunks: 26; child chunks: 32; embeddings generated: 32
- Cache: 32 entries after first run (0 hits, 32 misses, hit rate 0.0 —
  cold); second run 14 unchanged documents with no cache lookups
  (unchanged-skip ≠ cache hit, per FR-03-026 semantics)
- Vectors written: 32; retired: 0; active vectors: 32
- Reconciliation: clean (missing 0, orphaned 0, inconsistent 0)
- Collection: `nrg_nexus_13ec09d6b2f1c4fa_v1`, cosine, persistent
  (data/indexes/chroma); registry: data/databases/indexing.sqlite3

## Performance (measured, single-run local PC)

- Cold model load: 9.12 s
- Initial build (14 documents): 11.64 s total — chunking 0.27 s,
  embedding 1.15 s (27.88 embeddings/s), persistence 0.30 s
- Warm repeat (update): 0.57 s (no model load)
- Index + registry storage: 1.02 MB; cache 32 entries
- Peak process memory: not instrumented this run (recorded as unmeasured;
  no hardware guarantee claimed)

## Testing (actual exit codes)

| Gate | Result |
|---|---|
| python scripts/validate_starter.py | 0 (PASS) |
| python scripts/validate_data.py | 0 (PASS) |
| pytest tests (offline, no model) | 111 passed, 2 skipped, 1 deselected, 0 |
| pytest + actual model (verify gate) | 113 passed, 2 skipped, 0 |
| pytest tests/test_phase_03.py | passed, 0 |
| model smoke (offline, actual model) | passed, 0 |
| coverage nrg_nexus.indexing | 86.95% ≥ 85% required, 0 |
| ruff check src tests | 0 |
| mypy src | 0 (52 files) |
| pip-audit (dev requirements) | 0 |
| git diff --check | 0 |

Evaluation-data isolation and source isolation asserted by
tests/security/indexing (evaluation paths, unauthorized sources, raw
tabular formats excluded).

## Review

- Exactly one consolidated Codex review (03.13), then targeted verification
  only. Findings: all HIGH/MEDIUM fixed in-run; residual LOW items
  documented (Windows symlink fixture creation not permitted; temp-path
  workaround noted).
- Remediation attempts used: 1 of 3 (tokenizer-backend swap to eliminate a
  spurious transformers sequence-length warning during parent counting;
  token counts and offsets verified identical; dataset index unchanged).
- Kiro-resolved blocker: chromadb pulled pydantic 2.14.4, breaking mypy on
  unchanged Phase 02 code; resolved by pinning pydantic==2.10.3 /
  pydantic-core==2.27.1 (verified: mypy 0, chromadb 1.5.9 functional,
  full suite green). The original blocked report is preserved at
  `.state/03/codex-to-kiro-blocked-original.json`.

## Architecture changes

- New package src/nrg_nexus/indexing (29 modules incl. chunking/,
  embeddings/, vector_store/); no Phase 02 modules modified
- ADRs 0003–0007 (local model, parent-child chunking, ChromaDB, cache
  identity, consistency/recovery protocol)
- docs/INDEXING.md usage guide; Phase 04 output contract published
  (docs/ARCHITECTURE.md)
- CI: model-marked tests deselected in ordinary runs; pyproject pins
  pydantic and registers markers
- Generated runtime state (indexes, caches, indexing registry) is
  gitignored and never staged

## Known limitations

- TD-001..TD-004 inherited (see docs/TECHNICAL_DEBT.md)
- Windows symlink fixture creation not permitted without Developer Mode
- Embedding determinism is tolerance-based, not bitwise
- Peak memory not instrumented; single-document sizes are small
- No retrieval functionality or accuracy claims (Phase 04 scope)

## Phase 04 readiness

Not ready until this PR passes CI and is merged into develop. Phase 04
must consume the published output contract and must not mix query
embeddings from any other model or revision.
