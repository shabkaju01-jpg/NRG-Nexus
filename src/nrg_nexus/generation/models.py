"""Pydantic v2 models for grounded generation.

All models are frozen. GenerationResponse is fully serializable to JSON
without custom encoders (NFR-05-015).

Design reference: .kiro/specs/05-grounded-generation/design.md
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from nrg_nexus.ingestion.models import SHA256, SourceType
from nrg_nexus.retrieval.models import RetrievalResponse


class GenerationRequest(BaseModel):
    """Request for grounded generation.

    query: The question text.
    retrieval_response: Retrieved evidence from Phase 04.
    """

    model_config = ConfigDict(frozen=True)

    query: str
    retrieval_response: RetrievalResponse


class Citation(BaseModel):
    """Citation built entirely from application-state EvidenceItem fields.

    No field is sourced from model text output (NFR-05-007, FR-05-021).
    """

    model_config = ConfigDict(frozen=True)

    # From EvidenceItem (application state only)
    child_chunk_id: str
    parent_chunk_id: str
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


class GenerationDiagnostics(BaseModel):
    """Privacy-preserving generation diagnostics.

    Never includes: document content, raw model output, credentials.
    Does include: run_id, query_original (for observability per FR-05-033),
    token counts, latencies, error codes.
    """

    model_config = ConfigDict(frozen=True)

    run_id: str
    retrieval_run_id: str
    query_original: str
    model: str
    num_ctx: int
    num_predict: int
    evidence_count_in: int
    evidence_count_used: int
    budget_omitted_count: int
    input_tokens_estimated: int
    input_tokens_reported: int | None = None
    input_token_strategy: str | None = None
    deduplicated_parent_count: int = 0
    output_tokens_reported: int | None
    stage_latencies_ms: dict[str, float] = Field(default_factory=dict)
    grounding_failures: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    abstention_reason: str | None = None


class GenerationResponse(BaseModel):
    """Grounded generation response (frozen, fully JSON-serializable).

    answer: The model answer or None on abstention.
    citations: Application-state-sourced citations (never model-supplied metadata).
    abstention_reason: Non-null on abstention.
    diagnostics: Privacy-safe metadata only (FR-05-033).
    """

    model_config = ConfigDict(frozen=True)

    query: str
    answer: str | None
    citations: list[Citation]
    abstention_reason: str | None
    diagnostics: GenerationDiagnostics
