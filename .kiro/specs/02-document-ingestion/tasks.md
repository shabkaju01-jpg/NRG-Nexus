---
phase: "02"
name: "document-ingestion"
status: "delivered"
---

# Tasks: document-ingestion

## Task 02.1 — Specification refinement ✅ (Kiro)
- [x] Inspect actual dataset manifest and directory structure.
- [x] Classify all 29 manifest entries: 14 ingestible, 12 structured/metadata, 3 excluded.
- [x] Write `requirements.md` with 23 FRs, 8 NFRs, 24 ACs, security requirements.
- [x] Write `design.md` with component architecture, data models, registry schema,
      versioning strategy, loader interface, security boundaries, failure recovery,
      error taxonomy, Phase 03 output contract.
- [x] Write `tasks.md` with dependency-ordered implementation tasks.
- [x] Validate spec consistency: each FR maps to at least one AC and test location.

## Task 02.2 — Dependencies and configuration ✅ (Codex)
- [x] pymupdf, python-docx verified in requirements.txt.
- [x] pytest-cov added to requirements-dev.txt.
- [x] pyproject.toml updated with coverage configuration.
- [x] tests/fixtures/ created with make_fixtures.py and 4 fixture files.

## Task 02.3 — Core models and configuration ✅ (Codex)
- [x] src/nrg_nexus/ingestion/__init__.py
- [x] src/nrg_nexus/ingestion/exceptions.py — IngestionError + all 16 error codes
- [x] src/nrg_nexus/ingestion/models.py — NormalizedDocument, ContentSegment, IngestionReport
- [x] src/nrg_nexus/ingestion/config.py — IngestionConfig with fingerprint method

## Task 02.4 — Hashing and normalization ✅ (Codex)
- [x] src/nrg_nexus/ingestion/hashing.py
- [x] src/nrg_nexus/ingestion/normalization.py

## Task 02.5 — Document loaders ✅ (Codex)
- [x] loaders/base.py, factory.py, pdf.py, docx.py, markdown.py, text.py

## Task 02.6 — Discovery, validation, manifest ✅ (Codex)
- [x] validators.py, manifest.py, discovery.py

## Task 02.7 — Metadata enrichment and identity ✅ (Codex)
- [x] metadata.py with document_id and version_id derivation

## Task 02.8 — SQLite registry ✅ (Codex)
- [x] registry.py — WAL, FK, parameterized queries, transactions, reconcile()

## Task 02.9 — Deduplication, versioning, artifact persistence ✅ (Codex)
- [x] deduplication.py, versioning.py, persistence.py (atomic write, reconcile)

## Task 02.10 — Ingestion service, reporting, observability ✅ (Codex)
- [x] reporting.py, service.py — full pipeline with dry-run and failure isolation

## Task 02.11 — CLI ✅ (Codex)
- [x] cli.py — 7 commands, correct exit codes

## Task 02.12 — Security tests ✅ (Codex)
- [x] test_path_security.py, test_resource_limits.py, test_data_exclusion.py

## Task 02.13 — Consolidated code review ✅ (Codex — 1 review)
- [x] One consolidated review; 2 HIGH fixed, 2 MEDIUM fixed, 2 LOW documented.

## Task 02.14 — Acceptance verification ✅ (Codex)
- [x] 81 passed, 1 skipped; 97.31% coverage; ruff/mypy clean; starter valid.
- [x] .state/02/codex-to-kiro.json written.

## Task 02.15 — Dataset integration ✅ (Kiro)
- [x] First pass: 14 new documents ingested in 165.9 ms. 0 failures.
- [x] Second pass: 14 unchanged — no duplicate versions created.
- [x] data/databases/documents.sqlite3 consistent. 14 artifacts in data/processed/.

## Task 02.16 — Documentation and delivery ✅ (Kiro)
- [x] docs/TRACEABILITY.md — FR-02 implemented
- [x] docs/PHASE_STATUS.json — "02": "delivered"
- [x] docs/handoffs/phase-02.md written
- [x] docs/adr/0002-sqlite-registry.md written
- [x] .kiro/specs/02-document-ingestion/ fully updated
- [ ] Commit, push, create PR — in progress
- [ ] GitHub Actions CI — pending

## Acceptance command

```bash
python -m pytest tests/ -q -m "not local_dataset"
# 81 passed, 1 skipped — exit 0 ✅

python -m pytest tests/ --cov=nrg_nexus.ingestion --cov-fail-under=85 -q -m "not local_dataset"
# 97.31% coverage — exit 0 ✅
```
