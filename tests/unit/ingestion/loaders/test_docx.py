from pathlib import Path

import docx
import pytest

from nrg_nexus.ingestion.config import IngestionConfig
from nrg_nexus.ingestion.exceptions import IngestionError
from nrg_nexus.ingestion.loaders.docx import DOCXLoader
from nrg_nexus.ingestion.models import SegmentType


def test_extract_docx(documents: Path) -> None:
    path = documents / "minimal.docx"
    assert (
        DOCXLoader().load(path, IngestionConfig()).segments[0].text
        == "Example energy report."
    )


def test_docx_order_and_sections(tmp_path: Path) -> None:
    path = tmp_path / "order.docx"
    document = docx.Document()
    document.add_heading("Generation", level=1)
    document.add_table(rows=1, cols=1).cell(0, 0).text = "10 MWh"
    document.add_paragraph("Third segment")
    document.save(path)
    result = DOCXLoader().load(path, IngestionConfig())
    assert [seg.segment_type for seg in result.segments] == [
        SegmentType.HEADING,
        SegmentType.TABLE_CELL,
        SegmentType.PARAGRAPH,
    ]
    assert [seg.text for seg in result.segments] == [
        "Generation",
        "10 MWh",
        "Third segment",
    ]
    assert all(segment.section_title == "Generation" for segment in result.segments)


def test_bad_docx(tmp_path: Path) -> None:
    path = tmp_path / "broken.docx"
    path.write_bytes(b"not a zip")
    with pytest.raises(IngestionError, match="PARSER_FAILURE"):
        DOCXLoader().load(path, IngestionConfig())
