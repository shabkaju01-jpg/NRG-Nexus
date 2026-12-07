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

## Generation operations (Phase 05)

Generation requires Phase 03 index built, Phase 04 sparse index synced, and
Ollama running locally with the `qwen3:4b` model loaded.
Full guide: docs/GENERATION.md.

### Ollama setup

Install Ollama from https://ollama.com and start the daemon:

```powershell
ollama serve          # start the daemon if not already running
ollama pull qwen3:4b  # download model (2.5 GB, one-time)
```

Verify model identity:

```powershell
ollama list
# Expected: qwen3:4b   359d7dd4bcda   2.5 GB
```

The generation service only connects to `http://127.0.0.1:11434` (loopback constant,
not configurable). Any other URL raises ERR-GEN-016 at startup.

### Health check

Before running generation, confirm the retrieval layer is healthy:

```powershell
python -m nrg_nexus.retrieval.cli validate
```

Expected: `{"generation_ok": true, "sparse_synced": true, "reconciliation_ok": true, "sparse_corpus_ok": true}`

If `generation_ok` is false, rebuild the index: `python -m nrg_nexus.indexing.cli build`.
If `sparse_synced` is false, run: `python -m nrg_nexus.retrieval.cli sync`.
If `reconciliation_ok` is false, run: `python -m nrg_nexus.indexing.cli reconcile`.

Confirm Ollama is reachable:

```powershell
# Windows: check that ollama.exe is running in the system tray or run:
ollama list
```

If Ollama is not running, `generate` exits with ERR-GEN-001 (exit code 3).

### Generation CLI

```powershell
# Generate a cited answer (human-readable output):
python -m nrg_nexus.generation.cli generate --query "What is the installed capacity of Cedar Solar?"

# Generate a cited answer (JSON output):
python -m nrg_nexus.generation.cli generate --query "What is the installed capacity of Cedar Solar?" --json

# Run the generation benchmark:
python -m nrg_nexus.generation.cli benchmark
```

**Available subcommands:** `generate`, `benchmark`. The commands `health`, `validate`, and
`ask` are not generation CLI subcommands; use `python -m nrg_nexus.retrieval.cli validate`
for health checks.

### Error codes ERR-GEN-001..ERR-GEN-016

| Code | Class | Meaning | Recovery |
|---|---|---|---|
| ERR-GEN-001 | Blocking | Ollama unreachable at `http://127.0.0.1:11434` | Start `ollama serve` and ensure `qwen3:4b` is loaded |
| ERR-GEN-002 | Blocking | Ollama HTTP error (non-2xx response) | Check Ollama logs; restart daemon |
| ERR-GEN-003 | Blocking | Non-JSON response body from Ollama | Check Ollama version; restart daemon |
| ERR-GEN-004 | Blocking | Inference timeout (default 180 s) | Restart Ollama; increase `inference_timeout_s` in `GenerationConfig` |
| ERR-GEN-005 | Blocking | Schema validation failure (missing `answer` or `citations` key in model output) | Retry; check model is `qwen3:4b` |
| ERR-GEN-006 | Blocking | Context budget exhausted (no single evidence item fits in INPUT_BUDGET=3328 tokens) | Reduce evidence item sizes or increase `NUM_CTX` |
| ERR-GEN-007 | Blocking | Invalid query (empty or whitespace-only) | Provide a non-empty query string |
| ERR-GEN-008 | Diagnostic | Citation index out of range (model cited index beyond evidence list length) | Non-fatal; citation discarded |
| ERR-GEN-009 | Diagnostic | Citation non-integer (model output contained non-integer citation) | Non-fatal; citation discarded |
| ERR-GEN-010 | Diagnostic | Answer exceeds 2048 characters | Non-fatal; answer returned; check model for verbosity |
| ERR-GEN-011 | Diagnostic | Extractive grounding support missing (no 50-char match between answer and evidence) | Non-fatal; answer returned; grounding quality concern |
| ERR-GEN-012 | Diagnostic | No citations after filtering | Non-fatal; triggers ABSTAIN_NO_CITATIONS |
| ERR-GEN-013 | Diagnostic | Report write failure (data/reports/generation/ not writable) | Check disk space and directory permissions |
| ERR-GEN-014 | Diagnostic | Retrieval run ID missing from diagnostics | Non-fatal; check retrieval pipeline |
| ERR-GEN-015 | Diagnostic | Unexpected model output keys (extra keys in JSON response) | Non-fatal; extra keys ignored |
| ERR-GEN-016 | Diagnostic | Provider config invalid (non-loopback URL or invalid model) | Fix `GenerationConfig`; ensure `base_url` is loopback |

Blocking errors raise `GenerationError` and cause the CLI to exit non-zero with the error
code printed. Diagnostic errors are recorded in `GenerationDiagnostics.warnings` or
`grounding_failures` and do not prevent an answer from being returned.

### Abstention

The service returns `answer=None` with a typed `abstention_reason` in four cases:

| Reason | Trigger |
|---|---|
| `ABSTAIN_NO_EVIDENCE` | Retrieval returned empty evidence list; Ollama not called |
| `ABSTAIN_MODEL_ABSTAINED` | Model returned `{"answer": null, ...}` or empty string |
| `ABSTAIN_SCHEMA_FAILURE` | JSON parse of model output failed at Layer 1 |
| `ABSTAIN_NO_CITATIONS` | All citation indices discarded; zero valid citations |

Abstention is not an error. The CLI exits 0 on abstention and prints the abstention
reason. `GenerationDiagnostics.abstention_reason` records the reason.

### Restart procedures

| Problem | Action |
|---|---|
| ERR-GEN-001 (Ollama unreachable) | Run `ollama serve`; wait 3 s; retry |
| ERR-GEN-004 (inference timeout) | Restart Ollama: `taskkill /F /IM ollama.exe` then `ollama serve` (Windows); increase `inference_timeout_s` |
| Generation answers are not grounded (ERR-GEN-011 frequent) | Check that Phase 03 index is current and Phase 04 sync is complete; rebuild index |
| All answers return ABSTAIN_NO_EVIDENCE | Run `python -m nrg_nexus.retrieval.cli validate`; ensure `generation_ok=true` and `sparse_synced=true` |
| Generation report directory missing | Create `data/reports/generation/` manually |

### Generation observability

Generation reports are written to `data/reports/generation/<run_id>.json` after each
run. Reports contain only: run_id, model, token counts, stage latencies, citation IDs,
error codes, abstention reason. No raw document text, no model output, no embeddings.

```powershell
ls data/reports/generation/
# generation_684604f6*.json  (answer returned)
# generation_0068b93e*.json  (ABSTAIN_MODEL_ABSTAINED — correct for 'yesterday' query)
```

Benchmark reports are written to `data/reports/generation/benchmark_<timestamp>.json`.
