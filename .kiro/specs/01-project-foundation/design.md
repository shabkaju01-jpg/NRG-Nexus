---
phase: "01"
name: "project-foundation"
status: "refined"
---

# Design: project-foundation

## Objective

Establish a verified, importable `nrg_nexus` package, a validated configuration baseline,
and a complete starter-kit scaffold from which all subsequent phases build.

## Scope

Phase 01 is infrastructure only. No retrieval, embedding, LLM, or UI code is introduced.

## Architecture constraints

| Constraint | Rationale |
|------------|-----------|
| CPU-only | Ollama Qwen3 4B runs CPU; no GPU dependency added in any phase |
| `src/` layout | `src/nrg_nexus/` isolates the importable package from scripts and tests |
| No runtime deps in Phase 01 | `requirements.txt` lists future-phase deps; none are imported in Phase 01 src |
| `__version__` in `__init__.py` | Single source of truth; semver `0.1.0` for Phase 01 |
| Typed interfaces only | All public symbols carry type annotations; `mypy --strict` must pass |

## Component design

### `src/nrg_nexus/__init__.py`

```python
"""NRG Nexus — energy intelligence PoC."""

__version__: str = "0.1.0"
```

Minimal. Only `__version__` is exported. Future phases add submodules.

### Configuration contract (`config/ai_sdlc.json`)

Already present and validated by `validate_starter.py`. Phase 01 adds no new fields.
The configuration is read-only in this phase.

### Validation scripts (pre-existing, no changes)

- `scripts/validate_starter.py` — validates JSON syntax, Python AST, YAML, schemas, skill counts, steering counts, hook counts, spec files, skill drift.
- `scripts/validate_data.py` — validates dataset (not run in CI; dataset not committed).
- `scripts/quality_gate.py` — orchestrates `validate_starter`, pytest, ruff, mypy, pip-audit.

### Test design (`tests/test_phase_01.py`)

New file created by Codex. All 8 acceptance criteria map 1:1 to test functions:

| Test function | AC ID | Mechanism |
|---------------|-------|-----------|
| `test_import` | AC-IMPORT | `import nrg_nexus` |
| `test_version_format` | AC-VERSION | `re.match(r"^\d+\.\d+\.\d+$", nrg_nexus.__version__)` |
| `test_config_values` | AC-CONFIG | `json.load` + field assertions |
| `test_validate_starter_pass` | AC-STARTER | `subprocess.run([sys.executable, "scripts/validate_starter.py"], check=True)` |
| `test_gitignore_patterns` | AC-GITIGNORE | `Path(".gitignore").read_text()` contains each pattern |
| `test_dev_deps_present` | AC-DEVDEPS | `Path("requirements-dev.txt").read_text()` contains each dep |
| `test_version_regression` | AC-NEGATIVE-VERSION | Assert regex fails on `""` |
| `test_config_negative` | AC-NEGATIVE-CONFIG | Assert version field `"4.0"` fails assertion |

## Failure modes and mitigations

| Failure | Detection | Mitigation |
|---------|-----------|-----------|
| `import nrg_nexus` fails | `test_import` | Fix `__init__.py` syntax |
| `__version__` missing or malformed | `test_version_format` | Set correct semver string |
| Config JSON parse error | `test_config_values` + `validate_starter.py` | Fix JSON syntax |
| Skill drift | `validate_starter.py` | Re-run `sync_skills.py` |
| `mypy` type errors | `quality_gate.py` | Add/fix type annotations |
| `ruff` lint errors | `quality_gate.py` | Auto-fix with `ruff --fix` or manual correction |

## ADR reference

- `docs/adr/0001-local-first.md` — CPU-only, localhost, no cloud runtime.

## Traceability

FR-01 → FR-01-AC1 → `tests/test_phase_01.py` (8 test functions) → Phase 01 delivered.
