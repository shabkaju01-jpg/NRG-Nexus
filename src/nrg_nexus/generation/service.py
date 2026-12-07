"""Generation service — top-level orchestrator for grounded generation.

Pipeline:
1. Validate request
2. Early-exit on empty evidence (ABSTAIN_NO_EVIDENCE, FR-05-002)
3. Budget: select evidence items within 3328 tokens
4. Prompt: build from selected items
5. Ollama: call generate
6. Parse: extract JSON (Layer 1 schema check)
7. Citations: map indices from application state (Layer 2)
8. Grounding: Layers 3 and 4
9. Abstention decision
10. Observability: write report
11. Return GenerationResponse

Privacy: never store query text, full prompts, or document contents in
instance state (NFR-05-011).
"""
from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any

from nrg_nexus.retrieval.models import RetrievalResponse

from .budget import ContextBudgeter
from .citation import CitationMapper
from .config import GenerationConfig
from .exceptions import ErrorCode, GenerationError
from .grounding import GroundingChecker
from .models import Citation, GenerationDiagnostics, GenerationResponse
from .observability import GenerationObserver
from .ollama import OllamaProvider
from .parser import ResponseParser
from .prompt import PromptBuilder

_ABSTAIN_NO_EVIDENCE = "ABSTAIN_NO_EVIDENCE"
_ABSTAIN_MODEL_ABSTAINED = "ABSTAIN_MODEL_ABSTAINED"
_ABSTAIN_SCHEMA_FAILURE = "ABSTAIN_SCHEMA_FAILURE"
_ABSTAIN_NO_CITATIONS = "ABSTAIN_NO_CITATIONS"


