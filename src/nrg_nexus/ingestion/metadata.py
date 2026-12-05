from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .config import IngestionConfig
from .hashing import sha256_file, sha256_text
from .loaders.base import SEGMENT_SEPARATOR, LoadResult
from .loaders.factory import LoaderFactory
from .manifest import ManifestEntry
from .versioning import VersionManager


class MetadataEnricher:
    def __init__(self, config: IngestionConfig) -> None:
        self.config = config

    def enrich(
        self,
        entry: ManifestEntry,
        load_result: LoadResult,
        run_id: str,
        root: Path,
        *,
        content_sha256: str | None = None,
    ) -> dict[str, Any]:
        path = root / entry.path
        relative_path = Path(entry.path).as_posix()
        loader = LoaderFactory.for_path(path)
        document_id = (
            entry.document_id
            or sha256_text(f"{entry.source_type.value}:{relative_path}")[:16]
        )
        checksum = content_sha256 if content_sha256 is not None else sha256_file(path)
        version_id = VersionManager.compute_version_id(
            document_id,
            checksum,
            loader.PARSER_VERSION,
        )
        text = SEGMENT_SEPARATOR.join(segment.text for segment in load_result.segments)
        return {
            "document_id": document_id,
            "source_id": entry.document_id or document_id,
            "version_id": version_id,
            "title": entry.title or path.stem,
            "source_type": entry.source_type,
            "source_uri": entry.source_url,
            "relative_path": relative_path,
            "file_format": path.suffix.lower(),
            "file_size_bytes": path.stat().st_size,
            "publication_date": entry.publication_date,
            "source_version": str(entry.version) if entry.version is not None else None,
            "license": entry.license,
            "verification_status": entry.verification_status,
            "is_synthetic": entry.is_synthetic,
            "content_sha256": checksum,
            "parser_name": loader.PARSER_NAME,
            "parser_version": loader.PARSER_VERSION,
            "ingestion_config_fingerprint": self.config.config_fingerprint(),
            "ingested_at": datetime.now(UTC),
            "ingestion_run_id": run_id,
            "extraction_status": load_result.extraction_status,
            "warnings": load_result.warnings,
            "normalized_text": text,
            "content_segments": load_result.segments,
            "text_length": len(text),
            "page_count": load_result.page_count,
        }
