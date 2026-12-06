"""Actual-model smoke tests (marked actual_model; skipped unless ACTUAL_MODEL_TESTS=1)."""  # noqa: E501
import os

import pytest

pytestmark = pytest.mark.actual_model


@pytest.fixture(autouse=True)
def skip_unless_actual_model():
    if not os.environ.get("ACTUAL_MODEL_TESTS"):
        pytest.skip("Set ACTUAL_MODEL_TESTS=1 to run actual-model tests")


def test_embed_dimension():
    from nrg_nexus.indexing.config import EmbeddingConfig
    from nrg_nexus.indexing.embeddings.sentence_transformer import (
        SentenceTransformerProvider,
    )

    provider = SentenceTransformerProvider(EmbeddingConfig())
    result = provider.embed(["energy market solar power"])
    assert len(result) == 1
    assert len(result[0]) == 384


def test_embed_l2_normalized():
    import math

    from nrg_nexus.indexing.config import EmbeddingConfig
    from nrg_nexus.indexing.embeddings.sentence_transformer import (
        SentenceTransformerProvider,
    )

    provider = SentenceTransformerProvider(EmbeddingConfig())
    result = provider.embed(["test query"])
    vec = result[0]
    norm = math.hypot(*vec)
    assert abs(norm - 1.0) < 0.001


def test_model_fingerprint_matches_active_generation():
    from pathlib import Path

    from nrg_nexus.indexing.config import EmbeddingConfig
    from nrg_nexus.indexing.embeddings.sentence_transformer import (
        SentenceTransformerProvider,
    )
    from nrg_nexus.retrieval.registry_adapter import IndexingRegistryReader

    provider = SentenceTransformerProvider(EmbeddingConfig())
    provider_fp = provider.fingerprint

    repo_root = Path("J:/Android/GenAI/ShabKaju/NRG-Nexus")
    indexing_db = repo_root / "data/databases/indexing.sqlite3"
    if not indexing_db.exists():
        pytest.skip("Indexing database not found")

    reader = IndexingRegistryReader(indexing_db)
    gen = reader.get_active_generation()
    if gen is None:
        pytest.skip("No active generation found")

    assert provider_fp == gen["model_fingerprint"]
