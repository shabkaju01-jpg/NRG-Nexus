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
