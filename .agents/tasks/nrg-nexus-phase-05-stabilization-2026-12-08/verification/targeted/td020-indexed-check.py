from pathlib import Path
from unittest.mock import patch

from nrg_nexus.indexing.exceptions import ErrorCode as IndexCode, IndexingError
from nrg_nexus.retrieval.config import RetrievalConfig
from nrg_nexus.retrieval.exceptions import ErrorCode, RetrievalError
from nrg_nexus.retrieval.models import RetrievalRequest
from nrg_nexus.retrieval.service import RetrievalService

service = RetrievalService(Path.cwd(), RetrievalConfig())
query = "Cedar Solar installed capacity annual report"
request = RetrievalRequest(query=query, dense_weight=0.0, sparse_weight=1.0)
parent = service.retrieve(request)
assert parent.evidence and all(i.context_kind == "parent" for i in parent.evidence)
print("Published index produced", len(parent.evidence), "parent-context item(s)")
child = service.retrieve(request.model_copy(update={"parent_budget_tokens": 0}))
assert child.evidence and all(
    i.context_kind == "child_only" and i.context_text == i.child_text for i in child.evidence
)
print("Explicit child-only produced", len(child.evidence), "child-context item(s)")
limited = service.retrieve(request.model_copy(update={"parent_budget_tokens": 1}))
assert not limited.evidence and any("omitted due to token budget" in w for w in limited.diagnostics.warnings)
print("One-token parent budget excluded complete parents")
missing = RetrievalError(ErrorCode.PARENT_MISSING, "controlled missing parent")
with patch.object(service._indexing_reader, "get_parent_chunk_payload", side_effect=missing):
    absent = service.retrieve(request)
    assert not absent.evidence and any(str(ErrorCode.PARENT_MISSING) in w for w in absent.diagnostics.warnings)
print("Missing parent excluded items with typed integrity warnings")
unavailable = IndexingError(IndexCode.MODEL_NOT_AVAILABLE, "controlled tokenizer unavailability")
with patch("nrg_nexus.indexing.embeddings.sentence_transformer.model_snapshot", side_effect=unavailable):
    fallback = service.retrieve(request)
    assert fallback.evidence and all(
        i.context_kind == "child_environment_fallback" and i.context_text == i.child_text
        for i in fallback.evidence
    )
    print("Unavailable tokenizer produced", len(fallback.evidence), "explicit child fallbacks")
    with patch.object(service._indexing_reader, "get_parent_chunk_payload", side_effect=missing):
        try:
            service.retrieve(request)
        except RetrievalError as exc:
            assert exc.code == ErrorCode.PARENT_MISSING
        else:
            raise AssertionError("Fallback accepted a missing parent")
    print("Unavailable tokenizer did not conceal the missing parent")
