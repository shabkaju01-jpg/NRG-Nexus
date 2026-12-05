from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from nrg_nexus.ingestion.config import IngestionConfig
from nrg_nexus.ingestion.exceptions import IngestionError
from nrg_nexus.ingestion.loaders import pdf
from nrg_nexus.ingestion.loaders.docx import DOCXLoader
from nrg_nexus.ingestion.models import ExtractionStatus
from nrg_nexus.ingestion.validators import FileValidator


def test_oversized_file(tmp_path) -> None:
    path = tmp_path / "oversized.txt"
    with path.open("wb") as stream:
        stream.truncate(25 * 1024 * 1024 + 1)
    with pytest.raises(IngestionError, match="FILE_TOO_LARGE"):
        FileValidator(IngestionConfig()).validate(path, [tmp_path])


def test_pdf_page_limit(tmp_path, monkeypatch) -> None:
    class TooManyPages:
        is_encrypted = False
        metadata = {}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def __len__(self):
            return 501

    monkeypatch.setattr(pdf.fitz, "open", lambda *args, **kwargs: TooManyPages())
    with pytest.raises(IngestionError, match="PARSER_LIMIT_EXCEEDED"):
        pdf.PDFLoader().load(tmp_path / "many.pdf", IngestionConfig())


def test_pdf_text_limit(documents) -> None:
    config = IngestionConfig(max_extracted_characters=7)
    result = pdf.PDFLoader().load(documents / "minimal.pdf", config)
    assert result.extraction_status == ExtractionStatus.PARTIAL
    assert result.warnings == ["PARSER_LIMIT_EXCEEDED"]
    assert result.segments[0].text == "Example"


def test_docx_uncompressed_limit(tmp_path) -> None:
    path = tmp_path / "oversized.docx"
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"x" * (1024 * 1024 + 1))
    with pytest.raises(IngestionError, match="PARSER_LIMIT_EXCEEDED"):
        DOCXLoader().load(path, IngestionConfig(max_docx_uncompressed_mb=1))
