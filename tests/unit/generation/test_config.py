"""Tests for GenerationConfig — AC-05-002, NFR-05-002."""
from __future__ import annotations

import pytest

from nrg_nexus.generation.config import (
    INPUT_BUDGET,
    NUM_CTX,
    NUM_PREDICT,
    OLLAMA_BASE_URL,
    SAFETY_MARGIN,
    GenerationConfig,
)


def test_ollama_base_url_is_loopback():
    """OLLAMA_BASE_URL constant is IPv4 loopback."""
    assert OLLAMA_BASE_URL == "http://127.0.0.1:11434"


def test_budget_equation():
    """Budget equation: 4096 - 512 - 256 = 3328 (FR-05-008)."""
    assert NUM_CTX == 4096
    assert NUM_PREDICT == 512
    assert SAFETY_MARGIN == 256
    assert INPUT_BUDGET == 3328
    assert NUM_CTX - NUM_PREDICT - SAFETY_MARGIN == INPUT_BUDGET


def test_generation_config_defaults():
    """GenerationConfig has correct defaults (FR-05-013)."""
    cfg = GenerationConfig()
    assert cfg.model == "qwen3:4b"
    assert cfg.num_ctx == 4096
    assert cfg.num_predict == 512
    assert cfg.temperature == 0.0
    assert cfg.think is False
    assert cfg.connect_timeout_s == 5
    assert cfg.inference_timeout_s == 180


def test_generation_config_frozen():
    """GenerationConfig is frozen (NFR-05-015)."""
    cfg = GenerationConfig()
    with pytest.raises(Exception):
        cfg.model = "other"  # type: ignore[misc]


def test_generation_config_is_pydantic():
    """GenerationConfig serializes to JSON."""
    cfg = GenerationConfig()
    data = cfg.model_dump_json()
    assert "qwen3:4b" in data
