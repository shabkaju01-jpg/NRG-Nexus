# ADR 0002 — SQLite for Document Registry

**Date:** 2026-12-05
**Status:** Accepted
**Phase:** 02

## Context

Phase 02 requires a document registry to track ingestion state, versioning, and provenance.
The options considered were SQLite (stdlib), DuckDB, and PostgreSQL.

## Decision

Use SQLite (Python stdlib `sqlite3`) with WAL journal mode.

## Rationale

| Factor | SQLite | DuckDB | PostgreSQL |
|--------|--------|--------|-----------|
| Local-first | ✅ | ✅ | ❌ (server required) |
| Zero install | ✅ | ❌ | ❌ |
| Transactional writes | ✅ WAL | ✅ | ✅ |
| Concurrent readers | ✅ WAL | ✅ | ✅ |
| Concurrent writers | ❌ (one at a time) | ❌ | ✅ |
| Phase 02 write concurrency | Not needed (max_workers=1) | — | — |
| DuckDB role in project | Phase 10 analytics only | — | — |

SQLite is the correct choice: local-first, no additional install, single writer,
stdlib only, adequate for sequential ingestion.

DuckDB is reserved for Phase 10 (energy analytics). PostgreSQL adds operational
complexity not justified for a local PoC.

## Consequences

- Registry is a local file at `data/databases/documents.sqlite3` (gitignored).
- Schema versioned via `PRAGMA user_version`.
- WAL mode enables concurrent reads from CLI during ingestion.
- If multi-process ingestion is ever needed, the registry design must be revisited.
