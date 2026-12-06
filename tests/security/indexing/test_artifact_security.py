import json
from pathlib import Path

import pytest

from nrg_nexus.indexing.artifact_reader import ArtifactReader
from nrg_nexus.indexing.exceptions import ErrorCode, IndexingError


@pytest.mark.parametrize("kind", ["malformed", "hash", "large", "wrong-id"])
def test_invalid_artifact(tmp_path, service, entry, kind):
    service.ingest_batch([entry], tmp_path)
    document = service.registry.list_documents()[0]
    version = service.registry.get_current_version(document["document_id"])
    artifact = Path(version["artifact_path"])
    payload = json.loads(artifact.read_bytes())
    limit = 32000
    code = ErrorCode.ARTIFACT_INVALID
    if kind == "malformed":
        artifact.write_text("[]")
    elif kind == "hash":
        payload["content_sha256"] = "0" * 64
        artifact.write_text(json.dumps(payload))
    elif kind == "large":
        limit = 16
        code = ErrorCode.RESOURCE_LIMIT_EXCEEDED
    else:
        document["document_id"] = "../outside"
        code = ErrorCode.ARTIFACT_OUTSIDE_ROOT
    with pytest.raises(IndexingError, match=code):
        ArtifactReader(tmp_path, tmp_path / "artifacts", limit).read(document, version)


def test_artifact_symlink_escape(tmp_path, service, entry):
    service.ingest_batch([entry], tmp_path)
    document = service.registry.list_documents()[0]
    version = service.registry.get_current_version(document["document_id"])
    artifact = Path(version["artifact_path"])
    external = tmp_path / "external.json"
    external.write_bytes(artifact.read_bytes())
    artifact.unlink()
    try:
        artifact.symlink_to(external)
    except OSError:
        pytest.skip("Symlink creation unavailable")
    with pytest.raises(IndexingError, match=ErrorCode.ARTIFACT_OUTSIDE_ROOT):
        ArtifactReader(tmp_path, tmp_path / "artifacts", 32000).read(document, version)
