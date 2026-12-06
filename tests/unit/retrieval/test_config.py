"""Tests for RetrievalConfig range validation."""
import pytest
from pydantic import ValidationError

from nrg_nexus.retrieval.config import RetrievalConfig


def test_defaults_valid():
    cfg = RetrievalConfig()
    assert cfg.top_k == 10
    assert cfg.rrf_k == 60
    assert cfg.dense_weight == 1.0
    assert cfg.sparse_weight == 1.0
    assert cfg.parent_budget_tokens == 2000


def test_top_k_zero_rejected():
    with pytest.raises(ValidationError):
        RetrievalConfig(top_k=0)


def test_top_k_51_rejected():
    with pytest.raises(ValidationError):
        RetrievalConfig(top_k=51)


def test_top_k_50_accepted():
    cfg = RetrievalConfig(top_k=50)
    assert cfg.top_k == 50


def test_rrf_k_9_rejected():
    with pytest.raises(ValidationError):
        RetrievalConfig(rrf_k=9)


def test_rrf_k_201_rejected():
    with pytest.raises(ValidationError):
        RetrievalConfig(rrf_k=201)


def test_rrf_k_200_accepted():
    cfg = RetrievalConfig(rrf_k=200)
    assert cfg.rrf_k == 200


def test_dense_weight_negative_rejected():
    with pytest.raises(ValidationError):
        RetrievalConfig(dense_weight=-0.1)


def test_dense_weight_above_one_rejected():
    with pytest.raises(ValidationError):
        RetrievalConfig(dense_weight=1.1)


def test_parent_budget_99_rejected():
    with pytest.raises(ValidationError):
        RetrievalConfig(parent_budget_tokens=99)


def test_parent_budget_4001_rejected():
    with pytest.raises(ValidationError):
        RetrievalConfig(parent_budget_tokens=4001)


def test_extra_fields_forbidden():
    with pytest.raises(ValidationError):
        RetrievalConfig(unknown_field="x")  # type: ignore[call-arg]


def test_frozen():
    cfg = RetrievalConfig()
    with pytest.raises(ValidationError):
        cfg.top_k = 5  # type: ignore[misc]
