"""Security tests for filter injection prevention."""
import pytest

from nrg_nexus.retrieval.exceptions import ErrorCode, RetrievalError
from nrg_nexus.retrieval.filters import FilterValidator


def test_unknown_key_rejected_before_db():
    """Unknown filter key raises ERR-RET-005 without touching any DB."""
    v = FilterValidator()
    with pytest.raises(RetrievalError) as exc_info:
        v.validate({"table": "x"})
    assert exc_info.value.code == ErrorCode.FILTER_INVALID


def test_sql_injection_source_id_rejected():
    """SQL injection attempt via source_id raises ERR-RET-005."""
    v = FilterValidator()
    with pytest.raises(RetrievalError) as exc_info:
        v.validate({"source_id": "'; DROP TABLE sparse_documents; --"})
    assert exc_info.value.code == ErrorCode.FILTER_INVALID


def test_sql_injection_document_id_rejected():
    """SQL injection attempt via document_id raises ERR-RET-005."""
    v = FilterValidator()
    with pytest.raises(RetrievalError) as exc_info:
        v.validate({"document_id": "1 OR 1=1"})
    assert exc_info.value.code == ErrorCode.FILTER_INVALID


def test_invalid_source_type_rejected():
    v = FilterValidator()
    with pytest.raises(RetrievalError) as exc_info:
        v.validate({"source_type": "proprietary"})
    assert exc_info.value.code == ErrorCode.FILTER_INVALID


def test_xss_attempt_rejected():
    """XSS-like payload in source_id rejected."""
    v = FilterValidator()
    with pytest.raises(RetrievalError):
        v.validate({"source_id": "<script>alert(1)</script>"})


def test_path_traversal_rejected():
    """Path traversal in document_id rejected."""
    v = FilterValidator()
    with pytest.raises(RetrievalError):
        v.validate({"document_id": "../../etc/passwd"})


def test_oversized_query_does_not_break_filter_check():
    """Oversized source_id (>128 chars) rejected by pattern check."""
    v = FilterValidator()
    with pytest.raises(RetrievalError):
        v.validate({"source_id": "a" * 200})


def test_multiple_unknown_keys_rejected():
    v = FilterValidator()
    with pytest.raises(RetrievalError) as exc_info:
        v.validate({"title": "x", "unknown": "y"})
    assert exc_info.value.code == ErrorCode.FILTER_INVALID
