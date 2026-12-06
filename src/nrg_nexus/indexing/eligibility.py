from pathlib import PurePosixPath

from nrg_nexus.ingestion.models import ExtractionStatus, SourceType
from nrg_nexus.ingestion.registry import Row

_EXCLUDED = {
    "eval",
    "evaluation",
    "benchmark",
    "benchmarks",
    "secrets",
    "labels",
    "metadata",
}
_APPROVED = {
    SourceType.PUBLIC_SUMMARY,
    SourceType.SYNTHETIC,
    SourceType.REFERENCE,
    SourceType.EXTERNAL_MARKET,
}


class EligibilityPolicy:
    def __init__(self, *, allow_partial: bool = False) -> None:
        self.allow_partial = allow_partial

    def skip_reason(self, document: Row, version: Row) -> str | None:
        raw_path = str(document["relative_path"]).replace(chr(92), "/")
        path = PurePosixPath(raw_path.casefold())
        if path.is_absolute() or ".." in path.parts or ":" in raw_path:
            return "unauthorized_source_path"
        if (
            _EXCLUDED.intersection(path.parts)
            or any(part.startswith(".") for part in path.parts)
            or any(
                token in path.stem
                for token in (
                    "expected_answer",
                    "benchmark_label",
                    "evaluation_question",
                )
            )
        ):
            return "excluded_data"
        if path.suffix not in {".md", ".txt", ".pdf", ".docx"}:
            return "unauthorized_source_format"
        if document["source_type"] not in _APPROVED:
            return "unauthorized_source_type"
        if version["extraction_status"] == ExtractionStatus.SUCCESS:
            return None
        if (
            self.allow_partial
            and version["extraction_status"] == ExtractionStatus.PARTIAL
        ):
            return None
        return "extraction_not_successful"
