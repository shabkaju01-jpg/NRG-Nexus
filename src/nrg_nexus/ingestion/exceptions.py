from enum import StrEnum


class IngestionErrorCode(StrEnum):
    SOURCE_NOT_ALLOWED = "SOURCE_NOT_ALLOWED"
    FILE_NOT_FOUND = "FILE_NOT_FOUND"
    PATH_OUTSIDE_ROOT = "PATH_OUTSIDE_ROOT"
    UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"
    INVALID_FILE_SIGNATURE = "INVALID_FILE_SIGNATURE"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    CHECKSUM_MISMATCH = "CHECKSUM_MISMATCH"
    INVALID_MANIFEST = "INVALID_MANIFEST"
    INVALID_ENCODING = "INVALID_ENCODING"
    PDF_ENCRYPTED = "PDF_ENCRYPTED"
    PDF_NO_TEXT = "PDF_NO_TEXT"
    PARSER_LIMIT_EXCEEDED = "PARSER_LIMIT_EXCEEDED"
    PARSER_FAILURE = "PARSER_FAILURE"
    DATABASE_FAILURE = "DATABASE_FAILURE"
    ARTIFACT_WRITE_FAILURE = "ARTIFACT_WRITE_FAILURE"
    ARTIFACT_INCONSISTENT = "ARTIFACT_INCONSISTENT"


class IngestionError(Exception):
    def __init__(
        self, error_code: IngestionErrorCode, source_id: str = "", detail: str = ""
    ) -> None:
        self.error_code = error_code
        self.source_id = source_id
        self.detail = detail
        super().__init__(error_code.value, detail)
