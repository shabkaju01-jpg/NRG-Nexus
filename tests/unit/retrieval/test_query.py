"""Tests for query validation and normalization."""
import pytest

from nrg_nexus.retrieval.exceptions import ErrorCode, RetrievalError
from nrg_nexus.retrieval.query import QueryNormalizer, QueryValidator


def test_empty_string_rejected():
    v = QueryValidator()
    with pytest.raises(RetrievalError) as exc_info:
        v.validate("")
    assert exc_info.value.code == ErrorCode.QUERY_INVALID


def test_whitespace_only_rejected():
    v = QueryValidator()
    with pytest.raises(RetrievalError) as exc_info:
        v.validate("   ")
    assert exc_info.value.code == ErrorCode.QUERY_INVALID


def test_513_codepoint_rejected():
    v = QueryValidator()
    query = "x" * 513
    with pytest.raises(RetrievalError) as exc_info:
        v.validate(query)
    assert exc_info.value.code == ErrorCode.QUERY_INVALID


def test_512_codepoints_accepted():
    v = QueryValidator()
    query = "x" * 512
    result = v.validate(query)
    assert len(result) == 512


def test_one_char_accepted():
    v = QueryValidator()
    result = v.validate("a")
    assert result == "a"


def test_stripped_whitespace():
    v = QueryValidator()
    result = v.validate("  hello world  ")
    assert result == "hello world"


def test_512_after_strip_accepted():
    v = QueryValidator()
    query = " " + "x" * 512 + " "
    result = v.validate(query)
    assert len(result) == 512


def test_513_after_strip_rejected():
    v = QueryValidator()
    query = " " + "x" * 513 + " "
    with pytest.raises(RetrievalError):
        v.validate(query)


def test_normalization_lowercase():
    n = QueryNormalizer()
    assert n.normalize("HELLO WORLD") == "hello world"


def test_normalization_collapse_whitespace():
    n = QueryNormalizer()
    assert n.normalize("hello   world") == "hello world"


def test_normalization_mixed():
    n = QueryNormalizer()
    assert n.normalize("  ENERGY   Market  ") == "energy market"


def test_normalization_tabs():
    n = QueryNormalizer()
    assert n.normalize("foo\t\tbar") == "foo bar"
