"""Integration tests for GenerationService — AC-05-031..039, AC-05-055."""

from __future__ import annotations

import json
from pathlib import Path

from nrg_nexus.generation.config import GenerationConfig
from nrg_nexus.generation.service import GenerationService

from .conftest import (
    controlled_integrity,
    make_evidence_item,
    make_mock_ollama,
    make_retrieval_response,
)

_VALID_RESPONSE = json.dumps(
    {"answer": "Cedar Solar has an installed capacity of 150 MW.", "citations": [1]}
)


def _make_service(ollama_response: dict, tmp_path: Path, evidence_items=None):
    provider = make_mock_ollama(ollama_response)
    retrieval_resp = make_retrieval_response(evidence_items)
    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        integrity=controlled_integrity(),
    )
    return svc, retrieval_resp


def test_empty_evidence_returns_abstain_no_evidence(tmp_path):
    """AC-05-031: empty evidence → ABSTAIN_NO_EVIDENCE, no Ollama call."""
    provider = make_mock_ollama({"response": _VALID_RESPONSE})
    retrieval_resp = make_retrieval_response([])
    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        integrity=controlled_integrity(),
    )
    resp = svc.generate("test?", retrieval_resp)
    assert resp.answer is None
    assert resp.abstention_reason == "ABSTAIN_NO_EVIDENCE"
    assert resp.citations == []
    provider.generate.assert_not_called()


def test_model_null_answer_abstains(tmp_path):
    """AC-05-032: model returns answer=null → ABSTAIN_MODEL_ABSTAINED."""
    null_resp = {"response": json.dumps({"answer": None, "citations": []})}
    svc, retrieval_resp = _make_service(null_resp, tmp_path)
    resp = svc.generate("test?", retrieval_resp)
    assert resp.answer is None
    assert resp.abstention_reason == "ABSTAIN_MODEL_ABSTAINED"


def test_model_empty_answer_abstains(tmp_path):
    """AC-05-033: model returns answer="" → ABSTAIN_MODEL_ABSTAINED."""
    empty_resp = {"response": json.dumps({"answer": "", "citations": []})}
    svc, retrieval_resp = _make_service(empty_resp, tmp_path)
    resp = svc.generate("test?", retrieval_resp)
    assert resp.answer is None
    assert resp.abstention_reason == "ABSTAIN_MODEL_ABSTAINED"


def test_schema_failure_abstains(tmp_path):
    """AC-05-034: schema failure (missing 'answer' key) → ABSTAIN_SCHEMA_FAILURE."""
    bad_resp = {"response": '{"only_field": "wrong"}'}
    svc, retrieval_resp = _make_service(bad_resp, tmp_path)
    resp = svc.generate("test?", retrieval_resp)
    assert resp.answer is None
    assert resp.abstention_reason == "ABSTAIN_SCHEMA_FAILURE"


def test_all_citations_invalid_abstains(tmp_path):
    """AC-05-035: all citation indices out of range → ABSTAIN_NO_CITATIONS."""
    bad_cit_resp = {
        "response": json.dumps({"answer": "Some answer.", "citations": [999]})
    }
    svc, retrieval_resp = _make_service(bad_cit_resp, tmp_path)
    resp = svc.generate("test?", retrieval_resp)
    assert resp.answer is None
    assert resp.abstention_reason == "ABSTAIN_NO_CITATIONS"


def test_valid_response_with_citation(tmp_path):
    """AC-05-036: valid response with citation returns non-null answer."""
    good_resp = {"response": _VALID_RESPONSE}
    svc, retrieval_resp = _make_service(good_resp, tmp_path)
    resp = svc.generate("test?", retrieval_resp)
    assert (
        resp.answer
        == "Synthetic dataset excerpt: Cedar Solar has an installed capacity of 150 MW."
    )
    assert len(resp.citations) == 1
    assert resp.abstention_reason is None


def test_citation_child_chunk_id_matches(tmp_path):
    """AC-05-037: citations[0].child_chunk_id matches prompt_items[0].child_chunk_id."""
    item = make_evidence_item(child_chunk_id="chunk-xyz")
    good_resp = {
        "response": json.dumps(
            {
                "answer": "Cedar Solar has an installed capacity of 150 MW.",
                "citations": [1],
            }
        )
    }
    provider = make_mock_ollama(good_resp)
    retrieval_resp = make_retrieval_response([item])
    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        integrity=controlled_integrity(),
    )
    resp = svc.generate("test?", retrieval_resp)
    assert len(resp.citations) == 1
    assert resp.citations[0].child_chunk_id == "chunk-xyz"


