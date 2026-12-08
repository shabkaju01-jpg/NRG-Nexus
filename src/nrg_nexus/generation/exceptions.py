"""Generation error taxonomy — ERR-GEN-001 through ERR-GEN-016.

Mirrors the RetrievalError style used in nrg_nexus.retrieval.exceptions.
Error messages never include raw exception payloads, PII, or sensitive data.
"""

from __future__ import annotations

from enum import StrEnum


class ErrorCode(StrEnum):
    # Blocking errors (raise GenerationError)
    OLLAMA_UNAVAILABLE = "ERR-GEN-001"
    OLLAMA_HTTP_ERROR = "ERR-GEN-002"
    RESPONSE_PARSE_ERROR = "ERR-GEN-003"
    INFERENCE_TIMEOUT = "ERR-GEN-004"
    SCHEMA_VALIDATION_FAILURE = "ERR-GEN-005"
    BUDGET_EXHAUSTED = "ERR-GEN-006"
    QUERY_INVALID = "ERR-GEN-007"
    # Non-blocking — recorded in diagnostics
    CITATION_OUT_OF_RANGE = "ERR-GEN-008"
    CITATION_NON_INTEGER = "ERR-GEN-009"
    ANSWER_LENGTH_EXCEEDED = "ERR-GEN-010"
    EXTRACTIVE_SUPPORT_MISSING = "ERR-GEN-011"
    NO_CITATIONS_AFTER_FILTER = "ERR-GEN-012"
    REPORT_WRITE_FAILURE = "ERR-GEN-013"
    RETRIEVAL_RUN_MISSING = "ERR-GEN-014"
    UNEXPECTED_MODEL_KEYS = "ERR-GEN-015"
    PROVIDER_CONFIG_INVALID = "ERR-GEN-016"
    FACTUAL_SUPPORT_MISSING = "ERR-GEN-017"
    RETRIEVAL_INTEGRITY_FAILURE = "ERR-GEN-018"


class GenerationError(Exception):
    """Raised by the generation service on blocking failures.

    Attributes:
        code: ErrorCode string (e.g. "ERR-GEN-001").
        message: Human-readable description; never includes PII or raw payloads.
        context: Optional dict of safe diagnostic fields (never includes
            query text, document content, credentials, or raw API responses).
    """

    def __init__(
        self,
        code: ErrorCode | str,
        message: str,
        context: dict[str, object] | None = None,
    ) -> None:
        # Always extract the string value, whether we get an ErrorCode enum
        # or a plain str
        if isinstance(code, ErrorCode):
            self.code = code.value
        else:
            self.code = str(code)
        self.message = message
        self.context: dict[str, object] = context or {}
        super().__init__(f"{self.code}: {self.message}")

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"
