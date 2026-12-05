from pathlib import Path

from ..config import IngestionConfig
from ..exceptions import IngestionError, IngestionErrorCode
from .base import LoaderBase, LoadResult, SegmentDraft


def read_utf8(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise IngestionError(IngestionErrorCode.INVALID_ENCODING) from error


class TXTLoader(LoaderBase):
    EXTENSION = ".txt"
    PARSER_NAME = "stdlib-text"
    PARSER_VERSION = "1"

    def load(self, path: Path, config: IngestionConfig) -> LoadResult:
        return self.collect([SegmentDraft(read_utf8(path))], config)
