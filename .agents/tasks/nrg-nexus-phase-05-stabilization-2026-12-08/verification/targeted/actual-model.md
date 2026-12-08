# Actual model

The controlled fixture cases are in test_actual_model.py. The Canadian
benchmark case in test_indexed_generation.py uses the real indexed corpus.
The [schema run](actual-model-schema-retry.log) records the command,
per-case result and process exit. [Runtime](runtime.log) records Ollama
0.40.21 and the Q4_K_M model. [Probe](probe-retry.log) records digest
prefix 359d7dd4bcda and 100% CPU.

The schema run recorded four controlled passes and one indexed failure
(process exit 1). The indexed Canadian case reached inference and
abstained because the earlier sentence split included Markdown table
delimiters. The [diagnosis](canada-diagnose.log) and [indexed rerun](canada-final.log)
record the correction and the indexed result of one pass (exit 0).

[MiniLM retrieval smoke](retrieval-live-enabled.log) exited 0 with three passes. The initial smoke invocation skipped all three tests because ACTUAL_MODEL_TESTS was unset. The second invocation explicitly enabled it.
