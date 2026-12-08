"""Live generation through the published retrieval index."""

from pathlib import Path

import pytest

from nrg_nexus.generation.service import GenerationService
from nrg_nexus.ingestion.models import SourceType
from nrg_nexus.retrieval.config import RetrievalConfig
from nrg_nexus.retrieval.models import RetrievalFilters, RetrievalRequest
from nrg_nexus.retrieval.service import RetrievalService


@pytest.mark.actual_model
def test_canadian_availability_uses_external_market_documentation(tmp_path):
    query = "What does availability_mwh mean in the Canadian electricity benchmark?"
    request = RetrievalRequest(
        query=query,
        filters=RetrievalFilters(source_type=SourceType.EXTERNAL_MARKET),
    )
    evidence = RetrievalService(Path.cwd(), RetrievalConfig()).retrieve(request)
    response = GenerationService(report_dir=tmp_path).generate(query, evidence)
    assert response.answer is not None
    answer = response.answer.lower()
    assert "electricity available for use" in answer and "mwh" in answer
    assert "not direct customer demand" in answer
    assert response.citations
    for citation in response.citations:
        assert citation.source_type == SourceType.EXTERNAL_MARKET
        assert not citation.is_synthetic
        assert citation.relative_path.endswith("DATA_DICTIONARY.md")
