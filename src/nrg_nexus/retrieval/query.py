import re

from .exceptions import ErrorCode, RetrievalError

_WHITESPACE = re.compile(r"\s+")


class QueryValidator:
    MAX_LENGTH = 512

    def validate(self, query: str) -> str:
        stripped = query.strip()
        if not stripped:
            raise RetrievalError(ErrorCode.QUERY_INVALID, "Query must be non-empty")
        if len(stripped) > self.MAX_LENGTH:
            raise RetrievalError(
                ErrorCode.QUERY_INVALID,
                f"Query exceeds {self.MAX_LENGTH} Unicode code points after stripping",
            )
        return stripped


class QueryNormalizer:
    def normalize(self, query: str) -> str:
        lowered = query.lower()
        return _WHITESPACE.sub(" ", lowered).strip()
