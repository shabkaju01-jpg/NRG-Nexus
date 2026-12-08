# Phase 05 stabilization evidence

The authorized branch is fix/phase-05-stabilization. The Phase 04 ancestor
check succeeded. The commands were git status --short --branch (exit 0)
and git merge-base --is-ancestor 42f7d6a HEAD (exit 0).

## Verified checks

| Check | Exit | Result | Evidence |
|---|---:|---|---|
| Phase 05 offline tests with coverage | 0 | 227 passed, 5 deselected, 89.71% generation coverage | phase05-coveragefinal.log |
| Generation unit tests | 0 | 110 passed | phase05-unitfinal.log |
| Ruff | 0 | All checks passed | phase05-lintfinal.log |
| mypy | 0 | No issues in 18 files | phase05-typing.log |
| CLI health | 0 | Ollama and Qwen3 available | phase05-health.log |
| CLI validate | 0 | Four retrieval-index checks passed | phase05-validate.log |
| MiniLM boundary (AC-S37) | 0 | 256 tokens produced a 384-dimensional vector. 257 tokens returned RESOURCE_LIMIT_EXCEEDED. | phase05-embedding-boundary.log |
| Ollama model identity | 0 | Qwen3 4B Q4_K_M, ID 359d7dd4bcda | phase05-model-identity.log |
| Real CLI in both modes | 1 each | ERR-GEN-004, 180-second inference limit | phase05-cli.log |
| Controlled actual-model test | 1 | Cedar failed with ERR-GEN-004. Remaining live cases were not reached because of --maxfail=1. | phase05-actual-model.log |

The five offline deselections are test_cedar_solar_capacity,
test_nrg_yesterday_generation, test_prompt_injection_actual[False],
test_prompt_injection_actual[True], and
test_canadian_availability_uses_external_market_documentation. They use the
actual_model marker. The scoped offline suite skips them by design.

The original verification directory under .agents is read-only for this
session. The attempt to create the threshold proposal there was rejected.
This directory holds the evidence instead.

## Stabilization dispositions

| Requirement | Disposition |
|---|---|
| FR-05-S01 | Partial. The prompt bound covers the complete raw serialization and a special-token allowance. The metadata probe confirmed Qwen3 byte-level BPE. Budget boundary and deduplication tests passed. Ollama returned no completed inference with prompt_eval_count for comparison. |
| FR-05-S02 and S03 | Partial. The v1 extractive response contract below blocks unsupported alterations in the offline tests. Live behavior and material-claim relevance remain unverified. |
| FR-05-S04 | Partial. One adapter and captured request construction demonstrate top-level think=false. Health and validation passed. Both real generation modes timed out, so AC-S46 failed. |
| FR-05-S05 | Partial. Controlled and indexed suites are separate and assertions were tightened. Cedar timed out. Canadian, unsupported-question, and injection live cases were not reached. |
| FR-05-S06 | Partial. Both fixtures were classified and hashed. The benchmark distinguishes operational failure and includes deterministic metrics. Held-out thresholds and split confirmation are pending, and no full indexed-corpus evaluation was completed. |
| FR-05-S07 | Partial. The service compares the request and filters, reads authoritative registries, and checks evidence again after inference. Generation drift and withdrawal still need dedicated integration evidence. |
| FR-05-S08 | Partial. The service blocks unsupported extracts, invalid references, malformed output, and incomplete completions. Runtime and evaluation acceptance remain open. |
| FR-05-S09 | Partial. AC-S37 passed. Retrieval distinguishes child-only text from verified parent text and environment fallback. Four-way regression evidence remains incomplete. |
| FR-05-S10 | Partial. Offline tests exercised the canonical URL, bounded body and safe diagnostics code paths. Live redirect/proxy behavior and the fresh dependency audit remain unverified. The pip-audit command was limited to --version by the no-network constraint. |
| FR-05-S11 | Partial. Coverage exceeds 85%. Full live verification and indexed evaluation are outstanding. |

## Extractive response contract v1

The model selects one complete sentence and cites a single numbered block.
The service compares the sentence against cited text and uses authoritative
application provenance to populate citation fields. It adds a fixed synthetic
dataset attribution to synthetic extracts. The result is an extract from a
source and does not constitute independent verification of that source or
semantic relevance to the question.

## Token accounting

The raw Ollama request renders the single-turn Qwen3 delimiters explicitly.
The estimate counts UTF-8 bytes in the full rendered input and adds four
tokens for special-token overhead. The request reserves 512 output tokens
and a 256-token safety margin inside the 4096-token runtime context.
The MiniLM tokenizer remains specific to retrieval and embedding.
The actual prompt count comparison remains unverified because the model
request timed out.

The first regression command used pytest's default temporary directory,
which was denied. The later commands specified isolated workspace paths.
Earlier runs with obsolete transport mocks were interrupted with exit 1.


## Additional verification

| Check | Exit | Result | Evidence |
|---|---:|---|---|
| Full offline repository regression | 0 | 571 passed, 2 skipped, 8 deselected in 121.96 seconds | phase05-fullretry.log |
| Freshness and parent-context tests | 0 | 8 passed | phase05-integrity.log |
| Actual MiniLM smoke tests | 0 | 3 passed | phase05-embedding-actual.log |
| Dependency consistency | 0 | No broken requirements | phase05-dependency-check.log |
| Outbound request capture | 0 | Top-level think=false captured with mocked transport | phase05-outbound-payload.log |

The full regression collected before the three new freshness tests were added.
Those pass in the targeted and latest scoped coverage runs. The two full-suite
skips were the indexing artifact and ingestion path symlink checks. Windows
denied symlink creation. The eight deselections are listed in
phase05-livecollection.log. The three retrieval model cases later passed in
their own actual-model run.
