# NRG Nexus — PoC dataset v2.0
Independent learning project; not affiliated with NRG or Statistics Canada. Northstar Energy Labs is fictional. Safety documents are training fixtures, not operating instructions.

## Contents
Original corporate summaries, six synthetic PDFs, DOCX, synthetic CSVs and glossary are retained. The uploaded Canada release (13 files) is preserved byte-for-byte in `data/raw/external/canada_electricity/`. Original source attribution is in SOURCE_NOTICES.md. The archive declares Statistics Canada Open Licence, not CC0; independently review terms before public redistribution. Corporate claims remain unverified. Package provenance and file hashes are in `data/metadata/`.

## Setup (Windows cmd, Python 3.12)
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python scripts/validate_data.py
python scripts/ingest_canada.py
```
Validation needs only the standard library. Canada-only ingestion requires DuckDB. Full baseline ingestion: `python scripts/ingest_data.py` (downloads embedding weights on first run; CPU). Writes Chroma, chunks.jsonl and energy.duckdb under data/databases. Seven Canada CSVs become separate canada_* tables; synthetic tables remain separate. Markdown/JSON documentation is indexed; numerical CSVs and evaluation answers are not. Blank numeric fields become SQL NULL; blank source status is represented as NULL in DuckDB, original CSV is unchanged. Do not use Python -O for the inherited validator (assertions). Dependencies are unpinned; lock after local testing.

## Analytics and evaluation
`scripts/canada_analytics.py` provides a read-only parameterized aggregate function with allowlisted metrics, explicit geography and month filters, coverage checks and provenance. It refuses partial numeric totals by returning null and coverage counts. It is not a full natural-language SQL agent. Never sum overlapping generation categories or Canada with provinces; availability is not metered demand. 2026 is incomplete. Preserve residuals and status codes. Forecast benchmark is revised historical vintage, not live forecasting.

`data/evaluation/golden_questions.json` retains 100 original questions with Q091 corrected for new evidence. `canada_questions.json` adds 100 (86 numeric and 14 documentation). Numeric labels are computed from the snapshot; documentation labels are manually authored, not independently reviewed. Split and review before tuning; repeated annual templates are not a diverse independent benchmark. Do not index evaluation answers.

## Kiro
Use `.kiro/specs/10-energy-analytics/specification-update-prompt.md` for specification-only updates before implementation. Full Graph RAG, BM25, agent routing, Ollama integration and forecasting are planned, not implemented here.

## Refresh
The bundled release is pinned. `python scripts/download_canada.py --license-reviewed "YOUR VERIFIED LICENSE AND PERMITTED USE"` downloads to KaggleHub cache only and records a separate manifest; it does not overwrite the pinned snapshot. Review schema and regenerate labels and hashes before upgrading.

## Validation status
Standard-library integrity and numeric-label validation and Python syntax checks passed in package preparation. DuckDB and embedding execution were not tested because DuckDB is unavailable in the preparation environment. Test locally before relying on ingestion. No RAG quality or performance results are claimed.
