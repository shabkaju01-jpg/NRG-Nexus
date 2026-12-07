"""Tests for ParentContextExpander."""


from nrg_nexus.retrieval.context import ParentContextExpander


class FakeTokenizer:
    """Count words as tokens."""
    def count(self, text: str) -> int:
        return len(text.split())


class FakeRegistry:
    def __init__(self, child_parent_map, parent_payloads):
        self._cpm = child_parent_map
        self._pp = parent_payloads

    def get_child_parent_map(self, generation_id, child_ids):
        return {cid: self._cpm[cid] for cid in child_ids if cid in self._cpm}

    def get_parent_chunk_payload(self, generation_id, parent_id):
        import json

        payload = self._pp[parent_id]
        return json.dumps(payload)


def _make_parent_payload(parent_id, text, sequence_number=0):
    return {
        "document_id": "doc-001",
        "version_id": "ver-001",
        "source_id": "src-001",
        "source_type": "reference",
        "source_uri": None,
        "relative_path": "docs/test.md",
        "source_version": None,
        "publication_date": None,
        "verification_status": "verified",
        "is_synthetic": False,
        "license": None,
        "content_sha256": "c" * 64,
        "ingestion_config_fingerprint": "abcd1234",
        "chunking_config_fingerprint": "efgh5678",
        "sequence_number": sequence_number,
        "text": text,
        "token_count": len(text.split()),
        "segment_ids": ["seg-001"],
        "page_numbers": [1],
        "section_titles": ["Section 1"],
        "start_offset": 0,
        "end_offset": len(text),
        "parent_chunk_id": parent_id,
        "text_sha256": "d" * 64,
    }


def test_single_child_parent_text_matches():
    registry = FakeRegistry(
        child_parent_map={"cc-001": "pc-001"},
        parent_payloads={"pc-001": _make_parent_payload("pc-001", "parent text here")},
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=100)

    fused = [("cc-001", 0.9, 1, None)]
    result = expander.expand(fused, "gen-001")
    assert "cc-001" in result
    assert result["cc-001"] == "parent text here"


def test_two_children_same_parent_retrieved_once():
    registry = FakeRegistry(
        child_parent_map={"cc-001": "pc-001", "cc-002": "pc-001"},
        parent_payloads={
            "pc-001": _make_parent_payload("pc-001", "shared parent text")
        },
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=100)

    fused = [("cc-001", 0.9, 1, None), ("cc-002", 0.8, 2, None)]
    result = expander.expand(fused, "gen-001")
    # Both children map to same parent
    assert result["cc-001"] == "shared parent text"
    assert result["cc-002"] == "shared parent text"


def test_budget_stops_at_third_parent():
    """Budget=10 words; each parent ~5 words; 3rd parent exceeds budget."""
    registry = FakeRegistry(
        child_parent_map={
            "cc-001": "pc-001",
            "cc-002": "pc-002",
            "cc-003": "pc-003",
        },
        parent_payloads={
            "pc-001": _make_parent_payload("pc-001", "word word word word word"),
            "pc-002": _make_parent_payload("pc-002", "word word word word word"),
            "pc-003": _make_parent_payload("pc-003", "extra word"),
        },
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=10)

    fused = [
        ("cc-001", 0.9, 1, None),
        ("cc-002", 0.8, 2, None),
        ("cc-003", 0.7, 3, None),
    ]
    result = expander.expand(fused, "gen-001")
    # pc-001: 5 tokens, pc-002: 5 tokens, cumulative=10 == budget, pc-003 would exceed
    assert "cc-001" in result
    assert "cc-002" in result
    assert "cc-003" not in result


def test_parent_not_truncated():
    """Parent text is never split - either included whole or not at all."""
    registry = FakeRegistry(
        child_parent_map={"cc-001": "pc-001"},
        parent_payloads={"pc-001": _make_parent_payload("pc-001", "word " * 20)},
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=5)
    # Budget is 5 but parent has 20 tokens - should not be included at all
    fused = [("cc-001", 0.9, 1, None)]
    result = expander.expand(fused, "gen-001")
    assert "cc-001" not in result


def test_child_missing_from_registry():
    """If child not in registry, it's skipped gracefully."""
    registry = FakeRegistry(child_parent_map={}, parent_payloads={})
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=100)
    fused = [("cc-999", 0.9, 1, None)]
    result = expander.expand(fused, "gen-001")
    assert "cc-999" not in result
