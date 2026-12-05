from abc import ABC, abstractmethod
from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar, NamedTuple
from uuid import NAMESPACE_OID, uuid5

from ..config import IngestionConfig
from ..exceptions import IngestionErrorCode
from ..models import ContentSegment, ExtractionStatus, SegmentType
from ..normalization import TextNormalizer

SEGMENT_SEPARATOR = "\n\n"


class LoadResult(NamedTuple):
    segments: list[ContentSegment]
    page_count: int | None
    warnings: list[str]
    extraction_status: ExtractionStatus


class SegmentDraft(NamedTuple):
    text: str
    kind: SegmentType = SegmentType.PARAGRAPH
    page: int | None = None
    section: str | None = None


class LoaderBase(ABC):
    PARSER_NAME: ClassVar[str]
    PARSER_VERSION: ClassVar[str]
    EXTENSION: ClassVar[str]

    @abstractmethod
    def load(self, path: Path, config: IngestionConfig) -> LoadResult: ...

    def supports(self, path: Path) -> bool:
        return path.suffix.lower() == self.EXTENSION

    def collect(
        self,
        drafts: Iterable[SegmentDraft],
        config: IngestionConfig,
        page_count: int | None = None,
    ) -> LoadResult:
        segments: list[ContentSegment] = []
        remaining = config.max_extracted_characters
        for draft in drafts:
            value = TextNormalizer.normalize(draft.text)
            if not value:
                continue
            if segments:
                remaining = max(0, remaining - len(SEGMENT_SEPARATOR))
            text = value[:remaining].rstrip()
            if text:
                position = len(segments)
                segments.append(
                    ContentSegment(
                        segment_id=str(uuid5(NAMESPACE_OID, f"{position}:{text}")),
                        segment_type=draft.kind,
                        sequence_number=position,
                        text=text,
                        page_number=draft.page,
                        section_title=draft.section[:256] if draft.section else None,
                    )
                )
            if len(value) > remaining:
                return LoadResult(
                    segments,
                    page_count,
                    [IngestionErrorCode.PARSER_LIMIT_EXCEEDED.value],
                    ExtractionStatus.PARTIAL,
                )
            remaining -= len(text)
        if not segments:
            warnings = (
                [IngestionErrorCode.PDF_NO_TEXT.value] if page_count is not None else []
            )
            return LoadResult(segments, page_count, warnings, ExtractionStatus.PARTIAL)
        return LoadResult(segments, page_count, [], ExtractionStatus.SUCCESS)
