# Technical Debt Register

Inherited and accepted debt, reviewed at each phase boundary. Each entry
records owner, impact and the trigger for resolution. No entry excuses a
weakened quality gate; scoped gates are the approved policy (see
docs/OPERATIONS.md and scripts/quality_gate.py).

| ID | Title | Origin | Impact | Resolution trigger | Status |
|---|---|---|---|---|---|
| TD-001 | 182 Ruff violations in legacy `scripts/` starter-kit code | Phase 02 review (repository-wide Ruff exit 1; scoped check exit 0) | Repository-wide `ruff check` cannot be a gate; approved scope is `src tests` (matches CI) | Modernize or retire starter scripts in a dedicated chore phase | open |
| TD-002 | PyMuPDF `fitz` compatibility import FutureWarning | Phase 02 review (upstream) | Warning noise; future PyMuPDF removes `fitz` alias | Migrate to `import pymupdf` when parsers are next touched | open |
| TD-003 | Windows symlink creation test skipped | Phase 02 review | Symlink-escape test not exercised on Windows without Developer Mode | Enable Developer Mode or run CI on Linux for that case | open (junction escape test passes) |
| TD-004 | No isolated virtual environment; project runs on pyenv global Python 3.12.10 | Phase 02/03 environment | Environment drift risk between machines | Introduce a venv when the runtime is scripted for release | resolved (Phase 04 env setup: .venv created at repo root, Python 3.12.10, torch 2.15.0+cpu, pydantic 2.10.3 pinned, all deps installed; baseline 111 passed, 2 skipped; commit 561bc7b) |
| TD-005 | Empty benchmark fixture — relevant_chunk_ids all empty in tests/fixtures/retrieval_queries.json | Phase 04 review finding F04-01 (MAJOR) | All B04-01..B04-04 benchmark metrics are 0.0; cannot detect retrieval quality regressions | Populate fixture with human relevance judgements before Phase 12 evaluation thresholds | open |
| TD-006 | Parent context ordering by RRF score instead of sequence_number | Phase 04 review finding F04-06 (MINOR) | Context presented in retrieval order, not document order; minor quality deviation | Fix context.py ordering in Phase 04 or Phase 05 cleanup chore | open |
| TD-007 | 19 mypy 'Missing type arguments for generic type' errors in 5 retrieval files | Phase 04 review finding F04-07 (MINOR) | Annotation quality; no runtime impact | Annotate generics when retrieval module is next touched | open |
| TD-008 | F841 unused variable 'truncated' in sparse/registry.py:152 | Phase 04 review finding F04-04 (MINOR) | Style/annotation; no logic impact | Fix with ruff --fix when module is next touched | open |
| TD-009 | URI reconstruction in service.py:117 uses fragile string manipulation; exception swallowed | Phase 04 review finding F04-05 (MINOR) | Reconciliation defaults to True on exception; potential false-positive health | Harden URI construction and exception handling in Phase 04/05 cleanup | open |
| TD-010 | Pre-existing dependency vulnerabilities: chromadb 1.5.9 (4), filelock 4.2.4 (35), setuptools 78.1.0 (3) | Phase 04 pip_audit; all pre-existing Phase 03 | Security risk from upstream deps; 0 new Phase 04 vulnerabilities | Upgrade filelock to 4.3.0, setuptools to 78.1.1+ at next dependency maintenance window | open |

Policy notes:

- Ruff scope: `python -m ruff check src tests` is the approved gate; `scripts/`
  is starter-kit code tracked by TD-001. Recorded in the Phase 02 handoff and
  enforced by `scripts/quality_gate.py` and `.github/workflows/ci.yml`.
- The original failed Phase 02 Codex report (status `failed`, RUFF-REPOSITORY
  exit 1) is preserved verbatim at `.state/02/codex-to-kiro.json` (gitignored,
  included in the Phase 02 review ZIP).
- TD-004 resolved at commit 561bc7b (Phase 04 environment setup).
- TD-005..TD-010 are new Phase 04 items. TD-005 (empty benchmark fixture) is
  MAJOR and must be resolved before Phase 12 evaluation gates. TD-006..TD-010
  are MINOR and do not block Phase 05.
