from pathlib import Path
from typing import ClassVar

from ..exceptions import IngestionError, IngestionErrorCode
from .base import LoaderBase
from .docx import DOCXLoader
from .markdown import MarkdownLoader
from .pdf import PDFLoader
from .text import TXTLoader


class LoaderFactory:
    registry: ClassVar[dict[str, type[LoaderBase]]] = {
        loader.EXTENSION: loader
        for loader in (PDFLoader, DOCXLoader, MarkdownLoader, TXTLoader)
    }

    @classmethod
    def for_path(cls, path: Path) -> LoaderBase:
        loader = cls.registry.get(path.suffix.lower())
        if loader is None:
            raise IngestionError(IngestionErrorCode.UNSUPPORTED_FORMAT)
        return loader()
