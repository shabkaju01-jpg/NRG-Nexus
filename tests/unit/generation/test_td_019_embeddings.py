"""TD-019 unit tests for SentenceTransformerProvider.embed().

Verifies truncation=False behavior and pre-embed token count assertion.
Tests do not require a live model (SentenceTransformerProvider is patched
to avoid loading the sentence-transformers model).

The fix (TD-019): embed() calls self.tokenizer.count(item) which uses
ModelTokenizer internally with truncation=False. If the token count exceeds
MODEL_LIMIT, an IndexingError is raised before encode() is called.
"""
from __future__ import annotations

from unittest.mock import MagicMock, PropertyMock, patch

import pytest

from nrg_nexus.indexing.config import MODEL_LIMIT
from nrg_nexus.indexing.exceptions import ErrorCode, IndexingError


class _FakeModelTokenizer:
    """Fake ModelTokenizer that returns a fixed token count."""
    def __init__(self, token_count: int) -> None:
        self._token_count = token_count

    def count(self, text: str) -> int:
        return self._token_count


def _make_provider(tokenizer_count: int):
    """Build a SentenceTransformerProvider with mocked tokenizer and model."""
    from nrg_nexus.indexing.config import EmbeddingConfig
    from nrg_nexus.indexing.embeddings.sentence_transformer import (
        SentenceTransformerProvider,
    )

    provider = object.__new__(SentenceTransformerProvider)
    provider.config = EmbeddingConfig()

    # Mock the 'tokenizer' cached property to return our FakeModelTokenizer
    fake_tokenizer = _FakeModelTokenizer(tokenizer_count)
    type(provider).tokenizer = PropertyMock(return_value=fake_tokenizer)

    # Mock the 'model' cached property for the encode call
    model_mock = MagicMock()
    model_mock.encode.return_value = [[0.1] * 384]
    type(provider).model = PropertyMock(return_value=model_mock)

    return provider


def test_td019_256_tokens_passes():
    """Input with exactly MODEL_LIMIT (256) tokens does not raise.

    TD-019 fix: check is token_count > MODEL_LIMIT, so 256 == 256 is OK.
    """
    provider = _make_provider(MODEL_LIMIT)  # exactly 256 tokens

    with patch("nrg_nexus.indexing.embeddings.sentence_transformer.validate_embedding",
               return_value=tuple([0.1] * 384)):
        with patch("torch.inference_mode"):
            # Should not raise
            try:
                provider.embed(["test text"])
            except IndexingError as e:
                if e.code == ErrorCode.RESOURCE_LIMIT_EXCEEDED:
                    pytest.fail(
                        f"Should not raise for {MODEL_LIMIT} tokens"
                        " (at limit, not over)"
                    )


def test_td019_over_limit_raises():
    """Input with MODEL_LIMIT + 1 tokens raises IndexingError(RESOURCE_LIMIT_EXCEEDED).

    TD-019 fix: assertion fires before encode() is called.
    """
    provider = _make_provider(MODEL_LIMIT + 1)  # 257 tokens — over limit

    with pytest.raises(IndexingError) as exc_info:
        provider.embed(["test text"])

    assert exc_info.value.code == ErrorCode.RESOURCE_LIMIT_EXCEEDED


def test_td019_unicode_boundary():
    """Unicode text within limit does not raise.

    The tokenizer count is what matters, not character count.
    """
    provider = _make_provider(5)  # 5 tokens — well within limit

    with patch("nrg_nexus.indexing.embeddings.sentence_transformer.validate_embedding",
               return_value=tuple([0.1] * 384)):
        with patch("torch.inference_mode"):
            unicode_text = "café résumé"
            try:
                provider.embed([unicode_text])
            except IndexingError as e:
                if e.code == ErrorCode.RESOURCE_LIMIT_EXCEEDED:
                    pytest.fail("Unicode text within limit should not raise")


def test_td019_empty_inputs_returns_empty():
    """Empty input list returns empty list (no tokenizer check needed)."""
    provider = _make_provider(0)

    with patch("torch.inference_mode"):
        result = provider.embed([])

    assert result == []


def test_td019_truncation_false_documented():
    """ModelTokenizer.count uses truncation=False (verify via source inspection)."""
    import inspect

    from nrg_nexus.indexing.embeddings.sentence_transformer import ModelTokenizer
    source = inspect.getsource(ModelTokenizer.count)
    assert "truncation=False" in source
