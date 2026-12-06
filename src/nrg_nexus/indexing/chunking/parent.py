from collections.abc import Iterator
from dataclasses import dataclass

from nrg_nexus.ingestion.models import NormalizedDocument, SegmentType

from ..config import ChunkingConfig
from ..exceptions import ErrorCode, IndexingError
from ..models import ParentChunk
from ..tokenizer import Tokenizer
from .base import Span, digest, provenance


@dataclass(frozen=True)
class ParentContext:
    chunk: ParentChunk
    spans: list[Span]


class ParentChunker:
    def __init__(self, config: ChunkingConfig, tokenizer: Tokenizer) -> None:
        self.config = config
        self.tokenizer = tokenizer

    def _pieces(self, text: str) -> Iterator[str]:
        limit = self.config.parent_max_tokens
        offsets = self.tokenizer.offsets(text)
        start = 0
        token = 0
        while token < len(offsets):
            boundary = min(token + limit - 3, len(offsets) - 1)
            end = len(text) if boundary == len(offsets) - 1 else offsets[boundary][1]
            while boundary > token and self.tokenizer.count(text[start:end]) > limit:
                boundary = (boundary + token) // 2
                end = offsets[boundary][1]
            if end <= start or self.tokenizer.count(text[start:end]) > limit:
                raise IndexingError(ErrorCode.RESOURCE_LIMIT_EXCEEDED)
            yield text[start:end]
            start = end
            token = boundary + 1
            while token < len(offsets) and offsets[token][1] <= start:
                token += 1
        if start < len(text):
            yield text[start:]

    def split(self, document: NormalizedDocument) -> Iterator[ParentContext]:
        text = ""
        spans: list[Span] = []
        sequence = 0
        offset = 0

        def emit() -> ParentContext:
            identity = digest(
                f"v1|{document.version_id}|{self.config.fingerprint}|"
                f"{spans[0].segment.segment_id}|{sequence}"
            )[:16]
            chunk = ParentChunk(
                **provenance(document, self.config.fingerprint, spans),
                parent_chunk_id=identity,
                sequence_number=sequence,
                text=text,
                text_sha256=digest(text),
                token_count=self.tokenizer.count(text),
                start_offset=offset,
                end_offset=offset + len(text),
            )
            return ParentContext(chunk, spans)

        for segment in sorted(
            document.content_segments, key=lambda item: item.sequence_number
        ):
            boundary = segment.segment_type in (
                SegmentType.PAGE_BREAK,
                SegmentType.HEADING,
            )
            if text and boundary:
                yield emit()
                sequence += 1
                offset += len(text)
                text, spans = "", []
            if (
                segment.segment_type == SegmentType.PAGE_BREAK
                or not segment.text.strip()
            ):
                continue
            for piece in self._pieces(segment.text):
                separator = "\n" if text else ""
                if text and (
                    self.tokenizer.count(text + separator + piece)
                    > self.config.parent_max_tokens
                    or self.tokenizer.count(text) >= self.config.parent_target_tokens
                ):
                    yield emit()
                    sequence += 1
                    offset += len(text)
                    text, spans, separator = "", [], ""
                start = len(text) + len(separator)
                text += separator + piece
                spans.append(Span(start, len(text), segment))
        if text:
            yield emit()
