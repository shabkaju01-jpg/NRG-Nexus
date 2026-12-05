# Phase 02 Handoff: document-ingestion

**Branch:** `feat/phase-02-ingestion`
**Base commit:** `5513bc2` (Phase 01 stabilization merged to main)
**Status:** delivered
**Date:** 2026-12-05

---

## Phase objective

Modular, secure, deterministic, CPU-efficient document ingestion subsystem converting
local NRG Nexus Dataset v2.0 documents into normalized, versioned, provenance-aware
artifacts for Phase 03 consumption.

---

## Acceptance criteria results

| AC ID | Description | Result |
|-------|-------------|--------|
| AC-02-001 | Valid PDF/DOCX/MD/TXT produce schema-valid NormalizedDocument | ✅ |
| AC-02-002 | Known fixture text survives extraction/normalization | ✅ |
| AC-02-003 | PDF page refs and DOCX section refs preserved | ✅ |
| AC-02-004 | Valid manifest accepted; malformed rejected | ✅ |
| AC-02-005 | Repeated unchanged ingestion retains same doc_id+version | ✅ |
| AC-02-006 | Repeated ingestion does not create redundant versions | ✅ |
| AC-02-007 | Modified document creates exactly one new version | ✅ |
| AC-02-008 | Corrupt document in batch does not block valid documents | ✅ |
| AC-02-009 | Registry versions reference valid artifacts; writes recoverable | ✅ |
| AC-02-010 | Dry-run does not modify registry or artifacts | ✅ |
| AC-02-011 | Traversal, absolute-path, junction attempts blocked | ✅ |
| AC-02-012 | Oversized/page-limit files fail safely | ✅ |
| AC-02-013 | Encrypted/corrupt/empty-text get documented outcomes | ✅ |
| AC-02-014 | source_type preserved throughout pipeline | ✅ |
| AC-02-015 | CSV files not ingested as unstructured documents | ✅ |
| AC-02-016 | Evaluation-data paths rejected | ✅ |
| AC-02-017 | Ingestion report has accurate counts and structured errors | ✅ |
| AC-02-018 | CLI commands exit 0/non-zero appropriately | ✅ |
| AC-02-019 | No GPU/LLM/Ollama dependency | ✅ |
| AC-02-020 | All Phase 01 tests still pass | ✅ |
| AC-02-021 | ≥ 85% line coverage on nrg_nexus.ingestion | ✅ 97.31% |
| AC-02-022 | Local dataset: 14 ingested; 14 unchanged on second run | ✅ |
| AC-02-023 | Kiro→Codex delegation; one review; auto acceptance verified | ✅ |
| AC-02-024 | No Phase 03+ functionality introduced | ✅ |

---

## Test results

```
python -m pytest tests/ -q -m "not local_dataset"
81 passed, 1 skipped  (Windows symlink creation skipped; junction escape passed)

python -m pytest tests/ --cov=nrg_nexus.ingestion --cov-fail-under=85 -q -m "not local_dataset"
97.31% coverage — Required 85% reached. Exit 0.
```

---

## Review

Exactly one consolidated Codex review. Findings:

| Severity | Finding | Status |
|----------|---------|--------|
| HIGH | Symlink/junction expansion of allowlist | Fixed |
| MEDIUM | Unchanged documents re-parsed unnecessarily | Fixed |
| MEDIUM | Orphaned staging files on interrupted run | Fixed |
| LOW | Windows symlink creation test skipped (expected) | Documented |
| LOW | PyMuPDF `fitz` import FutureWarning | Documented (upstream) |

Remediation: 1 of 3 budget used (zero CI remediation attempts needed).

---

## Quality gates

| Gate | Exit code |
|------|-----------|
| `python scripts/validate_starter.py` | 0 |
| `python -m pytest tests/ -q -m "not local_dataset"` | 0 |
| `python -m pytest tests/ --cov=nrg_nexus.ingestion --cov-fail-under=85 -q -m "not local_dataset"` | 0 |
| `python -m ruff check src tests` | 0 |
| `python -m mypy src` | 0 |
| `python -m pip_audit --requirement requirements-dev.txt` | 0 |
| `python scripts/check_before_push.py` | 0 |

---

## Dataset ingestion (local, AC-02-022)

**First pass:**
- Discovered: 14 eligible documents
- Ingested (new): 14
- Deferred (CSV/JSON): 15 structured-data entries
- Failed: 0
- Duration: 165.9 ms
- Registry consistent: true

**Second pass (idempotency verification):**
- Discovered: 14
- Unchanged: 14 (zero new versions created)
- Duration: 68.4 ms (2.4× faster — no parsing needed)

**Registered documents (14):**
NRG01, NRG02, NRG03 (public_summary) |
SOL, WND, GAS, SAFE, INC01, INC02, SOP (synthetic) |
GLOSS (reference) |
CA_DATA_DICTIONARY, CA_README, CA_SOURCE_NOTICES (external_market)

---

## Architecture changes

- Added `src/nrg_nexus/ingestion/` package (25 modules)
- SQLite registry at `data/databases/documents.sqlite3` (gitignored)
- Processed artifacts at `data/processed/documents/` (gitignored)
- Phase 03 output contract: `NormalizedDocument` schema v1.0

---

## Implementation notes

- Symlink escape test skipped on Windows (os.symlink requires privilege); Windows
  junction escape test passed separately.
- PyMuPDF `fitz` FutureWarning is upstream; use `import pymupdf` in future phases.
- `quality_gate.py` updated to scope ruff to `src tests` (matching CI); pre-existing
  `scripts/` violations are starter-kit code outside Phase 02 scope.

---

## Phase 03 input contract

Phase 03 consumes `NormalizedDocument` artifacts from `data/processed/documents/`.
Schema version: `"1.0"`. Key fields: `document_id`, `version_id`, `normalized_text`,
`content_segments` (1-based `page_number` for PDFs), `source_type`, `is_synthetic`,
`content_sha256`, `text_length`.
