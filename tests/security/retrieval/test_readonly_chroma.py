"""Security tests: ChromaDB collection must never be mutated."""
from pathlib import Path
from unittest.mock import MagicMock, patch

from nrg_nexus.retrieval.dense import DenseRetriever


def _make_collection_spy():
    collection = MagicMock()
    collection.metadata = {"model_fingerprint": "testfp"}
    collection.query.return_value = {
        "ids": [["gen1:cc-001"]],
        "distances": [[0.1]],
        "metadatas": [[{}]],
        "documents": [[""]],
    }
    return collection


def _make_retriever(collection):
    client = MagicMock()
    client.get_collection.return_value = collection
    with patch("nrg_nexus.retrieval.dense.chromadb") as mock_chromadb:
        mock_chromadb.PersistentClient.return_value = client
        retriever = DenseRetriever(Path("/fake"), "test_collection", "testfp")
    return retriever


def test_upsert_never_called():
    collection = _make_collection_spy()
    retriever = _make_retriever(collection)
    retriever.query((0.0,) * 384, 5, None)
    collection.upsert.assert_not_called()


def test_delete_never_called():
    collection = _make_collection_spy()
    retriever = _make_retriever(collection)
    retriever.query((0.0,) * 384, 5, None)
    collection.delete.assert_not_called()


def test_get_or_create_collection_never_called():
    collection = _make_collection_spy()
    client = MagicMock()
    client.get_collection.return_value = collection
    with patch("nrg_nexus.retrieval.dense.chromadb") as mock_chromadb:
        mock_chromadb.PersistentClient.return_value = client
        DenseRetriever(Path("/fake"), "test_collection", "testfp")
    # get_or_create_collection should never be called
    client.get_or_create_collection.assert_not_called()


def test_create_collection_never_called():
    client = MagicMock()
    collection = _make_collection_spy()
    client.get_collection.return_value = collection
    with patch("nrg_nexus.retrieval.dense.chromadb") as mock_chromadb:
        mock_chromadb.PersistentClient.return_value = client
        DenseRetriever(Path("/fake"), "test_collection", "testfp")
    client.create_collection.assert_not_called()


def test_only_query_called_on_collection():
    """Only collection.query and collection.metadata access allowed."""
    collection = _make_collection_spy()
    retriever = _make_retriever(collection)
    retriever.query((0.0,) * 384, 5, None)
    # Verify query was called exactly once
    collection.query.assert_called_once()
    # Mutation methods not called
    collection.upsert.assert_not_called()
    collection.delete.assert_not_called()
    collection.update.assert_not_called()
    collection.modify.assert_not_called()
