import re
from typing import Any

from nrg_nexus.ingestion.models import SourceType

from .exceptions import ErrorCode, RetrievalError
from .models import RetrievalFilters

_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

FILTER_ALLOWLIST: dict[str, Any] = {
    "source_type": {
        "type": str,
        "values": {
            SourceType.PUBLIC_SUMMARY,
            SourceType.SYNTHETIC,
            SourceType.REFERENCE,
            SourceType.EXTERNAL_MARKET,
        },
    },
    "is_synthetic": {"type": bool, "values": {True, False}},
    "document_id": {"type": str, "pattern": _ID_PATTERN},
    "source_id": {"type": str, "pattern": _ID_PATTERN},
}


class FilterValidator:
    def validate(self, filters: dict[str, Any]) -> None:
        for key, value in filters.items():
            if key not in FILTER_ALLOWLIST:
                raise RetrievalError(
                    ErrorCode.FILTER_INVALID,
                    f"Filter key '{key}' is not in the allowlist",
                )
            spec = FILTER_ALLOWLIST[key]
            if "values" in spec:
                if value not in spec["values"]:
                    raise RetrievalError(
                        ErrorCode.FILTER_INVALID,
                        f"Filter value '{value}' for key '{key}' is not valid",
                    )
            elif "pattern" in spec:
                if not isinstance(value, str) or not spec["pattern"].match(value):
                    raise RetrievalError(
                        ErrorCode.FILTER_INVALID,
                        f"Filter value for key '{key}' does not match pattern",
                    )


def filter_to_chroma_where(filters: RetrievalFilters) -> dict[str, Any] | None:
    clauses: dict[str, Any] = {}
    if filters.source_type is not None:
        clauses["source_type"] = {"$eq": str(filters.source_type)}
    if filters.is_synthetic is not None:
        clauses["is_synthetic"] = {"$eq": filters.is_synthetic}
    if filters.document_id is not None:
        clauses["document_id"] = {"$eq": filters.document_id}
    if filters.source_id is not None:
        clauses["source_id"] = {"$eq": filters.source_id}
    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses
    return {"$and": [{k: v} for k, v in clauses.items()]}


_ST_CLAUSE = (
    "AND sd.document_id IN ("
    "SELECT cc_inner.payload FROM child_chunks cc_inner"
    " WHERE json_extract(cc_inner.payload, '$.source_type') = ?)"
)
_SID_CLAUSE = (
    "AND sd.child_chunk_id IN ("
    "SELECT cc_inner2.child_chunk_id FROM child_chunks cc_inner2"
    " WHERE json_extract(cc_inner2.payload, '$.source_id') = ?)"
)
_SYN_CLAUSE = (
    "AND sd.child_chunk_id IN ("
    "SELECT cc_inner3.child_chunk_id FROM child_chunks cc_inner3"
    " WHERE json_extract(cc_inner3.payload, '$.is_synthetic') = ?)"
)


def filter_to_sql_clause(filters: RetrievalFilters) -> tuple[str, list[Any]]:
    parts: list[str] = []
    params: list[Any] = []
    if filters.source_type is not None:
        parts.append(_ST_CLAUSE)
        params.append(str(filters.source_type))
    if filters.document_id is not None:
        parts.append("AND sd.document_id = ?")
        params.append(filters.document_id)
    if filters.source_id is not None:
        parts.append(_SID_CLAUSE)
        params.append(filters.source_id)
    if filters.is_synthetic is not None:
        is_syn = 1 if filters.is_synthetic else 0
        parts.append(_SYN_CLAUSE)
        params.append(is_syn)
    return " ".join(parts), params
