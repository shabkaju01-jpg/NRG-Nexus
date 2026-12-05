---
phase: "01"
name: "project-foundation"
requirement_id: "FR-01"
acceptance_id: "FR-01-AC1"
status: "refined"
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
| FR-01-F2 | Package exposes `__version__` string matching semver pattern `\d+\.\d+\.\d+` | `nrg_nexus.__version__` matches regex |
| FR-01-F3 | `config/ai_sdlc.json` is valid JSON and schema-consistent | Parsed without error; `version` == `"5.0"`, `runtime.provider` == `"ollama"`, `runtime.device` == `"cpu"` |
| FR-01-F4 | All 14 phase specs contain `requirements.md`, `design.md`, `tasks.md` | `validate_starter.py` PASS |
| FR-01-F5 | 25 steering files, 38 canonical skills, 15 hook definitions present and byte-identical across `.kiro/skills`, `.agents/skills`, `engineering/skills` | `validate_starter.py` PASS |
| FR-01-F6 | `requirements-dev.txt` lists `pytest`, `ruff`, `mypy`, `jsonschema`, `PyYAML`, `pip-audit` | File parsed; all six names present |
| FR-01-F7 | `src/nrg_nexus/__init__.py` passes `ruff check` and `mypy` with zero errors | Exit codes 0 |
| FR-01-F8 | `.gitignore` excludes `data/raw/`, `data/evaluation/`, `data/metadata/`, `.state/`, `.venv/`, `*.zip`, `.env` | Each pattern verified present in file |

### Acceptance criteria (FR-01-AC1)

`python -m pytest tests/test_phase_01.py -q` exits 0.

The test suite shall assert:

1. **AC-IMPORT** — `import nrg_nexus` succeeds.
2. **AC-VERSION** — `nrg_nexus.__version__` is a non-empty string matching `^\d+\.\d+\.\d+`.
3. **AC-CONFIG** — `config/ai_sdlc.json` parses to a dict with `version=="5.0"`, `runtime.provider=="ollama"`, `runtime.device=="cpu"`, `runtime.num_gpu==0`.
4. **AC-STARTER** — `scripts/validate_starter.py` runs and exits 0 (subprocess call).
5. **AC-GITIGNORE** — `.gitignore` contains each of: `data/raw/`, `data/evaluation/`, `.state/`, `.venv/`, `.env`.
6. **AC-DEVDEPS** — `requirements-dev.txt` lines include `pytest`, `ruff`, `mypy`, `jsonschema`, `PyYAML`, `pip-audit`.
7. **AC-NEGATIVE-VERSION** — Setting `nrg_nexus.__version__ = ""` and re-testing the regex assertion raises `AssertionError` (regression guard).
8. **AC-NEGATIVE-CONFIG** — Passing a dict with `version="4.0"` to the config validator raises an assertion error.

### Nonfunctional constraints

- CPU-only: no CUDA or GPU dependencies introduced.
- No paid runtime API calls.
- No dataset files committed.
- All code passes `ruff check` and `mypy --strict` on `src/`.
- Test execution completes in under 10 seconds on any CPU.
