# Indexing usage guide (Phase 03)

Operational guide for the embedding and indexing subsystem
(`src/nrg_nexus/indexing`). CPU-only, offline after provisioning.

## Model provisioning (one time)

```powershell
python -m nrg_nexus.indexing.cli provision-model
```

Downloads the pinned `sentence-transformers/all-MiniLM-L6-v2`
(revision `1110a243…`, safetensors, Apache-2.0) into the local Hugging
Face cache. All ordinary commands then run with `local_files_only=true`
(no network). If the model is missing, commands fail with
`MODEL_NOT_AVAILABLE` and provisioning instructions.

## Configuration

Defaults live in `IndexingConfig` (see
`src/nrg_nexus/indexing/config.py`); an optional JSON file can be passed
with `--config`. Key groups: chunking (parent 650/800 tokens, child 200,
overlap 35, ranges enforced), embedding (model, revision, dimension 384,
device cpu, batch 16, normalized, trust_remote_code false,
local_files_only true), cache (`data/databases/embedding_cache.sqlite3`),
vector store (`data/indexes/chroma`, collection prefix `nrg_nexus`,
cosine), registry (`data/databases/indexing.sqlite3`), execution limits.

## Initial build and incremental update

```powershell
python -m nrg_nexus.indexing.cli plan      # dry discovery, eligibility, estimates; no model load
python -m nrg_nexus.indexing.cli build    # full index of eligible current versions
python -m nrg_nexus.indexing.cli update   # incremental: unchanged docs skipped, modified replaced
```

Unchanged documents (same version, model fingerprint and indexing config)
are skipped without model execution. A modified document version is staged,
validated, activated, and the previous version's vectors retired. A failed
replacement preserves the previous valid state and marks the document for
reindexing.

## Status, validation, reconciliation

```powershell
python -m nrg_nexus.indexing.cli status      # generations, active versions, counts
python -m nrg_nexus.indexing.cli validate    # collection/config/coverage checks
python -m nrg_nexus.indexing.cli reconcile   # detect/repair missing and orphaned vectors
python -m nrg_nexus.indexing.cli reconcile --prune  # also retire registry-withdrawn documents
```

## Cache

```powershell
python -m nrg_nexus.indexing.cli cache-status
```

Cache keys are (exact embedding input, model fingerprint); vectors are
float32 blobs with checksums. Cleanup is a separate explicit operation and
never deletes active index records.

## Recovery and rebuild

Interrupted runs converge at the next command's startup reconciliation:
stale staging generations fail, partial upserts are re-upserted from chunk
records. `rebuild` stages a fresh generation, validates it, then activates
and retires the old one — requires explicit confirmation (`--yes`); a
functioning index is never deleted automatically.

```powershell
python -m nrg_nexus.indexing.cli rebuild --yes
```

## Dry run

`--dry-run` on plan/build/update performs no persistence of vectors, cache
entries or registry changes and avoids loading the model.

## Known limitations

- Windows symlink creation tests are skipped without Developer Mode (TD-003).
- Embedding determinism is numerical-tolerance based, not bitwise.
- The HF cache lacks symlink support on this machine (warning only).
- No application search in Phase 03; retrieval arrives in Phase 04 under
  the published output contract (docs/ARCHITECTURE.md).
- pydantic was upgraded 2.10.3 → 2.14.4 as a ChromaDB dependency; Phase 02
  regression tests verified compatibility.
