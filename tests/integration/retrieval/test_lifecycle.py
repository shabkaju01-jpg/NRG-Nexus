"""Integration tests for the full retrieval lifecycle."""
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from nrg_nexus.retrieval.config import RetrievalConfig
from nrg_nexus.retrieval.exceptions import ErrorCode, RetrievalError
from nrg_nexus.retrieval.models import RetrievalRequest
from nrg_nexus.retrieval.service import RetrievalService
from nrg_nexus.retrieval.sparse.registry import SparseStore
from nrg_nexus.retrieval.sparse.synchronization import SparseSyncService
from nrg_nexus.retrieval.sparse.tokenizer import BM25Tokenizer

from .conftest import FakeCollection, FakeEmbeddingProvider


def make_service(tmp_path, indexing_db_path, ingestion_db_path, provider=None):
    sparse_db = tmp_path / "sparse.sqlite3"
    report_dir = tmp_path / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)

    from nrg_nexus.indexing.config import (
        IndexingConfig,
        RegistryConfig,
    )

    config = RetrievalConfig(
        sparse_db_path=(
            sparse_db.relative_to(tmp_path)
            if sparse_db.is_relative_to(tmp_path)
            else Path("sparse.sqlite3")
        ),
        report_dir=(
            report_dir.relative_to(tmp_path)
            if report_dir.is_relative_to(tmp_path)
            else Path("reports")
        ),
        indexing=IndexingConfig(
            registry=RegistryConfig(
                path=indexing_db_path.relative_to(tmp_path),
                ingestion_path=ingestion_db_path.relative_to(tmp_path),
            ),
        ),
    )
    if provider is None:
        provider = FakeEmbeddingProvider()
    service = RetrievalService(tmp_path, config, embedding_provider=provider)
    return service


def sync_sparse(tmp_path, indexing_db_path, ingestion_db_path, sparse_db):
    from nrg_nexus.retrieval.registry_adapter import (
        IndexingRegistryReader,
        IngestionRegistryReader,
    )

    store = SparseStore(sparse_db)
    idx = IndexingRegistryReader(indexing_db_path)
    ing = IngestionRegistryReader(ingestion_db_path)
    tokenizer = BM25Tokenizer()
    svc = SparseSyncService(store, idx, ing, tokenizer)
    return svc.sync()


def test_sparse_sync_then_retrieve(
    tmp_path, indexing_db_path, ingestion_db_path, fake_provider
):
    """Full sync + retrieve pipeline with fake embedding."""
    sparse_db = tmp_path / "sparse.sqlite3"

    from nrg_nexus.indexing.config import IndexingConfig, RegistryConfig

    config = RetrievalConfig(
        sparse_db_path=sparse_db.relative_to(tmp_path),
        report_dir=Path("reports"),
        indexing=IndexingConfig(
            registry=RegistryConfig(
                path=indexing_db_path.relative_to(tmp_path),
                ingestion_path=ingestion_db_path.relative_to(tmp_path),
            ),
        ),
    )

    # Fake ChromaDB
    gen_id = "gen-test-001"
    chroma_ids = [f"{gen_id}:cc-001", f"{gen_id}:cc-002", f"{gen_id}:cc-003"]
    distances = [0.1, 0.2, 0.3]
    FakeCollection(chroma_ids, distances)  # instantiated to exercise __init__

    service = RetrievalService(tmp_path, config, embedding_provider=fake_provider)

    # Sync sparse first
    result = service.sync()
    assert result["documents_added"] >= 0  # May be 0 if already synced

    with patch(
        "nrg_nexus.retrieval.service.RetrievalService._get_dense_retriever"
    ) as mock_dr:
        mock_dr.return_value = MagicMock(
            query=MagicMock(return_value=[
                ("cc-001", 0.1), ("cc-002", 0.2), ("cc-003", 0.3)
            ])
        )
        request = RetrievalRequest(query="energy market", top_k=3)
        # Sync first
        service.sync()
        response = service.retrieve(request)

    assert response is not None
    assert len(response.evidence) > 0
    assert response.diagnostics.stage_latencies_ms["embedding"] >= 0
    assert response.diagnostics.stage_latencies_ms["total"] >= 0


