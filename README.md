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
