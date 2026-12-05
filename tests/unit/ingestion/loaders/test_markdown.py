from pathlib import Path

from nrg_nexus.ingestion.config import IngestionConfig
from nrg_nexus.ingestion.loaders.markdown import MarkdownLoader
from nrg_nexus.ingestion.models import SegmentType


def test_markdown_sections(documents: Path) -> None:
    path = documents / "minimal.md"
    result = MarkdownLoader().load(path, IngestionConfig())
    assert [seg.segment_type for seg in result.segments] == [
        SegmentType.HEADING,
        SegmentType.PARAGRAPH,
    ]
    assert result.segments[1].section_title == "Energy"


def test_markdown_removes_tags(tmp_path: Path) -> None:
    path = tmp_path / "tagged.md"
    path.write_text(
        "<b>Report</b>\n\n## Heading\n\nExample <!-- comment -->data", encoding="utf-8"
    )
    result = MarkdownLoader().load(path, IngestionConfig())
    assert [segment.text for segment in result.segments] == [
        "Report",
        "Heading",
        "Example data",
    ]
