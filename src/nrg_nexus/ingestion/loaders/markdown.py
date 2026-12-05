import re
from collections.abc import Iterator
from pathlib import Path

from ..config import IngestionConfig
from ..models import SegmentType
from ..normalization import TextNormalizer
from .base import LoaderBase, LoadResult, SegmentDraft
from .text import read_utf8

_TAG = re.compile(r"</?[A-Za-z][A-Za-z0-9:-]*+(?:\s[^<>]*+)?/?>")
_HEADING = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+|$)(.*)$")


def _strip_comments(text: str) -> str:
    parts = []
    cursor = 0
    while (start := text.find("<!--", cursor)) != -1:
        parts.append(text[cursor:start])
        end = text.find("-->", start + 4)
        if end == -1:
            return "".join(parts)
        cursor = end + 3
    parts.append(text[cursor:])
    return "".join(parts)


class MarkdownLoader(LoaderBase):
    EXTENSION = ".md"
    PARSER_NAME = "stdlib-markdown"
    PARSER_VERSION = "1"

    def load(self, path: Path, config: IngestionConfig) -> LoadResult:
        return self.collect(
            self._blocks(_TAG.sub("", _strip_comments(read_utf8(path)))), config
        )

    def _blocks(self, text: str) -> Iterator[SegmentDraft]:
        section = None
        paragraph: list[str] = []
        for line in text.split("\n"):
            heading = _HEADING.match(line)
            if (heading or not line.strip()) and paragraph:
                yield SegmentDraft("\n".join(paragraph), section=section)
                paragraph.clear()
            if heading:
                section = TextNormalizer.normalize(heading[1])
                yield SegmentDraft(section, SegmentType.HEADING, section=section)
            elif line.strip():
                paragraph.append(line)
        if paragraph:
            yield SegmentDraft("\n".join(paragraph), section=section)
