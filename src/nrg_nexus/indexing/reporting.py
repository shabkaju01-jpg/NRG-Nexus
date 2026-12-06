import json
from datetime import UTC, datetime
from pathlib import Path
from sqlite3 import Connection

from .models import IndexingReport


def summarize(report: IndexingReport) -> dict[str, object]:
    outcomes = report.outcomes
    lookups = report.cache_hits + report.cache_misses
    embedding_ms = report.durations_ms.get("embedding", 0)
    counts = {
        name: sum(outcome.status == name for outcome in outcomes)
        for name in ("planned", "indexed", "unchanged", "skipped", "failed")
    }
    return {
        **report.model_dump(mode="json"),
        "counts": {
            **counts,
            "discovered": len(outcomes),
            "eligible": len(outcomes) - counts["skipped"],
        },
        "cache_hit_rate": report.cache_hits / lookups if lookups else 0,
        "embeddings_per_second": (
            report.embeddings_generated * 1000 / embedding_ms if embedding_ms else 0
        ),
    }


def record(connection: Connection, report: IndexingReport, report_dir: Path) -> None:
    report.completed_at = datetime.now(UTC)
    report_dir.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(summarize(report))
    with connection:
        connection.execute(
            "INSERT INTO indexing_runs VALUES (?,?,?)",
            (report.run_id, report.generation_id, payload),
        )
        connection.executemany(
            "INSERT INTO indexing_events VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                (
                    report.run_id,
                    outcome.document_id,
                    outcome.source_id,
                    outcome.version_id,
                    report.generation_id,
                    report.model_fingerprint,
                    "index_document",
                    outcome.status,
                    outcome.error_code,
                    outcome.duration_ms,
                )
                for outcome in report.outcomes
            ),
        )
    (report_dir / f"{report.run_id}.json").write_text(payload + "\n", encoding="utf-8")
