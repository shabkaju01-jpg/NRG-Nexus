"""Tests for ParentContextExpander — including ST04-08 integrity checks."""
import json

from nrg_nexus.retrieval.context import ParentContextExpander
from nrg_nexus.retrieval.exceptions import ErrorCode


class FakeTokenizer:
    """Count words as tokens."""
    def count(self, text: str) -> int:
        return len(text.split())


class FakeRegistry:
    def __init__(self, child_parent_map, parent_payloads, child_payloads=None):
        self._cpm = child_parent_map
        self._pp = parent_payloads
        self._cp = child_payloads or {}

    def get_child_parent_map(self, generation_id, child_ids):
        return {cid: self._cpm[cid] for cid in child_ids if cid in self._cpm}

    def get_parent_chunk_payload(self, generation_id, parent_id):
        if parent_id not in self._pp:
            from nrg_nexus.retrieval.exceptions import ErrorCode, RetrievalError
            raise RetrievalError(
                ErrorCode.PARENT_MISSING,
                f"parent {parent_id!r} not found",
            )
        payload = self._pp[parent_id]
        return json.dumps(payload)

    def get_child_chunk_payload(self, generation_id, child_id):
        if child_id not in self._cp:
            raise KeyError(f"child {child_id!r} not found")
        return json.dumps(self._cp[child_id])


def _make_parent_payload(
    parent_id,
    text,
    sequence_number=0,
    document_id="doc-001",
    version_id="ver-001",
):
    return {
        "document_id": document_id,
        "version_id": version_id,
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


def _make_child_payload(
    child_id,
    parent_id,
    document_id="doc-001",
    version_id="ver-001",
    text="child text",
):
    return {
        "document_id": document_id,
        "version_id": version_id,
        "source_id": "src-001",
        "source_type": "reference",
        "source_uri": None,
        "relative_path": "docs/test.md",
        "source_version": None,
        "publication_date": None,
        "verification_status": "verified",
        "is_synthetic": False,
        "license": None,
        "content_sha256": "a" * 64,
        "ingestion_config_fingerprint": "abcd1234",
        "chunking_config_fingerprint": "efgh5678",
        "sequence_number": 0,
        "text": text,
        "token_count": len(text.split()),
        "segment_ids": ["seg-001"],
        "page_numbers": [1],
        "section_titles": ["Section 1"],
        "start_offset": 0,
        "end_offset": len(text),
        "child_chunk_id": child_id,
        "parent_chunk_id": parent_id,
        "embedding_input_text": text,
        "embedding_input_sha256": "b" * 64,
    }


def test_single_child_parent_text_matches():
    registry = FakeRegistry(
        child_parent_map={"cc-001": "pc-001"},
        parent_payloads={"pc-001": _make_parent_payload("pc-001", "parent text here")},
        child_payloads={"cc-001": _make_child_payload("cc-001", "pc-001")},
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=100)

    fused = [("cc-001", 0.9, 1, None)]
    result, warnings = expander.expand(fused, "gen-001")
    assert "cc-001" in result
    assert result["cc-001"] == "parent text here"
    assert not warnings


def test_two_children_same_parent_retrieved_once():
    registry = FakeRegistry(
        child_parent_map={"cc-001": "pc-001", "cc-002": "pc-001"},
        parent_payloads={
            "pc-001": _make_parent_payload("pc-001", "shared parent text")
        },
        child_payloads={
            "cc-001": _make_child_payload("cc-001", "pc-001"),
            "cc-002": _make_child_payload("cc-002", "pc-001"),
        },
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=100)

    fused = [("cc-001", 0.9, 1, None), ("cc-002", 0.8, 2, None)]
    result, warnings = expander.expand(fused, "gen-001")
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
        child_payloads={
            "cc-001": _make_child_payload("cc-001", "pc-001"),
            "cc-002": _make_child_payload("cc-002", "pc-002"),
            "cc-003": _make_child_payload("cc-003", "pc-003"),
        },
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=10)

    fused = [
        ("cc-001", 0.9, 1, None),
        ("cc-002", 0.8, 2, None),
        ("cc-003", 0.7, 3, None),
    ]
    result, warnings = expander.expand(fused, "gen-001")
    assert "cc-001" in result
    assert "cc-002" in result
    assert "cc-003" not in result
    # ST04-08: budget-exceeded count reported
    budget_warnings = [w for w in warnings if "omitted due to token budget" in w]
    assert budget_warnings


def test_parent_not_truncated():
    """Parent text is never split - either included whole or not at all."""
    registry = FakeRegistry(
        child_parent_map={"cc-001": "pc-001"},
        parent_payloads={"pc-001": _make_parent_payload("pc-001", "word " * 20)},
        child_payloads={"cc-001": _make_child_payload("cc-001", "pc-001")},
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=5)
    fused = [("cc-001", 0.9, 1, None)]
    result, warnings = expander.expand(fused, "gen-001")
    assert "cc-001" not in result


