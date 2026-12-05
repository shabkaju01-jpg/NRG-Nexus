from pathlib import Path

import pytest

from nrg_nexus.ingestion.config import IngestionConfig
from nrg_nexus.ingestion.exceptions import IngestionError
from nrg_nexus.ingestion.validators import FileValidator


def test_file_validator(tmp_path: Path) -> None:
    validator = FileValidator(IngestionConfig())
    path = tmp_path / "sample.txt"
    with pytest.raises(IngestionError, match="FILE_NOT_FOUND"):
        validator.validate(path, [tmp_path])
    path.touch()
    with pytest.raises(IngestionError, match="INVALID_FILE_SIGNATURE"):
        validator.validate(path, [tmp_path])
    path.write_bytes(b"valid")
    validator.validate(path, [tmp_path])
