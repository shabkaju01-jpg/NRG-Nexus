import logging
from pathlib import Path

import pytest
from tests.conftest import create_entry

from nrg_nexus.indexing.config import (
    MODEL_LIMIT,
    EmbeddingConfig,
    IndexingConfig,
    RegistryConfig,
)
from nrg_nexus.indexing.embeddings.sentence_transformer import (
    SentenceTransformerProvider,
)
from nrg_nexus.indexing.embeddings.validation import validate_embedding
from nrg_nexus.indexing.exceptions import ErrorCode, IndexingError
from nrg_nexus.indexing.service import IndexingService


@pytest.mark.model
def test_build_chunks_with_snapshot_tokenizer(tmp_path, service, caplog, monkeypatch):
    config = IndexingConfig(
        registry=RegistryConfig(
            path=Path("index.sqlite"),
            ingestion_path=Path("db.sqlite"),
            processed_root=Path("artifacts"),
        )
    )
    provider = SentenceTransformerProvider(config.embedding)
    monkeypatch.setattr(provider.model.tokenizer, "deprecation_warnings", {})
    monkeypatch.setattr(logging.getLogger("transformers"), "propagate", True)
    text = "Electricity generation reached 123 MWh. " * 65
    entry = create_entry(tmp_path, "report.txt", "REPORT", text.encode())
    assert service.ingest_batch([entry], tmp_path).processed_count == 1

    report = IndexingService(tmp_path, config, provider).index()

    assert report.outcomes[0].status == "indexed"
    assert report.child_chunks > 1
    assert "Token indices sequence length" not in caplog.text

    snapshot = provider.chunk_tokenizer
    model = provider.tokenizer
    assert snapshot.count(text) > MODEL_LIMIT
    for sample in (text, text[:250], "Énergie — 12.5\u00a0MWh\nWind & solar"):
        assert snapshot.count(sample) == model.count(sample)
        assert snapshot.offsets(sample) == model.offsets(sample)


@pytest.mark.model
def test_pinned_model_offline():
    provider = SentenceTransformerProvider(EmbeddingConfig())
    text = "electricity generation"
    assert provider.tokenizer.count(text) == len(provider.tokenizer.offsets(text)) + 2
    assert provider.model.max_seq_length == MODEL_LIMIT
    first, second = provider.embed([text, text])
    assert validate_embedding(first) == pytest.approx(second, abs=1e-6)
    assert len(first) == 384
    assert len(provider.fingerprint) == 16
    with pytest.raises(IndexingError, match=ErrorCode.RESOURCE_LIMIT_EXCEEDED):
        provider.embed(["energy " * MODEL_LIMIT])
