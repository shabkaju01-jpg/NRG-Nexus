"""Tests for DenseRetriever (mocked ChromaDB)."""
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from nrg_nexus.retrieval.dense import DenseRetriever
from nrg_nexus.retrieval.exceptions import ErrorCode, RetrievalError


def _make_collection_mock(
    ids=None,
    distances=None,
    metadatas=None,
    model_fp="testfp",
):
    collection = MagicMock()
    collection.metadata = {"model_fingerprint": model_fp}
    if ids is None:
        ids = [["gen1:cc-001", "gen1:cc-002"]]
    if distances is None:
        distances = [[0.1, 0.3]]
    if metadatas is None:
        metadatas = [[{}, {}]]
    collection.query.return_value = {
        "ids": ids,
        "distances": distances,
        "metadatas": metadatas,
        "documents": [["", ""]],
    }
    return collection


def _make_client_mock(collection):
    client = MagicMock()
    client.get_collection.return_value = collection
    return client


def _make_retriever(collection, fp="testfp"):
    with patch("nrg_nexus.retrieval.dense.chromadb") as mock_chromadb:
        mock_chromadb.PersistentClient.return_value = _make_client_mock(collection)
        retriever = DenseRetriever(Path("/fake/chroma"), "nrg_nexus_testfp_v1", fp)
    return retriever


def test_query_returns_sorted_by_distance():
    collection = _make_collection_mock(
        ids=[["gen1:cc-002", "gen1:cc-001"]],
        distances=[[0.3, 0.1]],
    )
    retriever = _make_retriever(collection)
    results = retriever.query((0.0,) * 384, 2, None)
    # Should be sorted by ascending distance
    assert results[0][0] == "cc-001"
    assert results[0][1] == 0.1
    assert results[1][0] == "cc-002"
    assert results[1][1] == 0.3


def test_no_mutation_methods_called():
    collection = _make_collection_mock()
    retriever = _make_retriever(collection)
    retriever.query((0.0,) * 384, 2, None)
    collection.upsert.assert_not_called()
    collection.delete.assert_not_called()


def test_dimension_validation():
    collection = _make_collection_mock()
    retriever = _make_retriever(collection)
    with pytest.raises(RetrievalError) as exc_info:
        retriever.query((0.0,) * 100, 2, None)
    assert exc_info.value.code == ErrorCode.INDEX_UNAVAILABLE


def test_child_chunk_id_extraction():
    """Vector IDs like 'gen-id:child-id' should extract 'child-id'."""
    collection = _make_collection_mock(
        ids=[["gen-001:child-with-colon", "gen-001:cc-simple"]],
        distances=[[0.1, 0.2]],
    )
    retriever = _make_retriever(collection)
    results = retriever.query((0.0,) * 384, 2, None)
    assert results[0][0] == "child-with-colon"
    assert results[1][0] == "cc-simple"


def test_fingerprint_mismatch_raises():
    collection = _make_collection_mock(model_fp="wrong-fp")
    with patch("nrg_nexus.retrieval.dense.chromadb") as mock_chromadb:
        mock_chromadb.PersistentClient.return_value = _make_client_mock(collection)
        with pytest.raises(RetrievalError) as exc_info:
            DenseRetriever(Path("/fake/chroma"), "nrg_nexus_testfp_v1", "correct-fp")
    assert exc_info.value.code == ErrorCode.FINGERPRINT_MISMATCH


def test_where_passed_to_query():
    collection = _make_collection_spy() if False else _make_collection_mock()
    retriever = _make_retriever(collection)
    where = {"source_type": {"$eq": "reference"}}
    retriever.query((0.0,) * 384, 2, where)
    call_kwargs = collection.query.call_args[1]
    assert call_kwargs["where"] == where


def test_query_no_where_when_none():
    collection = _make_collection_mock()
    retriever = _make_retriever(collection)
    retriever.query((0.0,) * 384, 2, None)
    call_kwargs = collection.query.call_args[1]
    assert "where" not in call_kwargs


def test_no_chromadb_raises_error():
    """If chromadb is None, retriever raises INDEX_UNAVAILABLE."""
    import nrg_nexus.retrieval.dense as dense_mod
    original = dense_mod._CHROMADB_AVAILABLE
    original_chromadb = dense_mod.chromadb
    try:
        dense_mod._CHROMADB_AVAILABLE = False
        dense_mod.chromadb = None
        with pytest.raises(RetrievalError) as exc_info:
            DenseRetriever(Path("/fake/chroma"), "nrg_nexus_testfp_v1", "fp")
        assert exc_info.value.code == ErrorCode.INDEX_UNAVAILABLE
    finally:
        dense_mod._CHROMADB_AVAILABLE = original
        dense_mod.chromadb = original_chromadb
