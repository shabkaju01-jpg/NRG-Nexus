from enum import StrEnum


class ErrorCode(StrEnum):
    QUERY_INVALID = "ERR-RET-001"
    CONFIG_INVALID = "ERR-RET-002"
    INDEX_UNAVAILABLE = "ERR-RET-003"
    STALE_VERSION = "ERR-RET-004"
    FILTER_INVALID = "ERR-RET-005"
    QUERY_TOO_LARGE = "ERR-RET-006"
    SPARSE_UNAVAILABLE = "ERR-RET-007"
    PARENT_MISSING = "ERR-RET-008"
    FINGERPRINT_MISMATCH = "ERR-RET-009"
    REPORT_WRITE_FAILED = "ERR-RET-010"


class RetrievalError(Exception):
    def __init__(self, code: ErrorCode, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else str(code))