class GenerationService:
    """Orchestrate the full grounded generation pipeline.

    Dependencies are injected for testability (all Ollama calls are mocked
    in unit tests — NFR-05-010).
    """

    def __init__(
        self,
        config: GenerationConfig | None = None,
        ollama_provider: OllamaProvider | None = None,
        report_dir: Path | str = Path("data/reports/generation"),
        tokenizer: Any = None,
    ) -> None:
        self._config = config or GenerationConfig()
        self._ollama = ollama_provider  # injected; built lazily if None
        self._report_dir = Path(report_dir)
        self._tokenizer = tokenizer  # injected; built lazily if None

    def _get_tokenizer(self) -> Any:
        if self._tokenizer is not None:
            return self._tokenizer
        from nrg_nexus.indexing.config import EmbeddingConfig
        from nrg_nexus.indexing.embeddings.sentence_transformer import (
            SnapshotTokenizer,
            model_snapshot,
        )
        config = EmbeddingConfig()
        snapshot = model_snapshot(config)
        tok = SnapshotTokenizer(snapshot)
        self._tokenizer = tok
        return tok

    def _get_ollama(self) -> OllamaProvider:
        if self._ollama is not None:
            return self._ollama
        self._ollama = OllamaProvider(config=self._config)
        return self._ollama

    def generate(
        self,
        query: str,
        retrieval_response: RetrievalResponse,
    ) -> GenerationResponse:
        """Run the full generation pipeline.

        Args:
            query: User question string.
            retrieval_response: Phase 04 RetrievalResponse.

        Returns:
            GenerationResponse with answer (or abstention) and citations.
        """
        t_total = time.perf_counter()
        run_id = str(uuid.uuid4())
        stage_latencies: dict[str, float] = {}
        warnings: list[str] = []
        grounding_failures: list[str] = []

        retrieval_run_id = ""
        try:
            retrieval_run_id = retrieval_response.diagnostics.run_id
        except AttributeError:
            warnings.append(f"{ErrorCode.RETRIEVAL_RUN_MISSING.value}: retrieval response has no run_id")

        evidence_count_in = len(retrieval_response.evidence)

        observer = GenerationObserver(self._report_dir)

        # -- Step 1: Early-exit on empty evidence (FR-05-002) --
        if evidence_count_in == 0:
            diag = GenerationDiagnostics(
                run_id=run_id,
                retrieval_run_id=retrieval_run_id,
                query_original=query,
                model=self._config.model,
                num_ctx=self._config.num_ctx,
                num_predict=self._config.num_predict,
                evidence_count_in=0,
                evidence_count_used=0,
                budget_omitted_count=0,
                input_tokens_estimated=0,
                output_tokens_reported=None,
                stage_latencies_ms={"total": 0.0},
                grounding_failures=[],
                warnings=warnings,
                abstention_reason=_ABSTAIN_NO_EVIDENCE,
            )
            resp = GenerationResponse(
                query=query,
                answer=None,
                citations=[],
                abstention_reason=_ABSTAIN_NO_EVIDENCE,
                diagnostics=diag,
            )
            observer.record(resp)
            return resp

        # -- Step 2: Budget selection --
        t0 = time.perf_counter()
        tokenizer = self._get_tokenizer()
        budgeter = ContextBudgeter(tokenizer)
        try:
            selected_items, omitted_count, budget_warnings = budgeter.select(
                list(retrieval_response.evidence)
            )
        except GenerationError:
            # ERR-GEN-006: zero items fit
            raise
        stage_latencies["budget"] = (time.perf_counter() - t0) * 1000
        warnings.extend(budget_warnings)

        evidence_count_used = len(selected_items)
        input_tokens = sum(
            tokenizer.count(item.context_text) for item in selected_items
        )

        # -- Step 3: Prompt building --
        t0 = time.perf_counter()
        prompt = PromptBuilder.build(query, selected_items)
        stage_latencies["prompt_build"] = (time.perf_counter() - t0) * 1000

        # -- Step 4: Ollama call --
        t0 = time.perf_counter()
        raw_response = self._get_ollama().generate(prompt)
        stage_latencies["inference"] = (time.perf_counter() - t0) * 1000

        # Extract response text and output token count
        response_text: str = raw_response.get("response", "")
        output_tokens: int | None = raw_response.get("eval_count")

        # -- Step 5: Parse structured output (Layer 1) --
        t0 = time.perf_counter()
        parse_error: GenerationError | None = None
        answer: str | None = None
        raw_citations: list[int] = []
        abstention_reason: str | None = None
        parse_warnings: list[str] = []

        try:
            parser = ResponseParser()
            answer, raw_citations, abstention_reason, parse_warnings = parser.parse(
                response_text
            )
            warnings.extend(parse_warnings)
        except GenerationError as exc:
            if exc.code in (
                ErrorCode.SCHEMA_VALIDATION_FAILURE.value,
                ErrorCode.RESPONSE_PARSE_ERROR.value,
            ):
                parse_error = exc
                grounding_failures.append(str(exc.code))
                abstention_reason = _ABSTAIN_SCHEMA_FAILURE
                answer = None
                raw_citations = []
            else:
                raise
        stage_latencies["parse"] = (time.perf_counter() - t0) * 1000

        # -- Step 6: Citation mapping (Layer 2) --
        citations: list[Citation] = []
        if parse_error is None and answer is not None:
            mapper = CitationMapper()
            citations, cit_warnings = mapper.map(raw_citations, selected_items)
            warnings.extend(cit_warnings)
            # Count discarded citation entries
            discarded = len(raw_citations) - len(
                [c for i, c in enumerate(citations)]
            )

        # -- Step 7: Grounding Layers 3 and 4 --
        t0 = time.perf_counter()
        if parse_error is None:
            checker = GroundingChecker()
            layer_failures, layer_warnings = checker.check(
                answer, citations, selected_items
            )
            grounding_failures.extend(layer_failures)
            warnings.extend(layer_warnings)

            # Decide abstention from grounding
            if answer is not None and len(citations) == 0:
                abstention_reason = _ABSTAIN_NO_CITATIONS
                answer = None
                citations = []
        stage_latencies["grounding"] = (time.perf_counter() - t0) * 1000

        stage_latencies["total"] = (time.perf_counter() - t_total) * 1000

        # -- Step 8: Build diagnostics and response --
        if omitted_count > 0:
            warnings_check = any("Budget:" in w for w in warnings)
            # already added by budgeter

        diag = GenerationDiagnostics(
            run_id=run_id,
            retrieval_run_id=retrieval_run_id,
            query_original=query,
            model=self._config.model,
            num_ctx=self._config.num_ctx,
            num_predict=self._config.num_predict,
            evidence_count_in=evidence_count_in,
            evidence_count_used=evidence_count_used,
            budget_omitted_count=omitted_count,
            input_tokens_estimated=input_tokens,
            output_tokens_reported=output_tokens,
            stage_latencies_ms=stage_latencies,
            grounding_failures=grounding_failures,
            warnings=warnings,
            abstention_reason=abstention_reason,
        )

        resp = GenerationResponse(
            query=query,
            answer=answer,
            citations=citations,
            abstention_reason=abstention_reason,
            diagnostics=diag,
        )

        # -- Step 9: Observability report --
        observer.record(resp)

        return resp
