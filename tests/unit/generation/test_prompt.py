"""Tests for PromptBuilder — AC-05-012..015."""
from __future__ import annotations

from nrg_nexus.generation.prompt import SYSTEM_PROMPT, PromptBuilder

from .conftest import make_evidence_item


def test_first_item_format():
    """AC-05-012: first item appears as [1] child_chunk_id: ..."""
    item = make_evidence_item(child_chunk_id="chunk-abc", context_text="Some text.")
    prompt = PromptBuilder.build("What is X?", [item])
    assert "[1] child_chunk_id: chunk-abc" in prompt
    assert "    text: Some text." in prompt


def test_no_provenance_in_evidence():
    """AC-05-013: prompt does not contain provenance or score fields."""
    item = make_evidence_item(
        child_chunk_id="chunk-001",
        context_text="Evidence text.",
        document_id="DOC-SECRET",
        source_uri="http://internal/secret",
        relative_path="data/raw/synthetic/file.md",
    )
    prompt = PromptBuilder.build("What?", [item])
    assert "DOC-SECRET" not in prompt
    assert "http://internal/secret" not in prompt
    assert "rrf_score" not in prompt
    assert "source_uri" not in prompt
    assert "section_titles" not in prompt
    assert "page_numbers" not in prompt
    assert "content_sha256" not in prompt


def test_query_appears_verbatim():
    """AC-05-014: query appears with prefix 'Question:'"""
    item = make_evidence_item()
    query = "What is the installed capacity of Cedar Solar?"
    prompt = PromptBuilder.build(query, [item])
    assert f"Question: {query}" in prompt


def test_system_prompt_instructions():
    """AC-05-015: system prompt includes citation-by-index instruction, JSON schema, abstention."""
    # Citation by integer
    assert "integer" in SYSTEM_PROMPT.lower() or "chunk index" in SYSTEM_PROMPT.lower()
    # JSON keys
    assert '"answer"' in SYSTEM_PROMPT
    assert '"citations"' in SYSTEM_PROMPT
    # Abstention instruction
    assert "null" in SYSTEM_PROMPT


def test_multiple_items_numbered_sequentially():
    """Evidence items are numbered [1], [2], ... in sequence."""
    item1 = make_evidence_item(child_chunk_id="c1", rrf_score=0.9)
    item2 = make_evidence_item(
        child_chunk_id="c2", content_sha256="b" * 64, rrf_score=0.5
    )
    prompt = PromptBuilder.build("Query?", [item1, item2])
    assert "[1] child_chunk_id: c1" in prompt
    assert "[2] child_chunk_id: c2" in prompt


def test_evidence_text_included():
    """context_text appears in prompt."""
    item = make_evidence_item(context_text="Cedar Solar has 150 MW capacity.")
    prompt = PromptBuilder.build("Query?", [item])
    assert "Cedar Solar has 150 MW capacity." in prompt
