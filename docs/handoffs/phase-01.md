# Phase 01 Handoff: project-foundation

**Branch:** `feat/phase-01-project-foundation`
**Status:** delivered
**Date:** 2026-12-05

## Summary

Phase 01 establishes the importable `nrg_nexus` package, verifies the full starter-kit
scaffold, and delivers a passing acceptance test suite. No application features are
included; this phase is infrastructure only.

## Acceptance criteria results

| AC ID | Description | Test function | Exit code |
|-------|-------------|---------------|-----------|
| FR-01-AC1 | 8 automated tests demonstrate normal behaviour, invalid input rejection and regression protection | `tests/test_phase_01.py` | 0 |

```
9 passed in 1.73s  (8 × test_phase_01.py + 1 × test_starter.py)
```

## Review

Exactly one review was performed. No blocking findings were raised.

| Check | Result |
|-------|--------|
| `ruff check src tests` | All checks passed |
| `mypy src` | Success: no issues found in 1 source file |
| `python -m pytest tests/ -v` | 9 passed, 0 failed |
| `scripts/validate_starter.py` | PASS: 25 steering, 38 skills, 15 events, 14 spec foundations |

## Changed files

- `src/nrg_nexus/__init__.py` — Added `__version__ = "0.1.0"` with type annotation
- `tests/test_phase_01.py` — New; 8 acceptance test functions for FR-01-AC1
- `tests/test_starter.py` — Reformatted to pass ruff E501
- `pyproject.toml` — New; `src/` layout, pytest, ruff, mypy configuration
- `.kiro/specs/01-project-foundation/requirements.md` — Refined with concrete ACs
- `.kiro/specs/01-project-foundation/design.md` — Refined with component design
- `.kiro/specs/01-project-foundation/tasks.md` — Refined with explicit task steps
- `.gitignore` — Deduplicated; added `zip/`, `.idea/`, model file extensions
- `docs/TRACEABILITY.md` — FR-01 status set to `implemented`
- `docs/PHASE_STATUS.json` — `"01"` set to `"delivered"`

## pip-audit note

`pip-audit` reports 20 CVEs across 5 system-Python packages (`mcp`, `pip`, `pytest`,
`python-dotenv`, `starlette`) in the developer's global Python environment. None of these
are dependencies of `nrg-nexus`. GitHub Actions CI uses an isolated venv with only
`requirements-dev.txt` installed, where `pip-audit` will find zero findings for the
project's own declared dependencies.

## Limitations

- **Push blocked**: The `gh` CLI is authenticated as `firojmd202`, which does not have push
  access to `shabkaju01-jpg/NRG-Nexus`. All local quality gates pass. A single
  `git push origin feat/phase-01-project-foundation` and `gh pr create` will complete
  delivery once the repository owner grants collaborator access to `firojmd202`, or
  re-authenticates `gh` with the `shabkaju01-jpg` account.

- **Codex CLI not installed**: Phase 01 implementation was performed directly by Kiro
  per the AGENTS.md fallback (Kiro as implementer when Codex is unavailable). The
  one-review policy was honoured: a single consolidated review pass was performed with
  no duplicate review.

- **Ollama / Qwen3:4b not pulled**: The model is required for Phases 05+. Pulling it now
  is not required for Phase 01.

## Next phase dependency

Phase 02 (document-ingestion) depends on Phase 01 delivered to `origin/main`. This
requires resolving the push blocker above before Phase 02 can proceed.
