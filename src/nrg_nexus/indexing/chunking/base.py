import hashlib
from dataclasses import dataclass
from typing import Any

from nrg_nexus.ingestion.models import ContentSegment, NormalizedDocument

from ..models import Chunk


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    segment: ContentSegment


def provenance(
    document: NormalizedDocument, fingerprint: str, spans: list[Span]
) -> dict[str, Any]:
    metadata = document.model_dump(include=set(Chunk.model_fields))
    metadata.update(
        chunking_config_fingerprint=fingerprint,
        segment_ids=tuple(dict.fromkeys(span.segment.segment_id for span in spans)),
        page_numbers=tuple(
            sorted(
                {
                    span.segment.page_number
                    for span in spans
                    if span.segment.page_number is not None
                }
            )
        ),
        section_titles=tuple(
            dict.fromkeys(
                span.segment.section_title
                for span in spans
                if span.segment.section_title
            )
        ),
    )
    return metadata
