"""Security test: base_url validation rejects non-loopback URLs."""
from __future__ import annotations

import pytest

from nrg_nexus.generation.ollama import OllamaProvider
from nrg_nexus.generation.providers.ollama import (
    OllamaProvider as ProvidersOllamaProvider,
)


@pytest.mark.parametrize("url", [
    "http://evil.com:11434",
    "http://8.8.8.8:11434",
    "http://0.0.0.0:11434",
    "https://127.0.0.1:11434",
    "http://169.254.0.1:11434",
])
def test_non_loopback_rejected_in_main_ollama(url):
    """Main ollama.py rejects non-loopback URLs."""
    with pytest.raises(ValueError):
        OllamaProvider(base_url=url, skip_health_check=True)


@pytest.mark.parametrize("url", [
    "http://evil.com:11434",
    "http://10.0.0.1:11434",
])
def test_non_loopback_rejected_in_providers_ollama(url):
    """providers/ollama.py also rejects non-loopback URLs."""
    with pytest.raises(ValueError):
        ProvidersOllamaProvider(base_url=url, skip_health_check=True)
