"""Response parser — structured output extraction and Layer 1 schema validation.

Extracts the first valid JSON object from model output, strips markdown code
fences, validates schema (Layer 1), and handles abstention cases.
"""

from __future__ import annotations

import json
import re

from .exceptions import ErrorCode, GenerationError

# Abstention signals
_ABSTAIN_MODEL_ABSTAINED = "ABSTAIN_MODEL_ABSTAINED"

# Regex to strip markdown code fences (```json ... ``` or ``` ... ```)
_CODE_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


def _extract_json_object(text: str) -> str:
    """Extract the first JSON object from text, stripping code fences."""
    # Strip markdown code fences first
    fence_match = _CODE_FENCE_RE.search(text)
    if fence_match:
        text = fence_match.group(1).strip()

    # Find the first '{' and match to its closing '}'
    start = text.find("{")
    if start == -1:
        raise GenerationError(
            ErrorCode.RESPONSE_PARSE_ERROR,
            "No JSON object found in model response",
        )

    depth = 0
    in_string = False
    escape = False
    for i, ch in enumerate(text[start:], start=start):
        if escape:
            escape = False
            continue
        if ch == "\\" and in_string:
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]

    raise GenerationError(
        ErrorCode.RESPONSE_PARSE_ERROR,
        "Could not extract complete JSON object from model response",
    )


class ResponseParser:
    """Extract and validate structured output from Ollama response text.

    Layer 1 (Schema): validates that the JSON has the required keys and types.
    """

    def parse(
        self, raw_text: str, *, strict: bool = False
    ) -> tuple[str | None, list[int], str | None, list[str]]:
        """Parse model output into (answer, citations, abstention_reason, warnings).

        Args:
            raw_text: The 'response' field text from Ollama's JSON response.

        Returns:
            (answer, citations, abstention_reason, warnings)
            - answer: str or None
            - citations: list of integers
            - abstention_reason: str or None
            - warnings: list of warning strings

        Raises:
            GenerationError(ERR-GEN-003): JSON extraction fails.
            GenerationError(ERR-GEN-005): Schema validation fails (Layer 1).
        """
        warnings: list[str] = []

        # Extract first JSON object
        json_str = raw_text if strict else _extract_json_object(raw_text)

        try:
            obj: dict[str, object] = json.loads(
                json_str, object_pairs_hook=_unique_keys
            )
        except (ValueError, RecursionError):
            raise GenerationError(
                ErrorCode.RESPONSE_PARSE_ERROR,
                "Extracted JSON object is not valid JSON",
            )

        # Layer 1: Schema validation (FR-05-027, AC-05-025, AC-05-026)
        if not isinstance(obj, dict) or "answer" not in obj:
            raise GenerationError(
                ErrorCode.SCHEMA_VALIDATION_FAILURE,
                "Model response missing required key 'answer'",
            )
        if "citations" not in obj:
            raise GenerationError(
                ErrorCode.SCHEMA_VALIDATION_FAILURE,
                "Model response missing required key 'citations'",
            )

        answer_raw = obj["answer"]
        citations_raw = obj["citations"]

        # Validate types
        if answer_raw is not None and not isinstance(answer_raw, str):
            raise GenerationError(
                ErrorCode.SCHEMA_VALIDATION_FAILURE,
                "Model response 'answer' must be a string or null",
            )
        if not isinstance(citations_raw, list):
            raise GenerationError(
                ErrorCode.SCHEMA_VALIDATION_FAILURE,
                "Model response 'citations' must be a list",
            )

        # Warn on unexpected keys (ERR-GEN-015)
        expected_keys = {"answer", "citations"}
        extra_keys = set(obj.keys()) - expected_keys
        if extra_keys:
            warnings.append("ERR-GEN-015: unexpected model response keys")

        # Handle abstention cases (FR-05-026, FR-05-031b/c)
        answer: str | None = answer_raw
        abstention_reason: str | None = None

        if answer is None:
            abstention_reason = _ABSTAIN_MODEL_ABSTAINED
        elif answer == "":
            answer = None
            abstention_reason = _ABSTAIN_MODEL_ABSTAINED

        # Extract integer citations; discard non-integers (FR-05-022)
        citations: list[int] = []
        for val in citations_raw:
            if isinstance(val, int) and not isinstance(val, bool):
                citations.append(val)
            else:
                warnings.append("ERR-GEN-009: non-integer citation value discarded")

        return answer, citations, abstention_reason, warnings


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result
