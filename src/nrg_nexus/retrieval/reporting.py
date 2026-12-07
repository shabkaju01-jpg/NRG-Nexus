"""Retrieval observability: stage latency recording and report writing."""
import json
import logging
from pathlib import Path

from .models import RetrievalResponse

logger = logging.getLogger(__name__)


class RetrievalObserver:
    def __init__(self, report_dir: Path) -> None:
        self._report_dir = report_dir

    def record(self, response: RetrievalResponse) -> None:
        """Write a JSON diagnostic report (no query text, no document content, no embeddings).

        ST04-10: query_original and query_normalized are excluded from persisted events.
        Only structural metadata (counts, latencies, filter presence flags) is written.
        """
        d = response.diagnostics
        report = {
            "run_id": d.run_id,
            # ST04-10: query text NOT persisted — omit query_original and query_normalized
            "top_k": d.top_k,
            "filters": {
                "source_type": response.request.filters.source_type,
                "is_synthetic": response.request.filters.is_synthetic,
                "document_id": bool(response.request.filters.document_id),
                "source_id": bool(response.request.filters.source_id),
            },
            "dense_hits": d.dense_hits,
            "sparse_hits": d.sparse_hits,
            "fused_candidates": d.fused_candidates,
            "parent_expansions": d.parent_expansions,
            "stage_latencies_ms": d.stage_latencies_ms,
            "warnings": d.warnings,
        }
        try:
            self._report_dir.mkdir(parents=True, exist_ok=True)
            report_path = self._report_dir / f"{d.run_id}.json"
            report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        except OSError as exc:
            logger.warning("Failed to write retrieval report: %s", exc)
