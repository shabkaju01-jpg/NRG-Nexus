"""Retrieval snapshot: consistent generation/collection state for a single query run."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from nrg_nexus.indexing.config import EmbeddingConfig
from nrg_nexus.indexing.embeddings.sentence_transformer import model_snapshot

from .exceptions import ErrorCode, RetrievalError


def resolve_snapshot(config: EmbeddingConfig) -> Path:
    """Return the local snapshot path for the pinned all-MiniLM-L6-v2 model."""
    return model_snapshot(config)


@dataclass(frozen=True)
class RetrievalSnapshot:
    """Immutable snapshot of retrieval index state captured before a query run.

    All retrieval stages (dense, sparse, fusion, parent expansion) must use the
    same snapshot to prevent mixed-generation results.
    """

    generation_id: str
    collection_name: str
    model_fingerprint: str
    # Mapping document_id -> version_id for all eligible documents in this generation
    eligible_versions: dict[str, str] = field(default_factory=dict)
    # Whether the sparse index is synced to this generation
    sparse_compatible: bool = False


def capture_snapshot(
    indexing_reader: object,
    sparse_store: object,
    *,
    max_retries: int = 1,
) -> RetrievalSnapshot:
    """Capture a consistent retrieval snapshot, retrying once on generation change.

    Parameters
    ----------
    indexing_reader:
        An ``IndexingRegistryReader`` instance.
    sparse_store:
        A ``SparseStore`` instance.
    max_retries:
        Maximum retry attempts on generation change detection (default 1).

    Raises
    ------
    RetrievalError
        ``ErrorCode.INDEX_UNAVAILABLE`` if no active generation exists or if
        consistency cannot be established after ``max_retries`` attempts.
    """
    # Import here to avoid circular imports at module load time
    from .registry_adapter import IndexingRegistryReader  # noqa: F401
    from .sparse.registry import SparseStore  # noqa: F401

    for attempt in range(max_retries + 1):
        gen = indexing_reader.get_active_generation()  # type: ignore[attr-defined]
        if gen is None:
            raise RetrievalError(ErrorCode.INDEX_UNAVAILABLE, "No active generation")
        if gen.get("status") != "active":
            raise RetrievalError(
                ErrorCode.INDEX_UNAVAILABLE,
                f"Generation {gen.get('generation_id')!r} has status"
                f" {gen.get('status')!r}, expected 'active'",
            )

        generation_id: str = gen["generation_id"]
        collection_name: str = gen["collection_name"]
        model_fingerprint: str = gen["model_fingerprint"]

        # Capture eligible document versions for this generation
        eligible_versions = indexing_reader.get_active_document_versions(  # type: ignore[attr-defined]
            generation_id
        )

        # Re-read active generation to detect mid-capture change
        gen2 = indexing_reader.get_active_generation()  # type: ignore[attr-defined]
        if gen2 is None or gen2.get("generation_id") != generation_id:
            # Generation changed between reads
            if attempt < max_retries:
                continue
            raise RetrievalError(
                ErrorCode.INDEX_UNAVAILABLE,
                "Active generation changed during snapshot capture; "
                "consistency could not be established",
            )

        # Check sparse compatibility
        last_sparse_gen = sparse_store.get_last_sync_generation_id()  # type: ignore[attr-defined]
        sparse_compatible = last_sparse_gen == generation_id

        return RetrievalSnapshot(
            generation_id=generation_id,
            collection_name=collection_name,
            model_fingerprint=model_fingerprint,
            eligible_versions=eligible_versions,
            sparse_compatible=sparse_compatible,
        )

    # Should not reach here, but satisfy type checker
    raise RetrievalError(
        ErrorCode.INDEX_UNAVAILABLE,
        "Snapshot capture failed after retries",
    )
