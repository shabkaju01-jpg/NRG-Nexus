import re
from collections.abc import Iterator

from nrg_nexus.ingestion.models import NormalizedDocument

from ..config import MODEL_LIMIT, ChunkingConfig
from ..exceptions import ErrorCode, IndexingError
from ..models import ChildChunk
from ..tokenizer import Tokenizer
from .base import digest, provenance
from .parent import ParentContext

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


class ChildChunker:
    def __init__(self, config: ChunkingConfig, tokenizer: Tokenizer) -> None:
        self.config = config
        self.tokenizer = tokenizer

    def split(
        self, document: NormalizedDocument, context: ParentContext
    ) -> Iterator[ChildChunk]:
        parent = context.chunk
        text = parent.text
        offsets = self.tokenizer.offsets(text)
        paragraphs = sorted({span.end for span in context.spans})
        sentences = [match.end() for match in _SENTENCE_END.finditer(text)]
        start = 0
        sequence = 0
        while start < len(text) and text[start:].strip():
            remaining = [end for _, end in offsets if end > start]
            target = self.config.child_target_tokens
            if self.tokenizer.count(text[start:]) <= target:
                end = len(text)
            else:
                end = remaining[min(target - 3, len(remaining) - 1)]
                for boundaries in (paragraphs, sentences):
                    preferred = [
                        boundary
                        for boundary in boundaries
                        if start < boundary <= end
                        and self.tokenizer.count(text[start:boundary]) >= 180
                    ]
                    if preferred:
                        end = preferred[-1]
                        break
            while end > start and self.tokenizer.count(text[start:end]) > MODEL_LIMIT:
                end = start + (end - start) // 2
            child_text = text[start:end]
            if not child_text.strip():
                raise IndexingError(ErrorCode.RESOURCE_LIMIT_EXCEEDED)
            spans = [
                span for span in context.spans if span.start < end and span.end > start
            ]
            yield ChildChunk(
                **provenance(document, self.config.fingerprint, spans),
                child_chunk_id=digest(f"v1|{parent.parent_chunk_id}|{sequence}")[16:32],
                parent_chunk_id=parent.parent_chunk_id,
                sequence_number=sequence,
                text=child_text,
                embedding_input_text=child_text,
                embedding_input_sha256=digest(child_text),
                token_count=self.tokenizer.count(child_text),
                start_offset=parent.start_offset + start,
                end_offset=parent.start_offset + end,
            )
            if end == len(text):
                break
            consumed = [
                left for left, right in offsets if left >= start and right <= end
            ]
            overlap = self.config.child_overlap_tokens
            next_start = consumed[-overlap] if len(consumed) > overlap else end
            start = next_start if next_start > start else end
            sequence += 1
