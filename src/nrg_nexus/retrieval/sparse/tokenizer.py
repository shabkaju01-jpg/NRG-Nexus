"""BM25 tokenizer for the sparse inverted index."""
import re

_PUNCT = re.compile(r"[^\w\s-]|(?<![a-z0-9])-|-(?![a-z0-9])", re.UNICODE)
_SPACE = re.compile(r"\s+")

MIN_TERM_LEN = 2
MAX_TERM_LEN = 64
MAX_QUERY_TERMS = 1000


class BM25Tokenizer:
    def tokenize(self, text: str) -> list[str]:
        lowered = text.lower()
        cleaned = _PUNCT.sub(" ", lowered)
        raw_tokens = _SPACE.split(cleaned.strip())
        return [
            t
            for t in raw_tokens
            if MIN_TERM_LEN <= len(t) <= MAX_TERM_LEN
        ]
