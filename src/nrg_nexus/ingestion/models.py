from enum import Enum
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveInt,
)

SHA256 = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
OutcomeStatus = Literal["new", "unchanged", "modified", "skipped", "failed"]


class SegmentType(str, Enum):
    PARAGRAPH = "paragraph"
    HEADING = "heading"
    TABLE_CELL = "table_cell"
    PAGE_BREAK = "page_break"


class ContentSegment(BaseModel):
    segment_id: str
    segment_type: SegmentType
    sequence_number: NonNegativeInt
    page_number: PositiveInt | None = None
    section_title: str | None = None
    text: str


class SourceType(str, Enum):
    PUBLIC_SUMMARY = "public_summary"
    SYNTHETIC = "synthetic"
    REFERENCE = "reference"
    EXTERNAL_MARKET = "external_market"


class ExtractionStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


class NormalizedDocument(BaseModel):
    model_config = ConfigDict(frozen=True)

    schema_version: Literal["1.0"] = "1.0"
    document_id: str
    source_id: str
    version_id: str
    version_number: PositiveInt
    content_sha256: SHA256
    title: str
    source_type: SourceType
    source_uri: str | None
    relative_path: str
    file_format: Literal[".pdf", ".docx", ".md", ".txt"]
    file_size_bytes: PositiveInt
    publication_date: str | None
    source_version: str | None
    license: str | None
    verification_status: str
    is_synthetic: bool
    parser_name: str
    parser_version: str
    ingestion_config_fingerprint: Annotated[str, Field(pattern=r"^[a-f0-9]{8}$")]
    ingested_at: AwareDatetime
    ingestion_run_id: str
    extraction_status: ExtractionStatus
    warnings: list[str] = Field(default_factory=list)
    normalized_text: str
    content_segments: list[ContentSegment] = Field(default_factory=list)
    text_length: NonNegativeInt
    page_count: NonNegativeInt | None = None


class DocumentOutcome(BaseModel):
    source_id: str
    document_id: str | None
    status: OutcomeStatus
    error_code: str | None
    duration_ms: float
    artifact_path: str | None


class IngestionReport(BaseModel):
    run_id: str
    started_at: AwareDatetime
    completed_at: AwareDatetime
    discovered_count: int
    processed_count: int
    unchanged_count: int
    modified_count: int
    skipped_count: int
    failed_count: int
    duration_ms: float
    outcomes: list[DocumentOutcome]
    registry_consistent: bool
