import pytest
from pydantic import ValidationError

from nrg_nexus.ingestion.config import IngestionConfig


def test_defaults_and_config_fingerprint() -> None:
    config = IngestionConfig()
    assert config.max_file_size_mb == 25
    assert config.max_pdf_pages == 500
    assert config.max_docx_uncompressed_mb == 100
    assert config.max_extracted_characters == 2_000_000
    assert len(config.config_fingerprint()) == 8
    assert config.config_fingerprint() == IngestionConfig().config_fingerprint()
    assert (
        config.config_fingerprint()
        != IngestionConfig(max_pdf_pages=1).config_fingerprint()
    )


@pytest.mark.parametrize(
    "invalid",
    [
        {"max_pdf_pages": 0},
        {"max_workers": 2},
        {"allow_remote_sources": True},
        {"max_docx_uncompressed_mb": -1},
        {"allowed_extensions": [".exe"]},
    ],
)
def test_invalid_config(invalid: dict) -> None:
    with pytest.raises(ValidationError):
        IngestionConfig.model_validate(invalid)
