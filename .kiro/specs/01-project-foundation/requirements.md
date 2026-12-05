---
phase: "01"
name: "project-foundation"
requirement_id: "FR-01"
acceptance_id: "FR-01-AC1"
status: "stabilized"
skills:
  - spec-driven-development
  - architecture-design
  - agent-orchestration
  - automated-testing
  - acceptance-verification
  - automated-code-review
---

# Requirements: project-foundation

## FR-01 — Establish reproducible configuration and workflow

The project foundation shall provide a verified, reproducible development environment and
configuration baseline from which all subsequent phases are built.

### Scope (Phase 01 only)

This phase covers infrastructure and scaffolding only. No application features are implemented.

### Functional requirements

| ID | Requirement | Acceptance condition |
|----|-------------|---------------------|
| FR-01-F1 | The `nrg_nexus` package is importable with no runtime errors | `python -c "import nrg_nexus"` exits 0 |
| FR-01-F2 | Package exposes `__version__` string matching strict semver `(0\|[1-9]\d*)\.(0\|[1-9]\d*)\.(0\|[1-9]\d*)` | `_validate_version()` passes; negative cases rejected |
| FR-01-F3 | `config/ai_sdlc.json` satisfies all SDLC field requirements including agent roles and policy fields | `_validate_config()` passes; negative cases rejected |
| FR-01-F4 | All 14 phase specs contain `requirements.md`, `design.md`, `tasks.md` | `validate_starter.py` PASS |
| FR-01-F5 | 25 steering files, 38 canonical skills, 15 hook definitions; skills byte-identical across all three directories | `validate_starter.py` PASS |
| FR-01-F6 | `requirements-dev.txt` lists `pytest`, `ruff`, `mypy`, `jsonschema`, `PyYAML`, `pip-audit` | File parsed; all six names present |
| FR-01-F7 | `src/nrg_nexus/__init__.py` passes `ruff check` and `mypy` with zero errors | Exit codes 0 |
| FR-01-F8 | `.gitignore` excludes `data/raw/`, `data/evaluation/`, `data/metadata/`, `.state/`, `.venv/`, `*.zip`, `.env`; each confirmed by `git check-ignore` | Pattern presence + behavioral verification |

### Agent responsibilities (from `config/ai_sdlc.json`)

| Field | Required value | Rationale |
|-------|---------------|-----------|
| `orchestrator` | `"kiro"` | Kiro owns spec, branch, docs, delivery |
| `implementation` | `"codex"` | Codex owns implementation |
| `review` | `"codex"` | Codex performs exactly one consolidated review |
| `review_count` | `1` | No duplicate reviews |
| `human_review` | `false` | No routine human review per AGENTS.md |
| `auto_merge` | `false` | No automatic merge |
| `max_remediation_attempts` | `3` | Per MASTER AI-SDLC v5.0 |

### Acceptance criteria (FR-01-AC1)

`python -m pytest tests/test_phase_01.py -q` exits 0. 14 tests in total.

#### Positive tests

1. **test_import** — `import nrg_nexus` succeeds.
2. **test_version_format** — `_validate_version(nrg_nexus.__version__)` passes.
3. **test_config_values** — `_validate_config(config)` passes on actual `ai_sdlc.json`.
4. **test_agent_responsibilities** — agent ownership and policy fields verified.
5. **test_validate_starter_pass** — `scripts/validate_starter.py` exits 0.
6. **test_gitignore_patterns** — 7 patterns verified present in `.gitignore`.
7. **test_gitignore_behavioral** — `git check-ignore` confirms 7 paths are excluded.
8. **test_dev_deps_present** — 6 dev dependencies verified in `requirements-dev.txt`.
9. **test_acceptance_suite_timing** — collection completes in < 60 s (baseline record).

#### Negative / regression tests

10. **test_version_regression_empty** — `_validate_version("")` raises `AssertionError`.
11. **test_version_regression_loose** — `_validate_version("01.02.03")` raises `AssertionError`.
12. **test_version_regression_extra_component** — `_validate_version("1.2.3.4")` raises `AssertionError`.
13. **test_config_negative_version** — `_validate_config({version:"4.0", …})` raises `AssertionError`.
14. **test_config_negative_auto_merge** — `_validate_config({auto_merge:true, …})` raises `AssertionError`.

### Nonfunctional constraints

- CPU-only: no CUDA or GPU dependencies introduced.
- No paid runtime API calls.
- No dataset files committed.
- All code passes `ruff check` and `mypy` on `src/`.
- Test execution baseline recorded (< 60 s hard limit; typical < 5 s locally).
