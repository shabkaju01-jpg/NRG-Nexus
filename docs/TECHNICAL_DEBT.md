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
| TD-005 | Empty benchmark fixture — relevant_chunk_ids all empty in tests/fixtures/retrieval_queries.json | Phase 04 review finding F04-01 (MAJOR) | All B04-01..B04-04 benchmark metrics are 0.0; cannot detect retrieval quality regressions | Populate fixture with human relevance judgements before Phase 12 evaluation thresholds | resolved (ST04-09: fixture populated with 10 queries with relevance judgements; actual metrics: Recall@5=1.00, MRR≥0.825, nDCG@5≥0.869 for all baselines; stabilization commit 76cbc48) |
| TD-006 | Parent context ordering by RRF score instead of sequence_number | Phase 04 review finding F04-06 (MINOR) | Context presented in retrieval order, not document order; minor quality deviation | Fix context.py ordering in Phase 04 or Phase 05 cleanup chore | resolved (ST04-08: expand() now returns parents sorted by sequence_number ascending; AC-04-034 updated to PASS; stabilization commit 76cbc48) |
| TD-007 | 19 mypy 'Missing type arguments for generic type' errors in 5 retrieval files | Phase 04 review finding F04-07 (MINOR) | Annotation quality; no runtime impact | Annotate generics when retrieval module is next touched | resolved (ST04 Codex remediation: mypy now reports 0 errors across 80 source files; stabilization commit 76cbc48) |
| TD-008 | F841 unused variable 'truncated' in sparse/registry.py:152 | Phase 04 review finding F04-04 (MINOR) | Style/annotation; no logic impact | Fix with ruff --fix when module is next touched | resolved (ST04 Codex remediation: ruff now reports 0 violations; stabilization commit 76cbc48) |
| TD-009 | URI reconstruction in service.py:117 uses fragile string manipulation; exception swallowed | Phase 04 review finding F04-05 (MINOR) | Reconciliation defaults to True on exception; potential false-positive health | Harden URI construction and exception handling in Phase 04/05 cleanup | resolved (ST04-06: fail-closed behavior — exception now sets reconciliation_ok=False; registry path uses _db_path directly; sparse_corpus_ok check added; stabilization commit 76cbc48) |
| TD-010 | Pre-existing dependency vulnerabilities: chromadb 1.5.9 (4), filelock 4.2.4 (35), setuptools 78.1.0 (3) | Phase 04 pip_audit; all pre-existing Phase 03 | Security risk from upstream deps; 0 new Phase 04 vulnerabilities | Upgrade filelock to 4.3.0, setuptools to 78.1.1+ at next dependency maintenance window | open (ST04-11 audit: chromadb no fix available, local embedded PoC only; filelock single-user no shared sticky dirs; setuptools dev-only; documented exception in stabilization-codex-report.json) |
| TD-011 | Embedding fingerprint mismatch: indexed fingerprint 13ec09d6b2f1c4fa ≠ runtime fingerprint 7e048bbbc6f02b40 | Phase 04 delivery environment (ERR-RET-003) | CLI search failed with ERR-RET-003; live retrieval blocked | Rebuild index in runtime environment using existing generation lifecycle | resolved (ST04-01: index rebuilt via rebuild CLI; new generation 02a181be2105471ab0d77274f40dad5f, fingerprint 7e048bbbc6f02b40; 32 vectors, 14 docs, reconciliation clean; live search confirmed; st04-01-evidence.json) |

| TD-012 | chromadb 1.5.9 PYSEC-2026-311+3813+3814+3815: 5 advisories, no fix available | Phase 04 final acceptance pip_audit (2026-12-07) | Security risk in chromadb; trust_remote_code=False enforced; local-only embedded PoC deployment; no fix available as of 2026-12-07 | Upgrade chromadb when a fixed version becomes available; re-audit at next dependency maintenance window | open (PERMITTED_EXCEPTION — no fix available, trust_remote_code=False, local-only) |
| TD-013 | filelock 4.2.4 advisories (35 advisories) cleared | Phase 04 final acceptance pip_audit (2026-12-07) | Previously open from TD-010 | Upgraded to filelock 4.3.3; 0 advisories as of 2026-12-07 | resolved (filelock now 4.3.3, 0 advisories; pinned in pyproject.toml) |
| TD-014 | setuptools 78.1.0 advisories (3 advisories) cleared | Phase 04 final acceptance pip_audit (2026-12-07) | Previously open from TD-010 | Upgraded to setuptools 84.2.1; 0 advisories as of 2026-12-07 | resolved (setuptools now 84.2.1, 0 advisories; pinned in pyproject.toml) |

Policy notes:

- Ruff scope: `python -m ruff check src tests` is the approved gate; `scripts/`
  is starter-kit code tracked by TD-001. Recorded in the Phase 02 handoff and
  enforced by `scripts/quality_gate.py` and `.github/workflows/ci.yml`.
- The original failed Phase 02 Codex report (status `failed`, RUFF-REPOSITORY
  exit 1) is preserved verbatim at `.state/02/codex-to-kiro.json` (gitignored,
  included in the Phase 02 review ZIP).
- TD-004 resolved at commit 561bc7b (Phase 04 environment setup).
- TD-005..TD-010 are Phase 04 items. TD-005 (empty benchmark fixture) was MAJOR;
  resolved by ST04-09. TD-006 (parent ordering) resolved by ST04-08. TD-007 and
  TD-008 (mypy/ruff annotation quality) resolved by ST04 Codex remediation.
  TD-009 (fail-open reconciliation) resolved by ST04-06. TD-010 (dependency
  vulnerabilities) remains open — no blocking unmitigated CVEs for nrg_nexus code.
- TD-001..TD-003 inherited; TD-004 resolved; TD-005..TD-010 introduced in Phase 04; TD-011 introduced and resolved in Phase 04 stabilization.
- TD-012 (chromadb PYSEC-2026-311+3813+3814+3815): introduced at Phase 04 final acceptance (2026-12-07); no fix available; PERMITTED_EXCEPTION documented in final-acceptance-report.json and phase-04.md Final Acceptance section.
- TD-013 (filelock) resolved at Phase 04 final acceptance: upgraded to 4.3.3, 0 advisories, pinned in pyproject.toml.
- TD-014 (setuptools) resolved at Phase 04 final acceptance: upgraded to 84.2.1, 0 advisories, pinned in pyproject.toml.