def test_stage_latencies_keys_present(tmp_path):
    """AC-05-038: stage_latencies_ms has required keys."""
    good_resp = {"response": _VALID_RESPONSE}
    svc, retrieval_resp = _make_service(good_resp, tmp_path)
    resp = svc.generate("test?", retrieval_resp)
    keys = resp.diagnostics.stage_latencies_ms
    for required_key in (
        "budget",
        "prompt_build",
        "inference",
        "parse",
        "grounding",
        "total",
    ):
        assert required_key in keys, f"Missing key: {required_key}"


def test_evidence_count_in_and_used(tmp_path):
    """AC-05-039: evidence_count_in and evidence_count_used are correct."""
    items = [
        make_evidence_item(
            child_chunk_id=f"c{i}",
            parent_chunk_id=f"parent-{i}",
            content_sha256=chr(97 + i) * 64,
        )
        for i in range(3)
    ]
    good_resp = {
        "response": json.dumps(
            {
                "answer": "Cedar Solar has an installed capacity of 150 MW.",
                "citations": [1],
            }
        )
    }
    provider = make_mock_ollama(good_resp)
    retrieval_resp = make_retrieval_response(items)
    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        integrity=controlled_integrity(),
    )
    resp = svc.generate("test?", retrieval_resp)
    assert resp.diagnostics.evidence_count_in == 3
    assert resp.diagnostics.evidence_count_used == 3


def test_content_sha256_matches_evidence_item(tmp_path):
    """AC-05-055: citations[*].content_sha256 matches EvidenceItem.content_sha256."""
    sha = "d" * 64
    item = make_evidence_item(child_chunk_id="c1", content_sha256=sha)
    good_resp = {
        "response": json.dumps(
            {
                "answer": "Cedar Solar has an installed capacity of 150 MW.",
                "citations": [1],
            }
        )
    }
    provider = make_mock_ollama(good_resp)
    retrieval_resp = make_retrieval_response([item])
    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        integrity=controlled_integrity(),
    )
    resp = svc.generate("test?", retrieval_resp)
    assert len(resp.citations) == 1
    assert resp.citations[0].content_sha256 == sha


def test_report_written_after_generate(tmp_path):
    """AC-05-040: generation report written after successful generate."""
    good_resp = {"response": _VALID_RESPONSE}
    report_dir = tmp_path / "reports"
    svc, retrieval_resp = _make_service(good_resp, tmp_path)
    svc._report_dir = report_dir
    observer_mod = __import__(
        "nrg_nexus.generation.observability",
        fromlist=["GenerationObserver"],
    )
    svc._observer = observer_mod.GenerationObserver(report_dir)
    resp = svc.generate("test?", retrieval_resp)

    run_id = resp.diagnostics.run_id
    report_path = report_dir / f"generation_{run_id}.json"
    assert report_path.exists()

def test_corrective_attempt_uses_same_evidence_and_recovers(tmp_path):
    svc, retrieval = _make_service({}, tmp_path)
    provider = svc._get_ollama()
    provider.generate.side_effect = [
        {"response": '{"answer": "Cedar Solar has 999 MW.", "citations":[1]}'},
        {"response": _VALID_RESPONSE},
    ]

    response = svc.generate("test?", retrieval)

    assert response.answer == (
        "Synthetic dataset excerpt: Cedar Solar has an installed capacity of 150 MW."
    )
    assert response.citations[0].child_chunk_id == retrieval.evidence[0].child_chunk_id
    assert provider.generate.call_count == 2
    first, second = [call.args[0] for call in provider.generate.call_args_list]
    assert first.split("Evidence:", 1)[1] == second.split("Evidence:", 1)[1]
    retry_bound = len(second.encode("utf-8")) + 4
    assert response.diagnostics.input_tokens_estimated == retry_bound
    assert not response.diagnostics.grounding_failures


def test_corrective_abstention_does_not_hide_invalid_output(tmp_path):
    svc, retrieval = _make_service({}, tmp_path)
    provider = svc._get_ollama()
    provider.generate.side_effect = [
        {"response": "invalid private output"},
        {"response": '{"answer":null,"citations":[]}'},
    ]

    response = svc.generate("test?", retrieval)

    assert provider.generate.call_count == 2
    assert response.answer is None
    assert response.citations == []
    assert response.abstention_reason == "ABSTAIN_SCHEMA_FAILURE"
    assert response.diagnostics.grounding_failures == ["ERR-GEN-003"]
    assert "invalid private output" not in response.model_dump_json()
