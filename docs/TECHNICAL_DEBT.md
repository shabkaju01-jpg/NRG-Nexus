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
| TD-004 | No isolated virtual environment; project runs on pyenv global Python 3.12.10 | Phase 02/03 environment | Environment drift risk between machines | Introduce a venv when the runtime is scripted for release | resolved (Phase 04 env setup: .venv created at repo root, Python 3.12.10, torch 2.15.0+cpu, pydantic 2.10.3 pinned, all deps installed; baseline 111 passed, 2 skipped) |

Policy notes:

- Ruff scope: `python -m ruff check src tests` is the approved gate; `scripts/`
  is starter-kit code tracked by TD-001. Recorded in the Phase 02 handoff and
  enforced by `scripts/quality_gate.py` and `.github/workflows/ci.yml`.
- The original failed Phase 02 Codex report (status `failed`, RUFF-REPOSITORY
  exit 1) is preserved verbatim at `.state/02/codex-to-kiro.json` (gitignored,
  included in the Phase 02 review ZIP).
