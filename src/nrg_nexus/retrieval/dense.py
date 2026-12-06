"""Read-only ChromaDB dense retrieval adapter."""
from pathlib import Path

try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    _CHROMADB_AVAILABLE = True
except ImportError:
    chromadb = None  # type: ignore[assignment]
    ChromaSettings = None  # type: ignore[assignment,misc]
    _CHROMADB_AVAILABLE = False

from .exceptions import ErrorCode, RetrievalError


class DenseRetriever:
    """Query the active ChromaDB collection; never mutates."""

    def __init__(
        self,
        chroma_path: Path,
        collection_name: str,
        expected_fingerprint: str,
    ) -> None:
        self._chroma_path = chroma_path
        self._collection_name = collection_name
        self._expected_fingerprint = expected_fingerprint
        self._collection = self._open_collection()

    def _open_collection(self):  # type: ignore[no-untyped-def]
        if not _CHROMADB_AVAILABLE or chromadb is None:
            raise RetrievalError(
                ErrorCode.INDEX_UNAVAILABLE,
                "chromadb package not available",
            )
        try:
            client = chromadb.PersistentClient(
                path=str(self._chroma_path),
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            collection = client.get_collection(
                name=self._collection_name,
                embedding_function=None,  # type: ignore[arg-type]
            )
        except Exception as exc:
            raise RetrievalError(
                ErrorCode.INDEX_UNAVAILABLE,
                f"Cannot open collection {self._collection_name!r}: {exc}",
            ) from exc

        # Verify model fingerprint stored in collection metadata
        meta = collection.metadata or {}
        stored_fp = meta.get("model_fingerprint")
        if stored_fp and stored_fp != self._expected_fingerprint:
            raise RetrievalError(
                ErrorCode.FINGERPRINT_MISMATCH,
                f"Collection fingerprint {stored_fp!r} !="
                f" expected {self._expected_fingerprint!r}",
            )
        return collection

    def query(
        self,
        query_embedding: tuple[float, ...],
        n_results: int,
        where: dict | None = None,
    ) -> list[tuple[str, float]]:
        """Return (child_chunk_id, cosine_distance) ordered by ascending distance."""
        if len(query_embedding) != 384:
            raise RetrievalError(
                ErrorCode.INDEX_UNAVAILABLE,
                f"Query embedding has {len(query_embedding)} dims, expected 384",
            )
        try:
            kwargs: dict = {
                "query_embeddings": [list(query_embedding)],
                "n_results": n_results,
                "include": ["metadatas", "documents", "distances"],
            }
            if where is not None:
                kwargs["where"] = where
            results = self._collection.query(**kwargs)
        except Exception as exc:
            raise RetrievalError(
                ErrorCode.INDEX_UNAVAILABLE, f"ChromaDB query failed: {exc}"
            ) from exc

        ids = results["ids"][0] if results["ids"] else []
        distances = results["distances"][0] if results["distances"] else []

        candidates: list[tuple[str, float]] = []
        for vector_id, dist in zip(ids, distances):
            # vector_id format: "{generation_id}:{child_chunk_id}"
            child_chunk_id = (
                vector_id.split(":", 1)[1] if ":" in vector_id else vector_id
            )
            candidates.append((child_chunk_id, float(dist)))

        # Sort by ascending distance (should already be sorted by ChromaDB)
        candidates.sort(key=lambda x: x[1])
        return candidates
