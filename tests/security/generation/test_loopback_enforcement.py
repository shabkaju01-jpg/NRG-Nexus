"""Security tests: loopback enforcement — NFR-05-002, AC-05-002."""

from __future__ import annotations

import pytest

from nrg_nexus.generation.ollama import OllamaProvider


def test_non_loopback_urls_rejected():
    """Non-loopback URLs raise ValueError (ERR-GEN-016)."""
    bad_urls = [
        "http://example.com:11434",
        "http://10.0.0.1:11434",
        "http://192.168.1.1:11434",
        "http://0.0.0.0:11434",
        "https://127.0.0.1:11434",  # HTTPS not accepted (HTTP only)
        "http://evil.com",
    ]
    for url in bad_urls:
        with pytest.raises(ValueError, match="loopback"):
            OllamaProvider(base_url=url, skip_health_check=True)


def test_loopback_ipv4_accepted():
    """http://127.0.0.1:11434 is accepted."""
    provider = OllamaProvider(base_url="http://127.0.0.1:11434", skip_health_check=True)
    assert "127.0.0.1" in provider._base_url


def test_loopback_localhost_rejected():
    """Only the canonical IPv4 loopback origin is accepted."""
    with pytest.raises(ValueError, match="ERR-GEN-016"):
        OllamaProvider(base_url="http://localhost:11434", skip_health_check=True)
