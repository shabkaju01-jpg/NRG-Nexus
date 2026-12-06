from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt

from nrg_nexus.ingestion.models import SHA256, SourceType

from .exceptions import ErrorCode


class Chunk(BaseModel):
    model_config = ConfigDict(frozen=True)

    document_id: str
    version_id: str
    source_id: str
    source_type: SourceType
    source_uri: str | None
    relative_path: str
    source_version: str | None
    publication_date: str | None
    verification_status: str
    is_synthetic: bool
    license: str | None
    content_sha256: SHA256
    ingestion_config_fingerprint: str
    chunking_config_fingerprint: str
    sequence_number: NonNegativeInt
    text: str = Field(min_length=1)
    token_count: PositiveInt
    segment_ids: tuple[str, ...] = Field(min_length=1)
    page_numbers: tuple[PositiveInt, ...]
    section_titles: tuple[str, ...]
    start_offset: NonNegativeInt
    end_offset: PositiveInt


class ParentChunk(Chunk):
    parent_chunk_id: str
    text_sha256: SHA256


class ChildChunk(Chunk):
    child_chunk_id: str
    parent_chunk_id: str
    embedding_input_text: str = Field(min_length=1)
    embedding_input_sha256: SHA256


class EmbeddingRecord(BaseModel):
    embedding_input_sha256: SHA256
    model_fingerprint: str
    vector: tuple[float, ...] = Field(min_length=384, max_length=384)


class IndexRecord(BaseModel):
    child_chunk_id: str
    document_id: str
    version_id: str
    generation_id: str
    vector_id: str
    status: Literal["pending", "active", "retired"]
    indexed_at: datetime


class DocumentOutcome(BaseModel):
    document_id: str
    source_id: str
    version_id: str | None = None
    status: Literal["planned", "indexed", "unchanged", "skipped", "failed"]
    error_code: ErrorCode | None = None
    reason: str | None = None
    duration_ms: float = 0
    requires_reindex: bool = False
    estimated_child_chunks: int | None = None


class IndexingReport(BaseModel):
    run_id: str
    started_at: datetime
    completed_at: datetime | None = None
    generation_id: str | None = None
    model_fingerprint: str | None = None
    outcomes: list[DocumentOutcome] = Field(default_factory=list)
    parent_chunks: int = 0
    child_chunks: int = 0
    embeddings_generated: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    vectors_written: int = 0
    vectors_retired: int = 0
    reconciliation_status: str = "unchecked"
    durations_ms: dict[str, float] = Field(default_factory=dict)
    storage_bytes: int = 0
    estimated_child_chunks: int = 0
