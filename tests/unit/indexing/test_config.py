import pytest
from pydantic import ValidationError

from nrg_nexus.indexing.config import ChunkingConfig, EmbeddingConfig, IndexingConfig


@pytest.mark.parametrize(
    "options",
    [
        {"child_target_tokens": 179},
        {"child_target_tokens": 221},
        {"child_overlap_tokens": 29},
        {"child_overlap_tokens": 41},
        {"parent_max_tokens": 600},
    ],
)
def test_chunking_budget(options):
    with pytest.raises(ValidationError):
        ChunkingConfig.model_validate(options)


def test_model_restrictions():
    for options in (
        {"device": "cuda"},
        {"model_name": "unknown"},
        {"trust_remote_code": True},
        {"local_files_only": False},
    ):
        with pytest.raises(ValidationError):
            EmbeddingConfig.model_validate(options)


def test_config_fingerprint_changes_with_chunking():
    assert (
        IndexingConfig().fingerprint
        != IndexingConfig(chunking=ChunkingConfig(child_target_tokens=180)).fingerprint
    )
