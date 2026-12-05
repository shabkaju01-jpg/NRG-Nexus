import json
import sys

import pytest

from nrg_nexus.ingestion.config import IngestionConfig
from nrg_nexus.ingestion.exceptions import IngestionError
from nrg_nexus.ingestion.manifest import ManifestValidator
from nrg_nexus.ingestion.validators import FileValidator


@pytest.mark.parametrize(
    "dangerous",
    [
        "../../../etc/passwd",
        "/etc/passwd",
        "C:\\Windows\\notepad.exe",
        "C:relative.txt",
        "\\\\server\\share\\doc.txt",
        "data/raw/synthetic/file.txt:stream",
    ],
)
def test_manifest_rejects_absolute_and_traversal(
    tmp_path, manifest_path, entry, dangerous
) -> None:
    raw = [{**entry.model_dump(mode="json"), "path": dangerous}]
    manifest_path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(IngestionError, match="PATH_OUTSIDE_ROOT"):
        ManifestValidator(tmp_path).validate(manifest_path)


def test_symlink_escape(tmp_path) -> None:
    root = tmp_path / "allowed"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("text", encoding="utf-8")
    link = root / "linked.txt"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError) as error:
        pytest.skip(f"Creating symlinks is unavailable: {error}")
    for follow in (False, True):
        with pytest.raises(IngestionError, match="PATH_OUTSIDE_ROOT"):
            FileValidator(IngestionConfig(follow_symlinks=follow)).validate(
                link, [root]
            )


@pytest.mark.skipif(sys.platform != "win32", reason="Windows junction test")
def test_junction_escape(tmp_path) -> None:
    import _winapi

    root = tmp_path / "allowed"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.txt").write_text("text", encoding="utf-8")
    link = root / "linked"
    try:
        _winapi.CreateJunction(str(outside), str(link))
    except OSError as error:
        pytest.skip(f"Creating junctions is unavailable: {error}")
    with pytest.raises(IngestionError, match="PATH_OUTSIDE_ROOT"):
        FileValidator(IngestionConfig()).validate(link / "private.txt", [root])
    with pytest.raises(IngestionError, match="PATH_OUTSIDE_ROOT"):
        FileValidator(IngestionConfig(follow_symlinks=True)).validate(
            link / "private.txt", [link]
        )


def test_signature_mismatch(tmp_path) -> None:
    file = tmp_path / "malformed.pdf"
    file.write_bytes(b"<p>HTML</p>")
    with pytest.raises(IngestionError, match="INVALID_FILE_SIGNATURE"):
        FileValidator(IngestionConfig()).validate(file, [tmp_path])
