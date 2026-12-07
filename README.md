# NRG Nexus Starter v5.0
ChatGPT plans; Kiro specifies, creates branch, orchestrates, documents, commits, pushes and opens PR; Codex implements, tests, performs one consolidated review and verifies acceptance. No routine human review. Maximum three remediation attempts; stop on persistent blockers. Never force push, merge, bypass permissions, weaken tests or commit secrets. No automatic merge. Next phase waits for dependencies on main. Record evidence, not invented results.
## Setup
Extract locally; Python 3.12 recommended. Install Git, GitHub CLI, Kiro and Codex CLI using official instructions. Authenticate gh and Codex. Create venv (`python -m venv .venv`), activate it, then `pip install -r requirements-dev.txt`. Run `python scripts/validate_starter.py` and `python scripts/validate_data.py`. Runtime dependencies in requirements.txt are inherited and unpinned; install only when needed. Ollama: `ollama pull qwen3:4b`, `ollama run qwen3:4b`.
## Start
Initialize Git and configure origin/main yourself. Open repository in Kiro and provide prompts/kiro/master.md. Refine phase 01 before executing. Controller commands are documented in docs/OPERATIONS.md. No feature code has been implemented by this starter. Existing dataset baseline scripts are inherited.
## Data
See DATASET_README.md. Raw data, labels and metadata are ignored by Git until redistribution review; CI runs starter checks without dataset. Corporate claims unverified; fictional safety documents not operating guidance. 200 evaluation questions are not an independent benchmark.
## Limitations
DevFlow-AI originals unavailable. Hooks are custom definitions, not installed native hooks. CLI permissions and actual remote delivery require local configuration. No automatic merge; subsequent dependent phases wait for integration into main. No runtime benchmark claimed.

## Indexing (Phase 03)
Provision the model once: `python -m nrg_nexus.indexing.cli provision-model`,
then `python -m nrg_nexus.indexing.cli build`. Full guide: docs/INDEXING.md.
Generated indexes, caches and registries under data/ are gitignored.

## Retrieval (Phase 04)
Hybrid retrieval combining ChromaDB dense search and Okapi BM25 sparse search, fused with Reciprocal Rank Fusion (RRF). Full guide: docs/RETRIEVAL.md.

**Sync sparse index (required before first search):**
```powershell
python -m nrg_nexus.retrieval.cli sync
```

**Validate health:**
```powershell
python -m nrg_nexus.retrieval.cli validate
```

**Run retrieval benchmarks (B04-01..B04-04):**
```powershell
python -m nrg_nexus.retrieval.cli benchmark
```

**Search (requires model fingerprint matching the active Phase 03 index):**
```powershell
python -m nrg_nexus.retrieval.cli search "What is the installed capacity of Cedar Solar?"
```

Three retrieval modes are available via the Python API:
- **Dense only** (`dense_weight=1.0, sparse_weight=0.0`): ChromaDB cosine similarity.
- **Sparse only** (`dense_weight=0.0, sparse_weight=1.0`): Okapi BM25 over SQLite inverted index.
- **Hybrid** (`dense_weight=1.0, sparse_weight=1.0`): RRF fusion of dense and sparse (default).

```python
from nrg_nexus.retrieval.service import RetrievalService
from nrg_nexus.retrieval.models import RetrievalRequest

service = RetrievalService.from_config()
response = service.retrieve(RetrievalRequest(
    query="Cedar Solar installed capacity",
    top_k=10,
    dense_weight=1.0,
    sparse_weight=1.0,
))
for item in response.evidence:
    print(item.child_chunk_id, item.rrf_score, item.source_type)
```

Sparse index DB: `data/databases/sparse_index.sqlite3` (32 documents, 622 terms after Phase 03 sync).
Evidence output carries full provenance: document_id, version_id, source_type, section_titles, page_numbers, content_sha256.
Retrieval relevance does not imply answer correctness; grounded generation arrives in Phase 05.

## Grounded Generation (Phase 05)

Answers questions using the Phase 04 retrieval pipeline and a local Qwen3 4B model served by Ollama.
Every answer carries application-state-sourced citations. The service abstains rather than hallucinating when evidence is absent.
Full guide: docs/GENERATION.md.

**Prerequisites:** Phase 03 index built, Phase 04 sparse index synced, Ollama running with `qwen3:4b` pulled.

**Start Ollama (once per session):**
```powershell
ollama serve          # start the daemon if not running
ollama pull qwen3:4b  # first time only
```

**Validate the retrieval layer is healthy (run before generating):**
```powershell
python -m nrg_nexus.retrieval.cli validate
```
Expected output: `{"generation_ok": true, "sparse_synced": true, "reconciliation_ok": true, "sparse_corpus_ok": true}`

**Generate a cited answer (JSON output):**
```powershell
python -m nrg_nexus.generation.cli generate --query "What is the installed capacity of Cedar Solar?" --json
```

**Generate a cited answer (human-readable output):**
```powershell
python -m nrg_nexus.generation.cli generate --query "What does electricity availability mean?"
```

**Run the generation benchmark:**
```powershell
python -m nrg_nexus.generation.cli benchmark
```
Writes `data/reports/generation/benchmark_<timestamp>.json` using `data/datasets/golden_questions.json`.

**Python API:**
```python
from nrg_nexus.generation.service import GenerationService
from nrg_nexus.retrieval.service import RetrievalService
from nrg_nexus.retrieval.models import RetrievalRequest

retrieval = RetrievalService.from_config()
response = retrieval.retrieve(RetrievalRequest(query="Cedar Solar capacity", top_k=10))

gen = GenerationService.from_config()
result = gen.generate(query="What is the installed capacity of Cedar Solar?",
                      retrieval_response=response)
print(result.answer)
for c in result.citations:
    print(c.child_chunk_id, c.relative_path)
```

**Notes:**
- The generation CLI subcommands are `generate` and `benchmark`. The commands `health`, `validate`, and `ask` are not generation CLI subcommands; use `python -m nrg_nexus.retrieval.cli validate` for health checks.
- Generation reports are written to `data/reports/generation/<run_id>.json`. Reports never contain raw document text.
- The model abstains (returns `answer=None`) when evidence is empty or the model cannot support its answer from the provided context.
- CLI `generate` runs the full retrieval pipeline before calling Ollama. On hardware where the pipeline startup and Qwen3 thinking mode together exceed the 180 s timeout, call the service directly (bypassing the CLI retrieval overhead) or increase `inference_timeout_s` in `GenerationConfig`.
- Error codes ERR-GEN-001..ERR-GEN-016 are documented in docs/GENERATION.md.
