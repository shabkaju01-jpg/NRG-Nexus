"""Snapshot resolution helper - locates the Phase 03 model snapshot."""
from pathlib import Path

from nrg_nexus.indexing.config import EmbeddingConfig
from nrg_nexus.indexing.embeddings.sentence_transformer import model_snapshot


def resolve_snapshot(config: EmbeddingConfig) -> Path:
    """Return the local snapshot path for the pinned all-MiniLM-L6-v2 model."""
    return model_snapshot(config)
