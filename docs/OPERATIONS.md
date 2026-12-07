# Controller operations
Run from repository root with activated environment. Kiro executes commands sequentially, not concurrently with Codex.
Integration branch policy: `develop` is the default and integration branch. New phase branches are created from latest `origin/develop`; phase pull requests target `develop`. `main` receives release merges from `develop` (owner-approved).
1. `python scripts/run_phase.py prepare 01` (requires clean repository and origin/develop up to date).
2. Kiro refines the draft spec, registry checks and concrete acceptance tests; select skills from registry. Do not invoke on draft specs.
3. `python scripts/run_phase.py invoke 01` invokes installed Codex CLI in workspace-write sandbox. Authentication and permissions are prerequisites. Codex writes the report under .state/01. No automatic privilege escalation.
4. `python scripts/run_phase.py verify 01` reruns acceptance and local quality checks. Kiro delegates targeted remediation on failure, at most three attempts. Controller does not automatically retry or enforce attempt counts; Kiro must track them.
5. Kiro writes docs/handoffs/phase-01.md with review, actual tests, requirements, limitations; updates docs and tasks. `python scripts/run_phase.py deliver 01 --stage FILE1 FILE2 ...` stages explicit individual files and creates PR. Include the report in staged paths. Do not stage data. The status delivered in the commit is a proposed integration marker, not proof of CI or PR success. If delivery fails, inspect existing commit/remote/PR and resume manually via Kiro rather than rerunning blindly.
6. `python scripts/run_phase.py ci 01` waits for CI. Kiro coordinates fixes and pushes follow-up commits. No automatic merge. Next dependent phase requires previous marker on origin/develop; repository branch protection must require CI. Configure this in GitHub.
The 15 event definitions are custom documentation/configuration, not native Kiro hooks or an event dispatcher. Controller provides explicit operations; Kiro coordinates them. No background daemon. GitHub CLI and Codex CLI syntax and permissions must be tested locally. The secret check is heuristic, not comprehensive. Use repository secret scanning as well. Acceptance commands are trusted repository configuration, not user input. Review thresholds and coverage enforcement must be refined in phase 01. No human review required by this project policy, but platform permissions and approvals are not bypassed.

Quality-gate scope (approved): `ruff check src tests`; `mypy src`. Legacy `scripts/` lint debt is tracked as TD-001 in docs/TECHNICAL_DEBT.md. Do not silently re-widen or narrow the gate.

Phase 03 embedding model: `sentence-transformers/all-MiniLM-L6-v2`, pinned revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, safetensors, Apache-2.0, 384 dims, CPU. Provisioned in the local Hugging Face cache; ordinary indexing runs with `local_files_only=true` (HF_HUB_OFFLINE-compatible).

## Retrieval operations (Phase 04)

All retrieval CLI commands run as: `python -m nrg_nexus.retrieval.cli <command>`.
Requires Phase 03 index built (`python -m nrg_nexus.indexing.cli build`) and
venv activated. The sparse index DB is at `data/databases/sparse_index.sqlite3`
(gitignored; must be created by running sync before first search).

### Sparse sync

Incrementally sync the BM25 sparse index from the Phase 03 active generation.
Run after any indexing update and before the first retrieval.

```powershell
python -m nrg_nexus.retrieval.cli sync
```

**Output (JSON):**
```json
{"documents_added": 32, "documents_removed": 0,
 "generation_id": "35f63ef5637b40dfa4f41b3d389ba1f8", "status": "completed"}
```

**Idempotency:** Running sync again with no changes to the Phase 03 index
produces `{"documents_added": 0, "documents_removed": 0, "status": "completed"}`.
This is the expected result and means the index is already current (NFR-04-004).

**When to run sync:**
- After every `python -m nrg_nexus.indexing.cli build` or `update`.
- After every `python -m nrg_nexus.indexing.cli reconcile`.
- As part of a scheduled maintenance cron, or before batch retrieval jobs.
- After restoring from backup if `sparse_index.sqlite3` is not included.

### Sparse status and validate

```powershell
python -m nrg_nexus.retrieval.cli validate
```

**Output (JSON):**
```json
{"generation_ok": true, "sparse_synced": true, "reconciliation_ok": true}
```

- `generation_ok`: Phase 03 indexing_meta has an active generation.
- `sparse_synced`: sparse_meta.last_sync_generation_id equals the active generation.
- `reconciliation_ok`: Phase 03 index reconciliation is clean (no missing or orphaned vectors).

A `false` value in any field means retrieval results may be incomplete or stale.
Run `python -m nrg_nexus.indexing.cli reconcile` if `reconciliation_ok` is false,
then re-run `sync`.

### Search

```powershell
python -m nrg_nexus.retrieval.cli search "What is the installed capacity of Cedar Solar?"
```

**Note:** Requires embedding provider fingerprint matching the active Phase 03
index (`13ec09d6b2f1c4fa`). A mismatch raises ERR-RET-003 (exit 4). This is
correct enforcement of AC-04-010. Use the Python API with a matching
SentenceTransformerProvider instance for integration testing.

### Index maintenance

| Scenario | Action |
|---|---|
| New documents ingested | Run `indexing build/update`, then `retrieval sync` |
| Documents retired | Run `indexing reconcile --prune`, then `retrieval sync` |
| sparse_index.sqlite3 corrupted | Delete the file and re-run `retrieval sync` (data/databases/sparse_index.sqlite3 is fully reconstructable from indexing.sqlite3) |
| Retrieval returns stale results | Run `validate`; if sparse_synced=false, run `sync` |
| Phase 03 rebuild | Run `indexing rebuild --yes`, then `retrieval sync` |

### Benchmark

Run all four benchmark variants (B04-01..B04-04) and write results to
`data/reports/retrieval/benchmark_<timestamp>.json`:

```powershell
python -m nrg_nexus.retrieval.cli benchmark
```

Benchmark metrics are 0.0 baselines in Phase 04 because
`tests/fixtures/retrieval_queries.json` has empty `relevant_chunk_ids`
(review finding F04-01). Thresholds are set in Phase 12.

### Monitoring

Retrieval reports are written to `data/reports/retrieval/<run_id>.json`
on each CLI search and benchmark run. Reports contain: run_id, normalized
query, top_k, filters, dense_hits, sparse_hits, fused_candidates,
parent_expansions, stage_latencies_ms, warnings. No raw document text or
embeddings are logged.

Latency reference (Phase 04 environment, benchmark run):
- Benchmark total (10 queries × 4 variants): 415.4 ms
- Average per benchmark query: 41.5 ms
- Sparse sync (initial, 32 documents): 85 ms
- Sparse sync (idempotent repeat): 33 ms
- validate: < 50 ms
