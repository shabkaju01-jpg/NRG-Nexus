"""GenerationConfig — frozen Pydantic configuration for Phase 05 generation.

OLLAMA_BASE_URL is the loopback constant and cannot be overridden at runtime
(NFR-05-002, FR-05-012). The OllamaProvider validates this in its constructor.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict

# Loopback constant — never configurable (NFR-05-002, FR-05-012, security §1)
OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"

# Context budget constants (FR-05-008)
NUM_CTX: int = 4096
NUM_PREDICT: int = 512
SAFETY_MARGIN: int = 256
INPUT_BUDGET: int = NUM_CTX - NUM_PREDICT - SAFETY_MARGIN  # 3328


class GenerationConfig(BaseModel):
    """Frozen generation configuration.

    All fields match the Ollama API parameters described in design.md.
    base_url is enforced to loopback by the OllamaProvider.
    """

    model_config = ConfigDict(frozen=True)

    model: str = "qwen3:4b"
    num_ctx: int = NUM_CTX
    num_predict: int = NUM_PREDICT
    temperature: float = 0.0
    think: bool = False
    connect_timeout_s: int = 5
    inference_timeout_s: int = 180
    top_k: int = 10
