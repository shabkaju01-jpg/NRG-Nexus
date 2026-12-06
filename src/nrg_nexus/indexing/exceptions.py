from enum import StrEnum


class ErrorCode(StrEnum):
    REGISTRY_UNAVAILABLE = "REGISTRY_UNAVAILABLE"
    ARTIFACT_OUTSIDE_ROOT = "ARTIFACT_OUTSIDE_ROOT"
    ARTIFACT_INVALID = "ARTIFACT_INVALID"
    MODEL_NOT_AVAILABLE = "MODEL_NOT_AVAILABLE"
    INVALID_EMBEDDING = "INVALID_EMBEDDING"
    COLLECTION_INCOMPATIBLE = "COLLECTION_INCOMPATIBLE"
    COLLECTION_MISSING = "COLLECTION_MISSING"
    INDEX_INCONSISTENT = "INDEX_INCONSISTENT"
    RESOURCE_LIMIT_EXCEEDED = "RESOURCE_LIMIT_EXCEEDED"


class IndexingError(Exception):
    def __init__(self, code: ErrorCode, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else str(code))
