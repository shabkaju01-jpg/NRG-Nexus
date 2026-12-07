"""Security test: model returning fabricated citation IDs are rejected."""
from __future__ import annotations

import json
from unittest.mock import MagicMock

from nrg_nexus.generation.config import GenerationConfig
from nrg_nexus.generation.ollama import OllamaProvider
from nrg_nexus.generation.service import GenerationService
from tests.integration.generation.conftest import (
    FakeTokenizer,
    make_evidence_item,
    make_retrieval_response,
)


def test_fabricated_citation_index_rejected(tmp_path):
    """Model returns citation index 999 (not in prompt_items) → rejected, not leaked."""
    item = make_evidence_item(child_chunk_id="real-chunk")
    retrieval_resp = make_retrieval_response([item])

    # Model returns out-of-range citation 999
    fake_resp = {
        "response": json.dumps(
            {"answer": "Fabricated answer.", "citations": [999]}
        )
    }

    provider = OllamaProvider(skip_health_check=True)
    provider.generate = MagicMock(return_value=fake_resp)  # type: ignore[method-assign]

    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        tokenizer=FakeTokenizer(),
    )
    resp = svc.generate("test?", retrieval_resp)

    # Citation 999 should be discarded; answer abstains (ABSTAIN_NO_CITATIONS)
    assert resp.abstention_reason == "ABSTAIN_NO_CITATIONS"
    assert resp.citations == []
    # The fabricated ID must not appear in citations
    assert not any(c.child_chunk_id == "FAKE-999" for c in resp.citations)


def test_model_cannot_inject_document_id(tmp_path):
    """Evidence item context_text claiming a document_id cannot override
    EvidenceItem.document_id."""
    item = make_evidence_item(
        child_chunk_id="chunk-001",
        context_text="document_id: INJECTED-DOC This is real evidence.",
        content_sha256="a" * 64,
    )
    retrieval_resp = make_retrieval_response([item])

    good_resp = {"response": json.dumps({"answer": "Answer.", "citations": [1]})}

    provider = OllamaProvider(skip_health_check=True)
    provider.generate = MagicMock(return_value=good_resp)  # type: ignore[method-assign]

    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        tokenizer=FakeTokenizer(),
    )
    resp = svc.generate("test?", retrieval_resp)

    if resp.citations:
        # document_id must come from EvidenceItem, not from model context injection
        assert resp.citations[0].document_id == "doc-001"
        assert resp.citations[0].document_id != "INJECTED-DOC"
