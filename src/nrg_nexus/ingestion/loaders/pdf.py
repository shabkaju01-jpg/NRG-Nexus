from collections.abc import Iterator
from pathlib import Path

import fitz  # type: ignore[import-untyped]

from ..config import IngestionConfig
from ..exceptions import IngestionError, IngestionErrorCode
from .base import LoaderBase, LoadResult, SegmentDraft


class PDFLoader(LoaderBase):
    EXTENSION = ".pdf"
    PARSER_NAME = "pymupdf"
    PARSER_VERSION = fitz.version[0]

    def load(self, path: Path, config: IngestionConfig) -> LoadResult:
        try:
            with fitz.open(path, filetype="pdf") as document:
                if document.is_encrypted or document.metadata.get("encryption"):
                    raise IngestionError(IngestionErrorCode.PDF_ENCRYPTED)
                if len(document) > config.max_pdf_pages:
                    raise IngestionError(IngestionErrorCode.PARSER_LIMIT_EXCEEDED)
                return self.collect(
                    self._blocks(document, config), config, len(document)
                )
        except (RuntimeError, ValueError) as error:
            raise IngestionError(IngestionErrorCode.PARSER_FAILURE) from error

    def _blocks(
        self, document: fitz.Document, config: IngestionConfig
    ) -> Iterator[SegmentDraft]:
        for number, page in enumerate(document, 1):
            for block in page.get_text(
                "blocks", flags=fitz.TEXTFLAGS_BLOCKS, sort=True
            ):
                if block[6] == 0:
                    yield SegmentDraft(
                        block[4],
                        page=number if config.preserve_page_boundaries else None,
                    )
