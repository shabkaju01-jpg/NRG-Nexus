"""Integration tests for JSON parsing from mock Ollama responses."""
from __future__ import annotations

import json

from nrg_nexus.generation.parser import ResponseParser


def test_parse_clean_json():
    parser = ResponseParser()
    raw = json.dumps({"answer": "Result.", "citations": [1, 2]})
    answer, citations, abstention, warnings = parser.parse(raw)
    assert answer == "Result."
    assert citations == [1, 2]
    assert abstention is None


def test_parse_with_preamble():
    """Model may emit text before JSON."""
    parser = ResponseParser()
    raw = 'Here is my response:\n{"answer": "Response.", "citations": [1]}'
    answer, citations, _, _ = parser.parse(raw)
    assert answer == "Response."
    assert citations == [1]


def test_parse_null_abstention():
    parser = ResponseParser()
    raw = json.dumps({"answer": None, "citations": []})
    answer, citations, abstention, _ = parser.parse(raw)
    assert answer is None
    assert abstention == "ABSTAIN_MODEL_ABSTAINED"


def test_parse_code_fence_json():
    parser = ResponseParser()
    raw = "```json\n" + json.dumps({"answer": "Fenced.", "citations": [3]}) + "\n```"
    answer, citations, _, _ = parser.parse(raw)
    assert answer == "Fenced."
    assert citations == [3]
