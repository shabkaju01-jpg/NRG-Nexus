from pathlib import Path

import fitz
import pytest

from nrg_nexus.ingestion.config import IngestionConfig
from nrg_nexus.ingestion.exceptions import IngestionError, IngestionErrorCode
from nrg_nexus.ingestion.loaders.factory import LoaderFactory
from nrg_nexus.ingestion.loaders.pdf import PDFLoader
from nrg_nexus.ingestion.models import ExtractionStatus


def test_extract_pdf(documents: Path) -> None:
    path = documents / "minimal.pdf"
    loader = LoaderFactory.for_path(path)
    assert isinstance(loader, PDFLoader)
    assert loader.supports(path)
    result = loader.load(path, IngestionConfig())
    assert result.page_count == 1
    assert result.segments[0].page_number == 1
    assert result.segments[0].text == "Example energy report."
    assert result.extraction_status == ExtractionStatus.SUCCESS
    config = IngestionConfig(preserve_page_boundaries=False)
    assert loader.load(path, config).segments[0].page_number is None


def test_encrypted_pdf(tmp_path: Path) -> None:
    path = tmp_path / "locked.pdf"
    with fitz.open() as document:
        document.new_page()
        document.save(path, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="locked")
    with pytest.raises(IngestionError, match=IngestionErrorCode.PDF_ENCRYPTED.value):
        PDFLoader().load(path, IngestionConfig())


def test_blank_and_corrupt_pdf(tmp_path: Path) -> None:
    path = tmp_path / "report.pdf"
    with fitz.open() as document:
        document.new_page()
        document.save(path)
    result = PDFLoader().load(path, IngestionConfig())
    assert result.extraction_status == ExtractionStatus.PARTIAL
    assert result.warnings == [IngestionErrorCode.PDF_NO_TEXT.value]
    path.write_bytes(b"%PDF-1.4\ncorrupt")
    with pytest.raises(IngestionError, match=IngestionErrorCode.PARSER_FAILURE.value):
        PDFLoader().load(path, IngestionConfig())


def test_unsupported_loader() -> None:
    with pytest.raises(
        IngestionError, match=IngestionErrorCode.UNSUPPORTED_FORMAT.value
    ):
        LoaderFactory.for_path(Path("example.csv"))
