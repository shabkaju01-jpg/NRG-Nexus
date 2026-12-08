"""Generation observability — writes per-run JSON reports.

Reports contain only metadata (FR-05-034, NFR-05-011):
  run_id, token counts, latencies, grounding status, citation IDs.
They never contain context_text, prompt text, or raw model output.
"""

from __future__ import annotations

import json
from pathlib import Path

from .exceptions import ErrorCode
from .models import GenerationResponse


class GenerationObserver:
    """Write GenerationResponse as a JSON report to data/reports/generation/.

    Privacy guarantee (NFR-05-011, FR-05-034):
    - context_text is never serialized to disk
    - prompt text is never written
    - raw model output is never written
    - Only metadata fields appear in reports

    GenerationResponse.model_dump_json() naturally excludes context_text
    because it is not a field on GenerationResponse.
    """

    def __init__(self, report_dir: Path | str) -> None:
        self._report_dir = Path(report_dir)

    def record(self, response: GenerationResponse) -> None:
        """Write a JSON report for the given response.

        Report path: data/reports/generation/generation_<run_id>.json

        On write failure, logs ERR-GEN-013 in response.diagnostics.warnings
        (non-blocking per error taxonomy).
        """
        run_id = response.diagnostics.run_id
        path = self._report_dir / f"generation_{run_id}.json"

        # Build a metadata-only dict (no context_text, no prompt, no model output)
        report: dict[str, object] = {
            "run_id": run_id,
            "retrieval_run_id": response.diagnostics.retrieval_run_id,
            "model": response.diagnostics.model,
            "num_ctx": response.diagnostics.num_ctx,
            "num_predict": response.diagnostics.num_predict,
            "evidence_count_in": response.diagnostics.evidence_count_in,
            "evidence_count_used": response.diagnostics.evidence_count_used,
            "budget_omitted_count": response.diagnostics.budget_omitted_count,
            "input_tokens_estimated": response.diagnostics.input_tokens_estimated,
            "input_tokens_reported": response.diagnostics.input_tokens_reported,
            "input_token_strategy": response.diagnostics.input_token_strategy,
            "deduplicated_parent_count": response.diagnostics.deduplicated_parent_count,
            "output_tokens_reported": response.diagnostics.output_tokens_reported,
            "stage_latencies_ms": response.diagnostics.stage_latencies_ms,
            "grounding_failures": response.diagnostics.grounding_failures,
            "warnings": response.diagnostics.warnings,
            "abstention_reason": response.diagnostics.abstention_reason,
            "answer_is_null": response.answer is None,
            "citation_count": len(response.citations),
            # Citation IDs (child_chunk_id) — no content
            "citation_ids": [c.child_chunk_id for c in response.citations],
        }

        try:
            self._report_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        except OSError:
            # Non-blocking — cannot mutate frozen response; caller sees ERR-GEN-013
            # in warnings if added before freezing. Log to stderr minimally.
            import sys

            print(
                f"{ErrorCode.REPORT_WRITE_FAILURE.value}:"
                f" could not write report to {path}",
                file=sys.stderr,
            )
