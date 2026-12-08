from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from nrg_nexus.indexing.models import ChildChunk, ParentChunk  # noqa: F401
from nrg_nexus.ingestion.models import SHA256, SourceType


class RetrievalFilters(BaseModel):
    model_config = ConfigDict(frozen=True)

    source_type: SourceType | None = None
    is_synthetic: bool | None = None
    document_id: str | None = None
    source_id: str | None = None


class RetrievalRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    query: str
    top_k: int = Field(default=10, ge=1, le=50)
    rrf_k: int = Field(default=60, ge=10, le=200)
    dense_weight: float = Field(default=1.0, ge=0.0, le=1.0)
    sparse_weight: float = Field(default=1.0, ge=0.0, le=1.0)
    parent_budget_tokens: int = Field(default=2000, ge=0, le=4000)
    filters: RetrievalFilters = Field(default_factory=RetrievalFilters)


class SourceReference(BaseModel):
    model_config = ConfigDict(frozen=True)

    document_id: str
    version_id: str
    source_type: SourceType
    source_uri: str | None
    relative_path: str
    is_synthetic: bool
    license: str | None
    publication_date: str | None


class RetrievalCandidate(BaseModel):
    model_config = ConfigDict(frozen=True)

    child_chunk_id: str
    parent_chunk_id: str
    rrf_score: float
    dense_rank: int | None
    sparse_rank: int | None
    cosine_distance: float | None
    bm25_score: float | None


class EvidenceItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    # Identity
    child_chunk_id: str
    parent_chunk_id: str
    # Content
    child_text: str
    context_text: str
    context_kind: (
        Literal["parent", "child_only", "child_environment_fallback"] | None
    ) = None
    # Scores
    rrf_score: float
    dense_rank: int | None
    sparse_rank: int | None
    cosine_distance: float | None
    bm25_score: float | None
    # Provenance
    document_id: str
    version_id: str
    source_id: str
    source_type: SourceType
    source_uri: str | None
    relative_path: str
    section_titles: tuple[str, ...]
    page_numbers: tuple[int, ...]
    content_sha256: SHA256
    is_synthetic: bool
    license: str | None
    publication_date: str | None


class RetrievalDiagnostics(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: str
    query_original: str
    query_normalized: str
    top_k: int
    dense_hits: int
    sparse_hits: int
    fused_candidates: int
    parent_expansions: int
    stage_latencies_ms: dict[str, float]
    warnings: list[str] = Field(default_factory=list)


class RetrievalResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    request: RetrievalRequest
    evidence: list[EvidenceItem]
    diagnostics: RetrievalDiagnostics
