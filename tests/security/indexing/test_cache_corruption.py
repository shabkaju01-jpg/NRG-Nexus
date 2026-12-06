import math
import sqlite3

import pytest

from nrg_nexus.indexing.embeddings.cache import CacheRepository
from nrg_nexus.indexing.embeddings.validation import validate_embedding
from nrg_nexus.indexing.exceptions import ErrorCode, IndexingError


@pytest.mark.parametrize(
    "values",
    [
        (1.0,),
        (0.0,) * 384,
        (math.nan,) + (0.0,) * 383,
        (math.inf,) + (0.0,) * 383,
        (2.0,) + (0.0,) * 383,
    ],
)
def test_invalid_vectors_are_rejected(values):
    with pytest.raises(IndexingError, match=ErrorCode.INVALID_EMBEDDING):
        validate_embedding(values)


def test_cache_validation(tmp_path):
    cache = CacheRepository(tmp_path / "cache.db")
    vector = (1.0,) + (0.0,) * 383
    assert cache.get("input", "original") is None
    cache.put("input", "original", vector)
    assert cache.get("input", "original") == vector
    assert cache.get("input", "updated") is None
    assert cache.get("different", "original") is None
    assert cache.count() == 1
    with sqlite3.connect(cache.path) as connection:
        connection.execute("UPDATE embedding_cache SET vector_sha256='corrupt'")
    assert cache.get("input", "original") is None
    assert cache.cleanup("updated") == 1
    assert cache.count() == 0