def test_child_missing_from_registry():
    """If child not in registry, warning is issued and child excluded."""
    registry = FakeRegistry(
        child_parent_map={},
        parent_payloads={},
        child_payloads={},
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=100)
    fused = [("cc-999", 0.9, 1, None)]
    result, warnings = expander.expand(fused, "gen-001")
    assert "cc-999" not in result
    # ST04-08: missing parent must produce a warning
    assert any(ErrorCode.PARENT_MISSING in w for w in warnings)


# ---- ST04-08 new tests ----

def test_missing_parent_produces_warning():
    """ST04-08: child maps to parent that doesn't exist → warning, child excluded."""
    # child_parent_map says pc-999 is the parent, but it's not in parent_payloads
    registry = FakeRegistry(
        child_parent_map={"cc-001": "pc-999"},
        parent_payloads={},  # pc-999 missing
        child_payloads={"cc-001": _make_child_payload("cc-001", "pc-999")},
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=100)
    fused = [("cc-001", 0.9, 1, None)]
    result, warnings = expander.expand(fused, "gen-001")
    assert "cc-001" not in result
    assert any(ErrorCode.PARENT_MISSING in w for w in warnings)


def test_cross_version_parent_rejected():
    """ST04-08: parent.version_id != child.version_id → excluded with warning."""
    # Child is ver-002, parent is ver-001
    child_payloads = {
        "cc-001": _make_child_payload(
            "cc-001", "pc-001", document_id="doc-001", version_id="ver-002"
        )
    }
    parent_payloads = {
        "pc-001": _make_parent_payload(
            "pc-001", "parent text", document_id="doc-001", version_id="ver-001"
        )
    }
    registry = FakeRegistry(
        child_parent_map={"cc-001": "pc-001"},
        parent_payloads=parent_payloads,
        child_payloads=child_payloads,
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=100)
    fused = [("cc-001", 0.9, 1, None)]
    result, warnings = expander.expand(fused, "gen-001")
    assert "cc-001" not in result
    assert any(ErrorCode.STALE_VERSION in w for w in warnings)


def test_cross_document_parent_rejected():
    """ST04-08: parent.document_id != child.document_id → excluded with warning."""
    child_payloads = {
        "cc-001": _make_child_payload(
            "cc-001", "pc-001", document_id="doc-002", version_id="ver-001"
        )
    }
    parent_payloads = {
        "pc-001": _make_parent_payload(
            "pc-001", "parent text", document_id="doc-001", version_id="ver-001"
        )
    }
    registry = FakeRegistry(
        child_parent_map={"cc-001": "pc-001"},
        parent_payloads=parent_payloads,
        child_payloads=child_payloads,
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=100)
    fused = [("cc-001", 0.9, 1, None)]
    result, warnings = expander.expand(fused, "gen-001")
    assert "cc-001" not in result
    assert any(ErrorCode.STALE_VERSION in w for w in warnings)


def test_budget_exceeded_omission_count_reported():
    """ST04-08: exact omitted count in warning."""
    registry = FakeRegistry(
        child_parent_map={
            "cc-001": "pc-001",
            "cc-002": "pc-002",
            "cc-003": "pc-003",
        },
        parent_payloads={
            "pc-001": _make_parent_payload("pc-001", "word word word"),
            "pc-002": _make_parent_payload("pc-002", "word word word"),
            "pc-003": _make_parent_payload("pc-003", "word word word"),
        },
        child_payloads={
            "cc-001": _make_child_payload("cc-001", "pc-001"),
            "cc-002": _make_child_payload("cc-002", "pc-002"),
            "cc-003": _make_child_payload("cc-003", "pc-003"),
        },
    )
    tokenizer = FakeTokenizer()
    # Budget=3: first parent fits (3 tokens), second overflows (3+3=6>3)
    expander = ParentContextExpander(registry, tokenizer, budget=3)
    fused = [
        ("cc-001", 0.9, 1, None),
        ("cc-002", 0.8, 2, None),
        ("cc-003", 0.7, 3, None),
    ]
    result, warnings = expander.expand(fused, "gen-001")
    budget_warnings = [w for w in warnings if "omitted due to token budget" in w]
    assert budget_warnings
    # 2 parents omitted
    assert "2" in budget_warnings[0]


def test_child_text_fallback_not_applied_in_expand():
    """ST04-08: expand() does not apply child.text fallback.

    Returns empty map for missing parent.
    """
    registry = FakeRegistry(
        child_parent_map={"cc-001": "pc-missing"},
        parent_payloads={},  # Parent doesn't exist
        child_payloads={
            "cc-001": _make_child_payload(
                "cc-001", "pc-missing", text="child text"
            )
        },
    )
    tokenizer = FakeTokenizer()
    expander = ParentContextExpander(registry, tokenizer, budget=100)
    fused = [("cc-001", 0.9, 1, None)]
    result, warnings = expander.expand(fused, "gen-001")
    # expand() should NOT return child text — that's the caller's decision
    assert "cc-001" not in result
    assert any(ErrorCode.PARENT_MISSING in w for w in warnings)
