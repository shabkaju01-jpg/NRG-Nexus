import re
from pathlib import Path

from pydantic import ValidationError

from nrg_nexus.ingestion.models import NormalizedDocument
from nrg_nexus.ingestion.registry import Row

from .exceptions import ErrorCode, IndexingError

_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")


class ArtifactReader:
    def __init__(self, root: Path, processed_root: Path, max_bytes: int) -> None:
        self.root = root.resolve()
        self.processed_root = processed_root.resolve()
        self.max_bytes = max_bytes

    def read(self, document: Row, version: Row) -> NormalizedDocument:
        document_id = str(document["document_id"])
        version_id = str(version["version_id"])
        if not _ID.fullmatch(document_id) or not _ID.fullmatch(version_id):
            raise IndexingError(ErrorCode.ARTIFACT_OUTSIDE_ROOT)
        canonical = self.processed_root / document_id / f"{version_id}.json"
        stored = Path(version["artifact_path"])
        candidate = self.root / stored
        try:
            if (
                ".." in stored.parts
                or not candidate.is_relative_to(self.root)
                or not canonical.is_relative_to(self.root)
                or canonical.resolve() != canonical
                or candidate.resolve() != canonical
            ):
                raise IndexingError(ErrorCode.ARTIFACT_OUTSIDE_ROOT)
            with canonical.open("rb") as artifact:
                payload = artifact.read(self.max_bytes + 1)
        except (OSError, RuntimeError, ValueError) as error:
            raise IndexingError(ErrorCode.ARTIFACT_INVALID) from error
        if len(payload) > self.max_bytes:
            raise IndexingError(ErrorCode.RESOURCE_LIMIT_EXCEEDED)
        try:
            result = NormalizedDocument.model_validate_json(payload)
        except ValidationError as error:
            raise IndexingError(ErrorCode.ARTIFACT_INVALID) from error
        identity = (
            "document_id",
            "version_id",
            "version_number",
            "content_sha256",
            "ingestion_config_fingerprint",
            "extraction_status",
            "parser_version",
        )
        provenance = ("document_id", "source_id", "source_type", "relative_path")
        if any(getattr(result, key) != version[key] for key in identity) or any(
            getattr(result, key) != document[key] for key in provenance
        ):
            raise IndexingError(ErrorCode.ARTIFACT_INVALID)
        return result
