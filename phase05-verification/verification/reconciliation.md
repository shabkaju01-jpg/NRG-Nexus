# Historical Phase 05 acceptance reconciliation

Historical summary 52 PASS / 3 PARTIAL. Table compares each recorded criterion to stabilization evidence. An offline test pass does not establish live or restored acceptance.

| Criterion | Historical | Stabilization evidence |
|---|---|---|
| AC-05-001 | PASS | Mocked connection failure verified |
| AC-05-002 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-003 | PASS | Mocked request captured. Think moved to the top-level field |
| AC-05-004 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-005 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-006 | PASS | Mocked timeout verified and reproduced in both CLI modes |
| AC-05-007 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-008 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-009 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-010 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-011 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-012 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-013 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-014 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-015 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-016 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-017 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-018 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-019 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-020 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-021 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-022 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-023 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-024 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-025 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-026 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-027 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-028 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-029 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-030 | PASS | Historical advisory-only behavior superseded by fail-closed extraction |
| AC-05-031 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-032 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-033 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-034 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-035 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-036 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-037 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-038 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-039 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-040 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-041 | PARTIAL | Pass on iteration 2. Real JSON CLI exit 0. See cli-json.log. |
| AC-05-042 | PARTIAL | Pass on iteration 2. Real human CLI exit 0. See cli-human.log. |
| AC-05-043 | PASS | Mocked CLI path only |
| AC-05-044 | PASS | Default fixture contract covered offline. Four indexed runs with the frozen development fixture also wrote reports and exited 0. |
| AC-05-045 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-046 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-047 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-048 | PASS | Ruff exit 0 |
| AC-05-049 | PASS | mypy exit 0 |
| AC-05-050 | PASS | 110 offline generation unit tests passed |
| AC-05-051 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-052 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-053 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
| AC-05-054 | PASS | Offline construction and real HTTP no-proxy/no-redirect checks passed. |
| AC-05-055 | PASS | Offline Phase 05 suite passed. Supplemental criteria have separate dispositions |
The third item counted in the historical 52/3 summary is the group of
acceptance-script commands 9 through 13, rather than a third numbered
criterion. The source is docs/handoffs/phase-05.md, lines 163 through
176. Iteration 2 health and validate each exited 0. The supported
generation entry point remains generate, which passed in both modes.

# Supplemental acceptance reconciliation

The historical 55-row reconciliation appears above. These dispositions
apply to the restoring criteria. Passes refer to the named check outputs.
Partial rows remain open for the reasons recorded here.

| Criterion | Disposition | Evidence |
|---|---|---|
| AC-S01 | Pass | UTF-8 bound, explicit raw wrapper and live installed-model comparison in token-counts. |
| AC-S02 | Pass | Oversized and invalid prompts fail before inference. The tokenizer family and context metadata are checked on the loopback health path. |
| AC-S03 | Pass | Controlled Cedar 960/208, indexed Cedar 3119/1055, and indexed Canadian definition 3224/747, estimate followed by Ollama count. |
| AC-S04 | Pass | Targeted Unicode, identifier, exact budget, query-length and evidence omission checks; live counts are recorded separately. |
| AC-S05 | Pass | Duplicate context checks and recorded diagnostics. |
| AC-S06 | Pass | A complete cited sentence or table cell must match, with synthetic attribution supplied from application state. |
| AC-S07 | Pass | Grounding failures block delivery. The overlap warning remains advisory. |
| AC-S08 | Pass | Same-citation number and unit variants in targeted tests. |
| AC-S09 | Pass | Mixed supported and unsupported sentences are rejected. |
| AC-S10 | Pass | One inference call per generation on the exercised path. |
| AC-S11 | Pass | Version 1 contract in evidence/extractive-response-v1.md and exact-extract tests. |
| AC-S12 | Pass | Citation-index tests and pre-/post-inference evidence-integrity tests. |
| AC-S13 | Pass | One valid citation cannot authorize an unsupported extract. |
| AC-S14 | Pass | Prompt-selected citation lookup and synthetic and external-market live cases. |
| AC-S15 | Pass | Legacy provider re-export identity and actual CLI execution. |
| AC-S16 | Pass | Mock-captured top-level think flag plus Ollama replay of the request. |
| AC-S17 | Pass | Completion status, schema, output bounds and timeout tests plus actual completions. |
| AC-S18 | Pass | Both real CLI modes produced cited answers. |
| AC-S19 | Pass | Health and validate both exited 0. |
| AC-S20 | Pass | Controlled Cedar case passed 150 MW and synthetic-attribution assertions. |
| AC-S21 | Pass | Indexed dictionary test passed after exact table-cell support. |
| AC-S22 | Pass | Unsupported NRG fixture produced a valid abstention. |
| AC-S23 | Pass | Live malicious question and evidence cases passed the answer and provenance assertions. |
| AC-S24 | Pass | Four controlled cases and one indexed case are individually reported. |
| AC-S25 | Pass | All required metrics and denominators appear in the four [indexed development reports](../evidence/evaluation/development-run.md). The automated method was recorded before execution. |
| AC-S26 | Pass | Both full fixture classifications and SHA-256 hashes recorded. |
| AC-S27 | Pass | Development labels and proposed disjoint held-out IDs frozen; expected answers stay out of generation prompts. |
| AC-S28 | Pass | The four indexed development reports record distinct retrieval weights or top-k settings and the actual parent budget. |
| AC-S29 | Partial | Kiro must confirm and record thresholds before held-out execution. |
| AC-S30 | Pass | Benchmark negative paths and invalid-output classification covered in targeted tests. |
| AC-S31 | Pass | Evidence-integrity fixture tests and actual indexed CLI and generation. |
| AC-S32 | Pass | Authoritative read-only registry checks. |
| AC-S33 | Pass | During-inference registry change produces a typed failure. |
| AC-S34 | Pass | Blocking outcomes covered by generation and benchmark suites. |
| AC-S35 | Pass | Invalid-output paths fail closed with no corrective inference call. |
| AC-S36 | Pass | Invalid model output differs from valid abstention in benchmark tests. |
| AC-S37 | Pass | Pinned 256/257 embedding boundary evidence retained. |
| AC-S38 | Pass | Published index and fault-controlled context classification checks. |
| AC-S39 | Pass | Environment failure leaves parent integrity errors visible. TD-019 and TD-020 reflect evidence. |
| AC-S40 | Pass | Real no-proxy/no-redirect check, canonical-origin tests, response-limit test and one-slot inference code. |
| AC-S41 | Pass | Operational-report privacy tests and metadata-only CLI evidence. |
| AC-S42 | Partial | Redaction verified. Fresh advisory scan blocked by no-network scope and unavailable offline advisory snapshot. |
| AC-S43 | Pass | Final regression exited 0 with 583 passed and 88.39% generation coverage. See the targeted records and final-regression.log. |
| AC-S44 | Partial | Live suites, both CLI modes and all four indexed development variants have evidence. Held-out evaluation awaits Kiro confirmation and the prescribed run directory is read-only. |
| AC-S45 | Pass | Historical criterion reconciliation and this supplemental table. |
| AC-S46 | Pass | Indexed human and JSON runs finished in 139.97 s and 114.37 s respectively. |


