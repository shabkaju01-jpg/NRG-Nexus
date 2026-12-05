import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import ValidationError

from .exceptions import IngestionError, IngestionErrorCode
from .manifest import safe_document_id
from .models import NormalizedDocument
from .registry import DocumentRegistry


class ArtifactStore:
    def __init__(self, processed_root: Path) -> None:
        self.root = processed_root.resolve()

    def artifact_path(self, document_id: str, version_id: str) -> Path:
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", document_id)
            or not safe_document_id(document_id)
            or not re.fullmatch(r"[0-9a-f]{16}", version_id)
        ):
            raise IngestionError(IngestionErrorCode.ARTIFACT_WRITE_FAILURE)
        path = self.root / document_id / f"{version_id}.json"
        try:
            if path.resolve() != path or not path.is_relative_to(self.root):
                raise IngestionError(IngestionErrorCode.ARTIFACT_WRITE_FAILURE)
        except (OSError, RuntimeError) as error:
            raise IngestionError(IngestionErrorCode.ARTIFACT_WRITE_FAILURE) from error
        return path

    def write(self, doc: NormalizedDocument) -> Path:
        path = self.artifact_path(doc.document_id, doc.version_id)
        temporary = None
        try:
            payload = NormalizedDocument.model_validate(
                doc.model_dump()
            ).model_dump_json()
            path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(
                dir=path.parent, prefix=".ingestion-", suffix=".tmp", delete=False
            ) as stream:
                temporary = Path(stream.name)
                stream.write(payload.encode("utf-8"))
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(path)
        except (OSError, ValidationError) as error:
            raise IngestionError(IngestionErrorCode.ARTIFACT_WRITE_FAILURE) from error
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        return path

    def exists(self, document_id: str, version_id: str) -> bool:
        return self.artifact_path(document_id, version_id).is_file()

    def discard_interrupted_writes(self) -> None:
        """Remove staging files while the caller holds the registry writer lock."""
        for staged in self.root.glob("*/.ingestion-*.tmp"):
            if staged.parent.resolve() == staged.parent and not staged.is_symlink():
                try:
                    staged.unlink(missing_ok=True)
                except OSError as error:
                    raise IngestionError(
                        IngestionErrorCode.ARTIFACT_WRITE_FAILURE
                    ) from error

    def reconcile(self, registry: DocumentRegistry) -> list[str]:
        issues = registry.reconcile()
        registered = {Path(row["artifact_path"]) for row in registry.list_versions()}
        code = IngestionErrorCode.ARTIFACT_INCONSISTENT.value
        for artifact in sorted(self.root.glob("*/*.json")):
            if (
                not artifact.resolve().is_relative_to(self.root)
                or artifact not in registered
            ):
                issues.append(f"{code}: orphaned artifact {artifact.name}")
        for artifact in sorted(self.root.glob("*/*.tmp")):
            issues.append(f"{code}: interrupted artifact write")
        return issues
