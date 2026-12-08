"""Fail-closed checks around retrieval and inference."""

from unittest.mock import MagicMock, patch

import pytest

from nrg_nexus.generation.exceptions import ErrorCode, GenerationError
from nrg_nexus.generation.integrity import EvidenceIntegrity
from nrg_nexus.generation.service import GenerationService
from nrg_nexus.retrieval.config import RetrievalConfig
from tests.integration.generation.conftest import make_retrieval_response


def test_query_mismatch_fails_before_inference(tmp_path):
    provider = MagicMock()
    integrity = MagicMock(spec=EvidenceIntegrity)
    service = GenerationService(
        ollama_provider=provider, report_dir=tmp_path, integrity=integrity
    )
    with pytest.raises(GenerationError, match=ErrorCode.RETRIEVAL_INTEGRITY_FAILURE):
        service.generate("Different question?", make_retrieval_response())
    provider.generate.assert_not_called()
    integrity.verify.assert_not_called()


def test_withdrawn_evidence_fails_before_inference(tmp_path):
    provider = MagicMock()
    integrity = EvidenceIntegrity(tmp_path, RetrievalConfig())
    service = GenerationService(
        ollama_provider=provider, report_dir=tmp_path, integrity=integrity
    )
    with (
        patch.object(
            integrity._index,
            "get_active_generation",
            return_value={"status": "active", "generation_id": "current"},
        ),
        patch.object(
            integrity._index, "get_active_child_chunk_ids", return_value=frozenset()
        ),
        patch.object(integrity._index, "get_active_document_versions", return_value={}),
        pytest.raises(GenerationError, match="Inactive evidence"),
    ):
        service.generate("test?", make_retrieval_response())
    provider.generate.assert_not_called()


def test_duplicate_evidence_identity_fails_before_inference(tmp_path):
    provider = MagicMock()
    integrity = MagicMock(spec=EvidenceIntegrity)
    service = GenerationService(
        ollama_provider=provider, report_dir=tmp_path, integrity=integrity
    )
    item = make_retrieval_response().evidence[0]
    alternate = item.model_copy(update={"context_text": "Different context."})
    with pytest.raises(GenerationError, match="Duplicate evidence identity"):
        service.generate("test?", make_retrieval_response([item, alternate]))
    provider.generate.assert_not_called()
    integrity.verify.assert_not_called()


@pytest.mark.parametrize("count", [True, "123", 1.5])
def test_malformed_prompt_token_count_is_a_typed_failure(tmp_path, count):
    provider = MagicMock()
    provider.generate.return_value = {"prompt_eval_count": count}
    service = GenerationService(
        ollama_provider=provider,
        report_dir=tmp_path,
        integrity=MagicMock(spec=EvidenceIntegrity),
    )
    with pytest.raises(GenerationError, match=ErrorCode.RESPONSE_PARSE_ERROR):
        service.generate("test?", make_retrieval_response())
    assert list(tmp_path.iterdir()) == []


def test_evidence_change_after_inference_prevents_answer(tmp_path):
    provider = MagicMock()
    provider.generate.return_value = {
        "response": '{"answer":"Cedar Solar has an installed capacity of 150 MW.",'
        '"citations":[1]}'
    }
    integrity = MagicMock(spec=EvidenceIntegrity)
    integrity.verify.side_effect = [
        "generation-before",
        GenerationError(
            ErrorCode.RETRIEVAL_INTEGRITY_FAILURE, "Index generation changed"
        ),
    ]
    service = GenerationService(
        ollama_provider=provider, report_dir=tmp_path, integrity=integrity
    )
    with pytest.raises(GenerationError, match="Index generation changed"):
        service.generate("test?", make_retrieval_response())
    assert integrity.verify.call_args.kwargs == {
        "expected_generation": "generation-before"
    }
    provider.generate.assert_called_once()
    assert list(tmp_path.glob("generation_*.json")) == []
