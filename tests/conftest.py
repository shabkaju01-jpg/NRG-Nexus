import json
import shutil
from pathlib import Path

import pytest

from nrg_nexus.ingestion.config import IngestionConfig
from nrg_nexus.ingestion.hashing import sha256_file
from nrg_nexus.ingestion.manifest import ManifestEntry
from nrg_nexus.ingestion.models import SourceType
from nrg_nexus.ingestion.persistence import ArtifactStore
from nrg_nexus.ingestion.registry import DocumentRegistry
from nrg_nexus.ingestion.reporting import IngestionReporter
from nrg_nexus.ingestion.service import IngestionService

FIXTURES = Path(__file__).parent / "fixtures"


def create_entry(root: Path, name: str, document_id: str, data: bytes) -> ManifestEntry:
    path = root / "data" / "raw" / "synthetic" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return ManifestEntry(
        document_id=document_id,
        path=path.relative_to(root).as_posix(),
        source_type=SourceType.SYNTHETIC,
        sha256=sha256_file(path),
        is_synthetic=True,
        verification_status="fixture",
        license="test",
    )


@pytest.fixture
def entry(tmp_path: Path) -> ManifestEntry:
    return create_entry(tmp_path, "report.txt", "REPORT", b"Example energy report.\n")


@pytest.fixture
def manifest_path(tmp_path: Path, entry: ManifestEntry) -> Path:
    path = tmp_path / "data" / "metadata" / "manifest.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps([entry.model_dump(mode="json")]), encoding="utf-8")
    return path


@pytest.fixture
def service(tmp_path: Path):
    registry = DocumentRegistry(tmp_path / "db.sqlite")
    try:
        yield IngestionService(
            IngestionConfig(),
            registry,
            ArtifactStore(tmp_path / "artifacts"),
            IngestionReporter(),
        )
    finally:
        registry.close()


@pytest.fixture
def documents(tmp_path: Path) -> Path:
    root = tmp_path / "fixtures"
    root.mkdir()
    for suffix in ("pdf", "docx", "md", "txt"):
        shutil.copyfile(FIXTURES / f"minimal.{suffix}", root / f"minimal.{suffix}")
    return root
