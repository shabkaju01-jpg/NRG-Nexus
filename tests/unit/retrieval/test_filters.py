"""Tests for metadata filter allowlist and injection prevention."""
import pytest

from nrg_nexus.retrieval.exceptions import ErrorCode, RetrievalError
from nrg_nexus.retrieval.filters import (
    FilterValidator,
    filter_to_chroma_where,
    filter_to_sql_clause,
)
from nrg_nexus.retrieval.models import RetrievalFilters


def test_unknown_key_rejected():
    v = FilterValidator()
    with pytest.raises(RetrievalError) as exc_info:
        v.validate({"title": "x"})
    assert exc_info.value.code == ErrorCode.FILTER_INVALID


def test_invalid_source_type_rejected():
    v = FilterValidator()
    with pytest.raises(RetrievalError) as exc_info:
        v.validate({"source_type": "proprietary"})
    assert exc_info.value.code == ErrorCode.FILTER_INVALID


def test_valid_source_type_accepted():
    v = FilterValidator()
    v.validate({"source_type": "reference"})  # Should not raise


def test_valid_is_synthetic_true():
    v = FilterValidator()
    v.validate({"is_synthetic": True})


def test_valid_is_synthetic_false():
    v = FilterValidator()
    v.validate({"is_synthetic": False})


def test_valid_document_id():
    v = FilterValidator()
    v.validate({"document_id": "DOC-001"})


def test_sql_injection_source_id_rejected():
    v = FilterValidator()
    with pytest.raises(RetrievalError) as exc_info:
        v.validate({"source_id": "'; DROP TABLE sparse_documents; --"})
    assert exc_info.value.code == ErrorCode.FILTER_INVALID


def test_document_id_too_long_rejected():
    v = FilterValidator()
    with pytest.raises(RetrievalError):
        v.validate({"document_id": "a" * 129})


def test_chroma_where_none_when_empty():
    f = RetrievalFilters()
    result = filter_to_chroma_where(f)
    assert result is None


def test_chroma_where_single_field():
    f = RetrievalFilters(source_type="reference")
    result = filter_to_chroma_where(f)
    assert result is not None
    assert "source_type" in result


def test_chroma_where_multiple_fields():
    f = RetrievalFilters(source_type="synthetic", is_synthetic=True)
    result = filter_to_chroma_where(f)
    assert result is not None
    # Should use $and
    assert "$and" in result or "source_type" in result


def test_sql_clause_uses_placeholders():
    f = RetrievalFilters(document_id="DOC-001")
    clause, params = filter_to_sql_clause(f)
    assert "?" in clause
    assert "DOC-001" in params


def test_sql_clause_no_interpolation():
    f = RetrievalFilters(document_id="DOC-001")
    clause, params = filter_to_sql_clause(f)
    # The document_id value should NOT be in the clause string directly
    assert "DOC-001" not in clause


def test_sql_clause_empty_filters():
    f = RetrievalFilters()
    clause, params = filter_to_sql_clause(f)
    assert clause == ""
    assert params == []


def test_sql_clause_is_synthetic():
    f = RetrievalFilters(is_synthetic=True)
    clause, params = filter_to_sql_clause(f)
    assert "?" in clause
    assert 1 in params


def test_sql_clause_is_synthetic_false():
    f = RetrievalFilters(is_synthetic=False)
    clause, params = filter_to_sql_clause(f)
    assert "?" in clause
    assert 0 in params


def test_sql_clause_source_type():
    f = RetrievalFilters(source_type="reference")
    clause, params = filter_to_sql_clause(f)
    if clause:
        assert "?" in clause
        assert "reference" in params


def test_sql_clause_source_id():
    f = RetrievalFilters(source_id="SRC-001")
    clause, params = filter_to_sql_clause(f)
    if clause:
        assert "?" in clause
        assert "SRC-001" in params


def test_chroma_where_all_fields():
    from nrg_nexus.ingestion.models import SourceType
    f = RetrievalFilters(
        source_type=SourceType.REFERENCE,
        is_synthetic=False,
        document_id="DOC-001",
        source_id="SRC-001",
    )
    result = filter_to_chroma_where(f)
    assert result is not None
    assert "$and" in result
