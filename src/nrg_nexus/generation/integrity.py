"""Read-only verification of evidence against the published corpus."""

from pathlib import Path

from pydantic import ValidationError

from nrg_nexus.indexing.exceptions import IndexingError
from nrg_nexus.indexing.models import ChildChunk, ParentChunk
from nrg_nexus.retrieval.config import RetrievalConfig
from nrg_nexus.retrieval.exceptions import RetrievalError
from nrg_nexus.retrieval.models import EvidenceItem
from nrg_nexus.retrieval.registry_adapter import (
    IndexingRegistryReader,
    IngestionRegistryReader,
)

from .exceptions import ErrorCode, GenerationError
from .models import Citation


class EvidenceIntegrity:
    def __init__(self, root: Path, config: RetrievalConfig) -> None:
        indexing = config.indexing
        self._index = IndexingRegistryReader(
            indexing.resolve_path(root, indexing.registry.path)
        )
        self._ingestion = IngestionRegistryReader(
            indexing.resolve_path(root, indexing.registry.ingestion_path)
        )

    def verify(
        self, items: list[EvidenceItem], *, expected_generation: str | None = None
    ) -> str:
        try:
            return self._verify(items, expected_generation)
        except (RetrievalError, IndexingError, ValidationError):
            raise GenerationError(
                ErrorCode.RETRIEVAL_INTEGRITY_FAILURE,
                "Authoritative evidence is unavailable",
            ) from None

    def _verify(
        self, items: list[EvidenceItem], expected_generation: str | None
    ) -> str:
        generation = self._index.get_active_generation()
        if not generation or generation["status"] != "active":
            raise GenerationError(
                ErrorCode.RETRIEVAL_INTEGRITY_FAILURE, "No active generation"
            )
        generation_id: str = generation["generation_id"]
        if expected_generation is not None and generation_id != expected_generation:
            raise GenerationError(
                ErrorCode.RETRIEVAL_INTEGRITY_FAILURE, "Index generation changed"
            )

        active_ids = self._index.get_active_child_chunk_ids(generation_id)
        active_versions = self._index.get_active_document_versions(generation_id)
        for item in items:
            if (
                item.child_chunk_id not in active_ids
                or active_versions.get(item.document_id) != item.version_id
            ):
                raise GenerationError(
                    ErrorCode.RETRIEVAL_INTEGRITY_FAILURE, "Inactive evidence"
                )
            current = self._ingestion.get_current_version(item.document_id)
            if (
                not current
                or current["version_id"] != item.version_id
                or current["content_sha256"] != item.content_sha256
            ):
                raise GenerationError(
                    ErrorCode.RETRIEVAL_INTEGRITY_FAILURE, "Stale evidence"
                )
            child = ChildChunk.model_validate_json(
                self._index.get_child_chunk_payload(generation_id, item.child_chunk_id)
            )
            parent = ParentChunk.model_validate_json(
                self._index.get_parent_chunk_payload(
                    generation_id, child.parent_chunk_id
                )
            )
            if (
                child.text != item.child_text
                or parent.document_id != child.document_id
                or parent.version_id != child.version_id
                or item.context_text
                != (
                    child.text
                    if item.context_kind in {"child_only", "child_environment_fallback"}
                    else parent.text
                )
                or any(
                    getattr(child, field) != getattr(item, field)
                    for field in Citation.model_fields
                )
            ):
                raise GenerationError(
                    ErrorCode.RETRIEVAL_INTEGRITY_FAILURE, "Evidence mismatch"
                )
        return generation_id