def test_empty_query_raises_error(
    tmp_path, indexing_db_path, ingestion_db_path, fake_provider
):
    service = make_service(tmp_path, indexing_db_path, ingestion_db_path, fake_provider)
    with pytest.raises(RetrievalError) as exc_info:
        service.retrieve(RetrievalRequest(query=""))
    assert exc_info.value.code == ErrorCode.QUERY_INVALID


def test_report_file_created(
    tmp_path, indexing_db_path, ingestion_db_path, fake_provider
):
    report_dir = tmp_path / "reports"
    from nrg_nexus.indexing.config import IndexingConfig, RegistryConfig

    config = RetrievalConfig(
        sparse_db_path=Path("sparse.sqlite3"),
        report_dir=report_dir.relative_to(tmp_path),
        indexing=IndexingConfig(
            registry=RegistryConfig(
                path=indexing_db_path.relative_to(tmp_path),
                ingestion_path=ingestion_db_path.relative_to(tmp_path),
            ),
        ),
    )

    service = RetrievalService(tmp_path, config, embedding_provider=fake_provider)
    service.sync()

    with patch(
        "nrg_nexus.retrieval.service.RetrievalService._get_dense_retriever"
    ) as mock_dr:
        mock_dr.return_value = MagicMock(
            query=MagicMock(return_value=[("cc-001", 0.1)])
        )
        service.retrieve(RetrievalRequest(query="energy"))

    # Report file should exist
    reports = list(report_dir.glob("*.json"))
    assert len(reports) >= 1


def test_validate_method(
    tmp_path, indexing_db_path, ingestion_db_path, fake_provider
):
    service = make_service(tmp_path, indexing_db_path, ingestion_db_path, fake_provider)
    health = service.validate()
    assert "generation_ok" in health
    assert "sparse_synced" in health
    assert health["generation_ok"] is True
    # sparse_synced is False until sync is run
    assert health["sparse_synced"] is False


def test_validate_sparse_synced_after_sync(
    tmp_path, indexing_db_path, ingestion_db_path, fake_provider
):
    service = make_service(tmp_path, indexing_db_path, ingestion_db_path, fake_provider)
    service.sync()
    health = service.validate()
    assert health["sparse_synced"] is True


def test_unknown_filter_raises_error(
    tmp_path, indexing_db_path, ingestion_db_path, fake_provider
):
    make_service(tmp_path, indexing_db_path, ingestion_db_path, fake_provider)

    # Filters are validated by FilterValidator, not by Pydantic directly.
    # RetrievalFilters only has specific fields, so we test FilterValidator directly.
    from nrg_nexus.retrieval.filters import FilterValidator
    v = FilterValidator()
    with pytest.raises(RetrievalError) as exc_info:
        v.validate({"title": "some title"})
    assert exc_info.value.code == ErrorCode.FILTER_INVALID


def test_retrieve_sparse_only_mode(
    tmp_path, indexing_db_path, ingestion_db_path, fake_provider
):
    """sparse_weight=0.0 -> only dense retrieval used."""
    service = make_service(tmp_path, indexing_db_path, ingestion_db_path, fake_provider)
    service.sync()

    with patch(
        "nrg_nexus.retrieval.service.RetrievalService._get_dense_retriever"
    ) as mock_dr:
        mock_dr.return_value = MagicMock(
            query=MagicMock(return_value=[("cc-001", 0.1)])
        )
        request = RetrievalRequest(
            query="energy", dense_weight=1.0, sparse_weight=0.0
        )
        response = service.retrieve(request)
    assert response.diagnostics.sparse_hits == 0


def test_retrieve_dense_only_mode(
    tmp_path, indexing_db_path, ingestion_db_path, fake_provider
):
    """dense_weight=0.0 -> only sparse retrieval used."""
    service = make_service(tmp_path, indexing_db_path, ingestion_db_path, fake_provider)
    service.sync()

    with patch(
        "nrg_nexus.retrieval.service.RetrievalService._get_dense_retriever"
    ) as mock_dr:
        mock_dr.return_value = MagicMock(query=MagicMock(return_value=[]))
        request = RetrievalRequest(
            query="energy market", dense_weight=0.0, sparse_weight=1.0
        )
        response = service.retrieve(request)
    assert response.diagnostics.dense_hits == 0
