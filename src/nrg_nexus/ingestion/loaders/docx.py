from collections.abc import Iterator
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import docx
from docx.document import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from ..config import IngestionConfig
from ..exceptions import IngestionError, IngestionErrorCode
from ..models import SegmentType
from ..normalization import TextNormalizer
from .base import LoaderBase, LoadResult, SegmentDraft


class DOCXLoader(LoaderBase):
    EXTENSION = ".docx"
    PARSER_NAME = "python-docx"
    PARSER_VERSION = docx.__version__

    def load(self, path: Path, config: IngestionConfig) -> LoadResult:
        try:
            with path.open("rb") as stream:
                with ZipFile(stream) as archive:
                    if sum(info.file_size for info in archive.infolist()) > (
                        config.max_docx_uncompressed_mb * 1024 * 1024
                    ):
                        raise IngestionError(IngestionErrorCode.PARSER_LIMIT_EXCEEDED)
                stream.seek(0)
                return self.collect(self._blocks(docx.Document(stream)), config)
        except (BadZipFile, KeyError, ValueError, SyntaxError) as error:
            raise IngestionError(IngestionErrorCode.PARSER_FAILURE) from error

    def _blocks(self, document: Document) -> Iterator[SegmentDraft]:
        section = None
        for block in document.iter_inner_content():
            if isinstance(block, Paragraph):
                if block.style is not None and block.style.name.startswith("Heading"):
                    section = TextNormalizer.normalize(block.text)
                    yield SegmentDraft(block.text, SegmentType.HEADING, section=section)
                else:
                    yield SegmentDraft(block.text, section=section)
            elif isinstance(block, Table):
                # Iterate physical cells once, including cells in merged rows.
                seen = set()
                for row in block.rows:
                    for cell in row.cells:
                        if cell._tc not in seen:
                            seen.add(cell._tc)
                            yield SegmentDraft(
                                cell.text, SegmentType.TABLE_CELL, section=section
                            )
