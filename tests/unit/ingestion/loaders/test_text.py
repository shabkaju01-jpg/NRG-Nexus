from pathlib import Path

import pytest

from nrg_nexus.ingestion.config import IngestionConfig
from nrg_nexus.ingestion.exceptions import IngestionError
from nrg_nexus.ingestion.loaders.text import TXTLoader


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_utf8(tmp_path: Path, encoding: str) -> None:
    path = tmp_path / "report.txt"
    path.write_text("Café", encoding=encoding)
    segments = TXTLoader().load(path, IngestionConfig()).segments
    assert len(segments) == 1
    assert segments[0].text == "Café"


def test_invalid_utf8(tmp_path: Path) -> None:
    path = tmp_path / "invalid.txt"
    path.write_bytes(b"\xff\xfe")
    with pytest.raises(IngestionError, match="INVALID_ENCODING"):
        TXTLoader().load(path, IngestionConfig())
