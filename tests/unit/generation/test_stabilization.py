"""Focused checks for the supplemental generation safeguards."""

import io
import json
from unittest.mock import MagicMock, Mock

import pytest

from nrg_nexus.generation.budget import select_prompt
from nrg_nexus.generation.citation import CitationMapper
from nrg_nexus.generation.config import INPUT_BUDGET, GenerationConfig
from nrg_nexus.generation.exceptions import ErrorCode, GenerationError
from nrg_nexus.generation.grounding import GroundingChecker
from nrg_nexus.generation.ollama import OllamaProvider
from nrg_nexus.generation.parser import ResponseParser
from nrg_nexus.generation.providers.ollama import OllamaProvider as LegacyProvider

from .conftest import make_evidence_item

_AVAILABILITY_DEFINITION = (
    "Published electricity available for use in MWh, not direct customer demand."
)


def test_prompt_budget_boundary_with_unicode_and_long_identifier():
    item = make_evidence_item(child_chunk_id="x" * 300, context_text="水" * 200)
    selected, _, used, _ = select_prompt("How much?", [item], GenerationConfig())
    assert selected == [item]
    exact = item.model_copy(
        update={"context_text": item.context_text + "x" * (INPUT_BUDGET - used)}
    )
    assert select_prompt("How much?", [exact], GenerationConfig())[2] == INPUT_BUDGET
    with pytest.raises(GenerationError, match=ErrorCode.BUDGET_EXHAUSTED):
        select_prompt("How much?x", [exact], GenerationConfig())


def test_duplicate_and_oversized_contexts_are_omitted():
    item = make_evidence_item(context_text="Cedar Solar has 150 MW of capacity.")
    duplicate = item.model_copy(update={"child_chunk_id": "duplicate"})
    oversized = item.model_copy(
        update={"child_chunk_id": "oversized", "context_text": "x" * INPUT_BUDGET}
    )
    selected, prompt, _, deduplicated = select_prompt(
        "How much?", [item, duplicate, oversized], GenerationConfig()
    )
    assert selected == [item]
    assert deduplicated == 1
    assert "oversized" not in prompt
    assert prompt.count(item.context_text) == 1


@pytest.mark.parametrize(
    "answer,supported",
    [
        ("Cedar Solar has 150 MW of capacity.", True),
        ("Cedar Solar has 150 MWh of capacity.", False),
        ("Cedar Solar has 140 MW of capacity.", False),
        ("Cedar Solar has 150 MW of capacity. It opened in 2020.", False),
        ("Cedar Solar is a public utility.", False),
    ],
)
def test_material_claim_requires_complete_cited_extract(answer, supported):
    item = make_evidence_item(context_text="Cedar Solar has 150 MW of capacity.")
    citations, _ = CitationMapper().map([1], [item])
    failures, _ = GroundingChecker().check(answer, citations, [item])
    assert (ErrorCode.FACTUAL_SUPPORT_MISSING not in failures) is supported


@pytest.mark.parametrize(
    "answer,supported",
    [
        (_AVAILABILITY_DEFINITION, True),
        ("Published electricity available for use in MWh.", False),
        (_AVAILABILITY_DEFINITION.replace("MWh", "MW"), False),
    ],
)
def test_markdown_table_definition_requires_exact_complete_cell(answer, supported):
    item = make_evidence_item(
        context_text=(
            "| field | type | definition |\n"
            f"| availability_mwh | numeric | {_AVAILABILITY_DEFINITION} |"
        )
    )
    citations, _ = CitationMapper().map([1], [item])
    failures, _ = GroundingChecker().check(answer, citations, [item])
    assert (ErrorCode.FACTUAL_SUPPORT_MISSING not in failures) is supported


def test_model_controlled_warnings_do_not_disclose_payloads():
    _, citations, _, warnings = ResponseParser().parse(
        '{"answer":"answer","citations":[1,1.0,"secret"],"secret":"payload"}'
    )
    assert citations == [1]
    assert len(warnings) == 3
    assert all("secret" not in warning for warning in warnings)


def test_outbound_payload_disables_thinking_at_top_level():
    provider = OllamaProvider(skip_health_check=True)
    response = Mock()
    response.status = 200
    response.read = io.BytesIO(
        b'{"done":true,"done_reason":"stop","eval_count":5,"response":"{}"}'
    ).read
    opener = MagicMock()
    opener.open.return_value.__enter__.return_value = response
    provider._opener = opener

    assert provider.generate("controlled placeholder")["eval_count"] == 5
    request = opener.open.call_args.args[0]
    assert request.full_url == "http://127.0.0.1:11434/api/generate"
    payload = json.loads(request.data)
    assert payload["think"] is False
    assert "think" not in payload["options"]
    assert payload["stream"] is False and payload["raw"] is True
    assert payload["format"]["required"] == ["answer", "citations"]
    assert payload["format"]["additionalProperties"] is False
    assert LegacyProvider is OllamaProvider


def test_ollama_reads_at_most_one_byte_beyond_response_limit():
    provider = OllamaProvider(skip_health_check=True)
    opener = MagicMock()
    response = opener.open.return_value.__enter__.return_value
    response.status = 200
    response.read.return_value = b"x" * (64 * 1024 + 1)
    provider._opener = opener

    with pytest.raises(GenerationError, match="Ollama response too large"):
        provider.generate("controlled placeholder")
    response.read.assert_called_once_with(64 * 1024 + 1)


@pytest.mark.parametrize(
    "base_url",
    [
        "http://localhost:11434",
        "http://127.0.0.1:11434@external.invalid",
        "http://127.0.0.1:11435",
    ],
)
def test_provider_rejects_noncanonical_authority(base_url):
    with pytest.raises(ValueError, match="ERR-GEN-016"):
        OllamaProvider(base_url=base_url, skip_health_check=True)
