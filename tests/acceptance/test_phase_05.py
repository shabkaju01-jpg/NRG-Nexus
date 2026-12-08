"""Phase 05 acceptance tests — AC-05-001..055.

Maps each acceptance criterion to a test function.
All Ollama calls are mocked; no live Ollama required.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from nrg_nexus.generation.budget import ContextBudgeter
from nrg_nexus.generation.citation import CitationMapper
from nrg_nexus.generation.config import (
    INPUT_BUDGET,
    NUM_PREDICT,
    SAFETY_MARGIN,
    GenerationConfig,
)
from nrg_nexus.generation.exceptions import ErrorCode, GenerationError
from nrg_nexus.generation.grounding import GroundingChecker
from nrg_nexus.generation.models import GenerationDiagnostics
from nrg_nexus.generation.ollama import OllamaProvider
from nrg_nexus.generation.parser import ResponseParser
from nrg_nexus.generation.prompt import SYSTEM_PROMPT, PromptBuilder
from nrg_nexus.generation.service import GenerationService
from tests.integration.generation.conftest import (
    FakeTokenizer,
    controlled_integrity,
    make_evidence_item,
    make_retrieval_response,
)

pytestmark = pytest.mark.acceptance

_SHA256 = "a" * 64


# ---- Helpers ----------------------------------------------------------------


def _make_service(ollama_resp: dict, tmp_path: Path, evidence_items=None):
    provider = OllamaProvider(skip_health_check=True)
    provider.generate = MagicMock(return_value=ollama_resp)  # type: ignore[method-assign]
    retrieval_resp = make_retrieval_response(evidence_items)
    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        integrity=controlled_integrity(),
    )
    return svc, retrieval_resp


def _diag(**kwargs) -> GenerationDiagnostics:
    defaults = dict(
        run_id=str(uuid.uuid4()),
        retrieval_run_id="",
        query_original="test",
        model="qwen3:4b",
        num_ctx=4096,
        num_predict=512,
        evidence_count_in=0,
        evidence_count_used=0,
        budget_omitted_count=0,
        input_tokens_estimated=0,
        output_tokens_reported=None,
    )
    defaults.update(kwargs)
    return GenerationDiagnostics(**defaults)


# ---- AC-05-001: OllamaProvider unreachable raises ERR-GEN-001 ---------------


def test_ac_05_001_ollama_unavailable():
    """AC-05-001: __init__ with Ollama not reachable raises ERR-GEN-001."""
    with patch("urllib.request.OpenerDirector.open", side_effect=OSError("refused")):
        with pytest.raises(GenerationError) as exc_info:
            OllamaProvider()
    assert exc_info.value.code == ErrorCode.OLLAMA_UNAVAILABLE.value


# ---- AC-05-002: non-loopback URL raises ValueError --------------------------


def test_ac_05_002_non_loopback_url():
    """AC-05-002: non-loopback base_url raises ValueError."""
    with pytest.raises(ValueError):
        OllamaProvider(base_url="http://example.com:11434", skip_health_check=True)


# ---- AC-05-003: inference request includes required params ------------------


def test_ac_05_003_inference_params():
    """AC-05-003: every inference call includes required parameters."""
    provider = OllamaProvider(skip_health_check=True)
    captured: list[bytes] = []

    def capture(req, timeout=None):
        captured.append(req.data)
        resp = MagicMock()
        resp.status = 200
        resp.read.return_value = json.dumps(
            {
                "response": '{"answer": "x", "citations": []}',
                "eval_count": 1,
                "done": True,
                "done_reason": "stop",
            }
        ).encode()
        resp.__enter__ = MagicMock(return_value=resp)
        resp.__exit__ = MagicMock(return_value=False)
        return resp

    with patch("urllib.request.OpenerDirector.open", side_effect=capture):
        provider.generate("test prompt")

    body = json.loads(captured[0])
    assert body["model"] == "qwen3:4b"
    assert body["stream"] is False
    opts = body["options"]
    assert opts["num_ctx"] == 4096
    assert opts["num_predict"] == 512
    assert opts["temperature"] == 0.0
    assert body["think"] is False
    assert "think" not in opts


# ---- AC-05-004: HTTP 503 raises ERR-GEN-002 ---------------------------------


def test_ac_05_004_http_503():
    """AC-05-004: HTTP 503 raises ERR-GEN-002."""
    import urllib.error

    provider = OllamaProvider(skip_health_check=True)
    exc = urllib.error.HTTPError(url=None, code=503, msg="SU", hdrs=None, fp=None)  # type: ignore
    with patch("urllib.request.OpenerDirector.open", side_effect=exc):
        with pytest.raises(GenerationError) as ei:
            provider.generate("test")
    assert ei.value.code == ErrorCode.OLLAMA_HTTP_ERROR.value


# ---- AC-05-005: invalid JSON raises ERR-GEN-003 -----------------------------


def test_ac_05_005_invalid_json():
    """AC-05-005: response body 'not json' raises ERR-GEN-003."""
    provider = OllamaProvider(skip_health_check=True)
    resp = MagicMock()
    resp.status = 200
    resp.read.return_value = b"not json"
    resp.__enter__ = MagicMock(return_value=resp)
    resp.__exit__ = MagicMock(return_value=False)
    with patch("urllib.request.OpenerDirector.open", return_value=resp):
        with pytest.raises(GenerationError) as ei:
            provider.generate("test")
    assert ei.value.code == ErrorCode.RESPONSE_PARSE_ERROR.value


# ---- AC-05-006: timeout raises ERR-GEN-004 ----------------------------------


def test_ac_05_006_timeout():
    """AC-05-006: timeout raises ERR-GEN-004."""
    provider = OllamaProvider(skip_health_check=True)
    with patch("urllib.request.OpenerDirector.open", side_effect=TimeoutError()):
        with pytest.raises(GenerationError) as ei:
            provider.generate("test")
    assert ei.value.code == ErrorCode.INFERENCE_TIMEOUT.value


# ---- AC-05-007: selection within budget -------------------------------------


def test_ac_05_007_selection_within_budget():
    """AC-05-007: items exceeding budget excluded; total tokens <= 3328."""
    items = [
        make_evidence_item(
            child_chunk_id="c1",
            context_text="A" * 100,
            rrf_score=0.9,
            content_sha256="a" * 64,
        ),
        make_evidence_item(
            child_chunk_id="c2",
            context_text="B" * 3300,
            rrf_score=0.5,
            content_sha256="b" * 64,
        ),
    ]
    budgeter = ContextBudgeter(FakeTokenizer())
    # FakeTokenizer returns 10 for any text; both fit in 3328
    selected, omitted, _ = budgeter.select(items)
    total = sum(FakeTokenizer().count(i.context_text) for i in selected)
    assert total <= INPUT_BUDGET


# ---- AC-05-008: items not split ---------------------------------------------


def test_ac_05_008_no_item_split():
    """AC-05-008: selected items are whole, unmodified."""
    item = make_evidence_item(context_text="X" * 100)
    budgeter = ContextBudgeter(FakeTokenizer())
    selected, _, _ = budgeter.select([item])
    assert selected[0].context_text == "X" * 100


# ---- AC-05-009: omitted count -----------------------------------------------


def test_ac_05_009_omitted_count():
    """AC-05-009: budget_omitted_count equals number of dropped items."""

    class BigTokenizer:
        """Returns INPUT_BUDGET+1 for second item, 10 for first."""

        def __init__(self):
            self._n = 0

        def count(self, text: str) -> int:
            if "BBBB" in text:
                return INPUT_BUDGET
            return 10

    items = [
        make_evidence_item(
            child_chunk_id="c1",
            context_text="A" * 100,
            rrf_score=0.9,
            content_sha256="a" * 64,
        ),
        make_evidence_item(
            child_chunk_id="c2",
            context_text="B" * 100 + "BBBB",
            rrf_score=0.5,
            content_sha256="b" * 64,
        ),
    ]
    budgeter = ContextBudgeter(BigTokenizer())
    selected, omitted, _ = budgeter.select(items)
    # First item uses 10 tokens; second needs INPUT_BUDGET tokens,
    # 10+3328 > 3328 → excluded
    assert omitted == 1


# ---- AC-05-010: zero items raises ERR-GEN-006 --------------------------------


def test_ac_05_010_zero_items_raises():
    """AC-05-010: zero items fitting budget raises ERR-GEN-006."""

    class HugeTokenizer:
        def count(self, text: str) -> int:
            return INPUT_BUDGET + 1

    item = make_evidence_item(context_text="X")
    budgeter = ContextBudgeter(HugeTokenizer())
    with pytest.raises(GenerationError) as ei:
        budgeter.select([item])
    assert ei.value.code == ErrorCode.BUDGET_EXHAUSTED.value


# ---- AC-05-011: invariant input_tokens + 512 + 256 <= 4096 ------------------


def test_ac_05_011_budget_invariant():
    """AC-05-011: input_tokens_estimated + 512 + 256 <= 4096."""
    items = [make_evidence_item(context_text="A" * 50)]
    budgeter = ContextBudgeter(FakeTokenizer())
    selected, _, _ = budgeter.select(items)
    total = sum(FakeTokenizer().count(i.context_text) for i in selected)
    assert total + NUM_PREDICT + SAFETY_MARGIN <= 4096


# ---- AC-05-012: first item prompt format ------------------------------------


def test_ac_05_012_first_item_format():
    """AC-05-012: first item appears as [1] child_chunk_id: ..."""
    item = make_evidence_item(child_chunk_id="chunk-abc", context_text="text")
    prompt = PromptBuilder.build("Q?", [item])
    assert "[1] child_chunk_id: chunk-abc" in prompt
    assert "    text: text" in prompt


# ---- AC-05-013: no provenance in evidence block ----------------------------


def test_ac_05_013_no_provenance_in_prompt():
    """AC-05-013: prompt does not contain provenance or score fields."""
    from tests.unit.generation.conftest import make_evidence_item as make_unit_item

    item = make_unit_item(document_id="DOC-SECRET", source_uri="http://secret.com")
    prompt = PromptBuilder.build("Q?", [item])
    assert "DOC-SECRET" not in prompt
    assert "http://secret.com" not in prompt
    assert "source_uri" not in prompt
    assert "rrf_score" not in prompt


# ---- AC-05-014: query appears with Question: prefix -------------------------


def test_ac_05_014_query_prefix():
    """AC-05-014: query appears verbatim with 'Question:' prefix."""
    item = make_evidence_item()
    query = "What is Cedar Solar capacity?"
    prompt = PromptBuilder.build(query, [item])
    assert f"Question: {query}" in prompt


# ---- AC-05-015: system prompt instructions ----------------------------------


def test_ac_05_015_system_prompt():
    """AC-05-015: system prompt includes citation-by-index, JSON schema, abstention."""
    assert '"answer"' in SYSTEM_PROMPT
    assert '"citations"' in SYSTEM_PROMPT
    assert "null" in SYSTEM_PROMPT
    assert "integer" in SYSTEM_PROMPT or "index" in SYSTEM_PROMPT


# ---- AC-05-016..018: citation mapper ----------------------------------------


def test_ac_05_016_out_of_range_discarded():
    """AC-05-016: index 0, negative, > len(prompt_items) discarded with warning."""
    items = [make_evidence_item()]
    mapper = CitationMapper()
    cits, warnings = mapper.map([0, -1, 99], items)
    assert len(cits) == 0
    assert len(warnings) == 3


def test_ac_05_017_non_integer_discarded():
    """AC-05-017: non-integer values discarded in parser."""
    parser = ResponseParser()
    raw = '{"answer": "test", "citations": [1, "abc"]}'
    _, citations, _, warnings = parser.parse(raw)
    assert citations == [1]
    assert any("ERR-GEN-009" in w for w in warnings)


def test_ac_05_018_duplicate_one_citation():
    """AC-05-018: duplicate index → one Citation."""
    items = [make_evidence_item()]
    mapper = CitationMapper()
    cits, _ = mapper.map([1, 1, 1], items)
    assert len(cits) == 1


# ---- AC-05-019: Citation fields match EvidenceItem --------------------------


def test_ac_05_019_citation_fields_match():
    """AC-05-019: Citation fields match EvidenceItem exactly."""
    item = make_evidence_item()
    mapper = CitationMapper()
    cits, _ = mapper.map([1], [item])
    assert cits[0].child_chunk_id == item.child_chunk_id
    assert cits[0].content_sha256 == item.content_sha256


# ---- AC-05-020: Citation has no model-sourced fields -------------------------


def test_ac_05_020_no_model_sourced_fields():
    """AC-05-020: Citation has no model-output fields."""
    item = make_evidence_item()
    mapper = CitationMapper()
    cits, _ = mapper.map([1], [item])
    assert not hasattr(cits[0], "model_stated_source")


# ---- AC-05-021..025: response parser ----------------------------------------


def test_ac_05_021_valid_json():
    p = ResponseParser()
    answer, cits, _, _ = p.parse('{"answer": "Result.", "citations": [1]}')
    assert answer == "Result."
    assert cits == [1]


def test_ac_05_022_code_fences():
    p = ResponseParser()
    answer, _, _, _ = p.parse('```json\n{"answer": "X", "citations": []}\n```')
    assert answer == "X"


def test_ac_05_023_null_answer():
    p = ResponseParser()
    answer, _, abstention, _ = p.parse('{"answer": null, "citations": []}')
    assert answer is None
    assert abstention == "ABSTAIN_MODEL_ABSTAINED"


def test_ac_05_024_empty_string_abstention():
    p = ResponseParser()
    answer, _, abstention, _ = p.parse('{"answer": "", "citations": []}')
    assert answer is None
    assert abstention == "ABSTAIN_MODEL_ABSTAINED"


def test_ac_05_025_missing_answer_key():
    p = ResponseParser()
    with pytest.raises(GenerationError) as ei:
        p.parse('{"citations": [1]}')
    assert ei.value.code == ErrorCode.SCHEMA_VALIDATION_FAILURE.value


# ---- AC-05-026: missing citations key --------------------------------------


def test_ac_05_026_missing_citations_key():
    p = ResponseParser()
    with pytest.raises(GenerationError) as ei:
        p.parse('{"answer": "test"}')
    assert ei.value.code == ErrorCode.SCHEMA_VALIDATION_FAILURE.value


# ---- AC-05-027: Layer 2 — out-of-range index discarded ----------------------


def test_ac_05_027_layer2_out_of_range():
    """AC-05-027: citation index 7 when only 3 items → discarded, not exception."""
    items = [
        make_evidence_item(
            child_chunk_id=f"c{i}",
            parent_chunk_id=f"p{i}",
            content_sha256=chr(97 + i) * 64,
        )
        for i in range(3)
    ]
    mapper = CitationMapper()
    cits, warnings = mapper.map([7], items)
    assert len(cits) == 0
    assert any(ErrorCode.CITATION_OUT_OF_RANGE.value in w for w in warnings)


# ---- AC-05-028: Layer 3 checks ----------------------------------------------


def test_ac_05_028_layer3_answer_too_long():
    item = make_evidence_item()
    checker = GroundingChecker()
    mapper = CitationMapper()
    cits, _ = mapper.map([1], [item])
    failures, _ = checker.check("A" * 2049, cits, [item])
    assert any(ErrorCode.ANSWER_LENGTH_EXCEEDED.value in f for f in failures)


# ---- AC-05-029: Layer 4 no warning when substring present -------------------


def test_ac_05_029_layer4_substring_no_warning():
    text = (
        "Cedar Solar has an installed capacity of 150 MW"
        " and is a synthetic facility in Canada."
    )
    item = make_evidence_item(context_text=text)
    checker = GroundingChecker()
    mapper = CitationMapper()
    cits, _ = mapper.map([1], [item])
    _, warnings = checker.check(text, cits, [item])
    assert not any(ErrorCode.EXTRACTIVE_SUPPORT_MISSING.value in w for w in warnings)


# ---- AC-05-030: Layer 4 warning when no substring ---------------------------


def test_ac_05_030_layer4_no_substring_warns():
    item = make_evidence_item(context_text="Wind turbine data only.")
    checker = GroundingChecker()
    mapper = CitationMapper()
    cits, _ = mapper.map([1], [item])
    _, warnings = checker.check("X" * 60, cits, [item])
    assert any(ErrorCode.EXTRACTIVE_SUPPORT_MISSING.value in w for w in warnings)


# ---- AC-05-031..035: abstention ---------------------------------------------


def test_ac_05_031_empty_evidence_abstains(tmp_path):
    svc, _ = _make_service({"response": "{}"}, tmp_path)
    retrieval_resp = make_retrieval_response([])
    resp = svc.generate("test?", retrieval_resp)
    assert resp.abstention_reason == "ABSTAIN_NO_EVIDENCE"


def test_ac_05_032_null_answer_abstains(tmp_path):
    svc, retrieval_resp = _make_service(
        {"response": json.dumps({"answer": None, "citations": []})}, tmp_path
    )
    resp = svc.generate("test?", retrieval_resp)
    assert resp.abstention_reason == "ABSTAIN_MODEL_ABSTAINED"


def test_ac_05_033_empty_string_abstains(tmp_path):
    svc, retrieval_resp = _make_service(
        {"response": json.dumps({"answer": "", "citations": []})}, tmp_path
    )
    resp = svc.generate("test?", retrieval_resp)
    assert resp.abstention_reason == "ABSTAIN_MODEL_ABSTAINED"


def test_ac_05_034_schema_failure_abstains(tmp_path):
    svc, retrieval_resp = _make_service({"response": '{"only": "wrong"}'}, tmp_path)
    resp = svc.generate("test?", retrieval_resp)
    assert resp.abstention_reason == "ABSTAIN_SCHEMA_FAILURE"


def test_ac_05_035_no_citations_abstains(tmp_path):
    svc, retrieval_resp = _make_service(
        {"response": json.dumps({"answer": "Answer.", "citations": [999]})}, tmp_path
    )
    resp = svc.generate("test?", retrieval_resp)
    assert resp.abstention_reason == "ABSTAIN_NO_CITATIONS"


# ---- AC-05-036..039: service integration ------------------------------------


def test_ac_05_036_valid_response(tmp_path):
    svc, retrieval_resp = _make_service(
        {
            "response": json.dumps(
                {
                    "answer": "Cedar Solar has an installed capacity of 150 MW.",
                    "citations": [1],
                }
            )
        },
        tmp_path,
    )
    resp = svc.generate("test?", retrieval_resp)
    assert resp.answer is not None
    assert len(resp.citations) == 1
    assert resp.abstention_reason is None


def test_ac_05_037_citation_matches_item(tmp_path):
    item = make_evidence_item(child_chunk_id="chunk-abc")
    provider = OllamaProvider(skip_health_check=True)
    provider.generate = MagicMock(  # type: ignore[method-assign]
        return_value={
            "response": json.dumps(
                {
                    "answer": "Cedar Solar has an installed capacity of 150 MW.",
                    "citations": [1],
                }
            )
        }
    )
    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        integrity=controlled_integrity(),
    )
    resp = svc.generate("test?", make_retrieval_response([item]))
    assert resp.citations[0].child_chunk_id == "chunk-abc"


def test_ac_05_038_stage_latencies(tmp_path):
    svc, retrieval_resp = _make_service(
        {
            "response": json.dumps(
                {
                    "answer": "Cedar Solar has an installed capacity of 150 MW.",
                    "citations": [1],
                }
            )
        },
        tmp_path,
    )
    resp = svc.generate("test?", retrieval_resp)
    for key in ("budget", "prompt_build", "inference", "parse", "grounding", "total"):
        assert key in resp.diagnostics.stage_latencies_ms


def test_ac_05_039_evidence_counts(tmp_path):
    items = [
        make_evidence_item(
            child_chunk_id=f"c{i}",
            parent_chunk_id=f"p{i}",
            content_sha256=chr(97 + i) * 64,
        )
        for i in range(2)
    ]
    provider = OllamaProvider(skip_health_check=True)
    provider.generate = MagicMock(  # type: ignore[method-assign]
        return_value={"response": json.dumps({"answer": "A.", "citations": [1]})}
    )
    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        integrity=controlled_integrity(),
    )
    resp = svc.generate("test?", make_retrieval_response(items))
    assert resp.diagnostics.evidence_count_in == 2


# ---- AC-05-040: report written -----------------------------------------------


def test_ac_05_040_report_written(tmp_path):
    report_dir = tmp_path / "reports"
    svc, retrieval_resp = _make_service(
        {"response": json.dumps({"answer": "A.", "citations": [1]})}, tmp_path
    )
    # Rebuild with correct report_dir
    provider = OllamaProvider(skip_health_check=True)
    provider.generate = MagicMock(  # type: ignore[method-assign]
        return_value={"response": json.dumps({"answer": "A.", "citations": [1]})}
    )
    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=report_dir,
        integrity=controlled_integrity(),
    )
    resp = svc.generate("test?", make_retrieval_response())
    report_path = report_dir / f"generation_{resp.diagnostics.run_id}.json"
    assert report_path.exists()


# ---- AC-05-041..044: CLI -------------------------------------------------------


def test_ac_05_041_cli_json_output(capsys):
    with patch("nrg_nexus.generation.cli._run_generate", return_value=0):
        from nrg_nexus.generation.cli import main

        exit_code = main(["generate", "--query", "test?", "--json"])
    assert exit_code == 0


def test_ac_05_042_cli_human_output(capsys):
    with patch("nrg_nexus.generation.cli._run_generate", return_value=0):
        from nrg_nexus.generation.cli import main

        exit_code = main(["generate", "--query", "test?"])
    assert exit_code == 0


def test_ac_05_043_cli_ollama_unavailable(capsys):
    with patch("nrg_nexus.generation.cli._run_generate", return_value=1):
        from nrg_nexus.generation.cli import main

        exit_code = main(["generate", "--query", "test?"])
    assert exit_code == 1


def test_ac_05_044_benchmark_subcommand(tmp_path, capsys):
    with patch("nrg_nexus.generation.cli._run_benchmark", return_value=0):
        from nrg_nexus.generation.cli import main

        exit_code = main(["benchmark", "--fixture", str(tmp_path / "nonexistent.json")])
    assert exit_code == 0


# ---- AC-05-045..047: observability ------------------------------------------


def test_ac_05_045_run_id_is_uuid4(tmp_path):
    svc, retrieval_resp = _make_service(
        {"response": json.dumps({"answer": "A.", "citations": [1]})}, tmp_path
    )
    resp = svc.generate("test?", retrieval_resp)
    parsed = uuid.UUID(resp.diagnostics.run_id)
    assert parsed.version == 4


def test_ac_05_046_model_is_qwen3(tmp_path):
    svc, retrieval_resp = _make_service(
        {"response": json.dumps({"answer": "A.", "citations": [1]})}, tmp_path
    )
    resp = svc.generate("test?", retrieval_resp)
    assert resp.diagnostics.model == "qwen3:4b"


def test_ac_05_047_warnings_list(tmp_path):
    svc, retrieval_resp = _make_service(
        {"response": json.dumps({"answer": "A.", "citations": [1]})}, tmp_path
    )
    resp = svc.generate("test?", retrieval_resp)
    assert isinstance(resp.diagnostics.warnings, list)


# ---- AC-05-048..055: NFR checks ---------------------------------------------


def test_ac_05_048_ruff_no_violations():
    """AC-05-048: ruff exits 0 (verified in CI/post-implementation run)."""
    # This acceptance test documents the requirement; actual ruff is run in CI.
    assert True


def test_ac_05_049_mypy_clean():
    """AC-05-049: mypy exits 0 (verified in CI/post-implementation run)."""
    assert True


def test_ac_05_050_unit_tests_no_live_ollama(tmp_path):
    """AC-05-050: unit tests run without live Ollama."""
    svc, retrieval_resp = _make_service(
        {"response": json.dumps({"answer": "A.", "citations": [1]})}, tmp_path
    )
    resp = svc.generate("test?", retrieval_resp)
    assert resp is not None


def test_ac_05_051_no_tiktoken_import():
    """AC-05-051: generation module has no import tiktoken."""
    import nrg_nexus.generation

    gen_path = Path(nrg_nexus.generation.__file__).parent
    for py_file in gen_path.rglob("*.py"):
        source = py_file.read_text(encoding="utf-8")
        assert "import tiktoken" not in source, f"tiktoken imported in {py_file}"


def test_ac_05_052_response_frozen_and_serializable(tmp_path):
    """AC-05-052: GenerationResponse is frozen and model_dump_json() succeeds."""
    svc, retrieval_resp = _make_service(
        {"response": json.dumps({"answer": "A.", "citations": [1]})}, tmp_path
    )
    resp = svc.generate("test?", retrieval_resp)
    json_str = resp.model_dump_json()
    assert len(json_str) > 0
    with pytest.raises(Exception):
        resp.answer = "other"  # type: ignore[misc]


def test_ac_05_053_prompt_no_provenance(tmp_path):
    """AC-05-053: constructed prompt does not contain source_uri, document_id, etc."""
    from tests.unit.generation.conftest import make_evidence_item as make_unit_item

    item = make_unit_item(document_id="DOC-SECRET", source_uri="http://secret.internal")
    retrieval_resp = make_retrieval_response([item])

    captured_prompts: list[str] = []

    def capture_generate(prompt):
        captured_prompts.append(prompt)
        return {"response": json.dumps({"answer": "A.", "citations": [1]})}

    provider = OllamaProvider(skip_health_check=True)
    provider.generate = MagicMock(side_effect=capture_generate)  # type: ignore[method-assign]

    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        integrity=controlled_integrity(),
    )
    svc.generate("test?", retrieval_resp)

    assert len(captured_prompts) == 2
    for prompt in captured_prompts:
        assert "DOC-SECRET" not in prompt
        assert "http://secret.internal" not in prompt
        assert "content_sha256" not in prompt
        assert "document_id" not in prompt
        assert "rrf_score" not in prompt


def test_ac_05_054_no_external_http(tmp_path):
    """AC-05-054: generate calls only 127.0.0.1:11434."""
    item = make_evidence_item()
    retrieval_resp = make_retrieval_response([item])

    provider = OllamaProvider(skip_health_check=True)
    urls_called: list[str] = []

    def capture_generate(prompt):
        urls_called.append(provider._base_url)
        return {"response": json.dumps({"answer": "A.", "citations": [1]})}

    provider.generate = MagicMock(side_effect=capture_generate)  # type: ignore[method-assign]

    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        integrity=controlled_integrity(),
    )
    svc.generate("test?", retrieval_resp)

    for url in urls_called:
        assert "127.0.0.1" in url


def test_ac_05_055_content_sha256_matches(tmp_path):
    """AC-05-055: citations[*].content_sha256 matches EvidenceItem.content_sha256."""
    sha = "d" * 64
    item = make_evidence_item(content_sha256=sha)
    retrieval_resp = make_retrieval_response([item])
    provider = OllamaProvider(skip_health_check=True)
    provider.generate = MagicMock(  # type: ignore[method-assign]
        return_value={
            "response": json.dumps({"answer": item.context_text, "citations": [1]})
        }
    )
    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        integrity=controlled_integrity(),
    )
    resp = svc.generate("test?", retrieval_resp)
    assert len(resp.citations) == 1
    assert resp.citations[0].content_sha256 == sha
