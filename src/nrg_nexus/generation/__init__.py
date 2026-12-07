"""Phase 05 — Grounded Generation package.

Public API surface for downstream consumers (Phase 06+).
"""
from nrg_nexus.generation.config import GenerationConfig
from nrg_nexus.generation.exceptions import ErrorCode, GenerationError
from nrg_nexus.generation.models import (
    Citation,
    GenerationDiagnostics,
    GenerationRequest,
    GenerationResponse,
)
from nrg_nexus.generation.service import GenerationService

__all__ = [
    "GenerationConfig",
    "GenerationError",
    "ErrorCode",
    "GenerationRequest",
    "GenerationResponse",
    "GenerationDiagnostics",
    "Citation",
    "GenerationService",
]
