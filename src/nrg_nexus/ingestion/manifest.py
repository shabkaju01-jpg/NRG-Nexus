import json
from collections import Counter
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from .config import IngestionConfig
from .exceptions import IngestionError, IngestionErrorCode
from .models import SHA256, SourceType
from .validators import SOURCE_ROOTS, check_relative, is_excluded, validate_location

# A document ID becomes a directory name and is also emitted in logs.
DocumentID = Annotated[
    str,
    Field(
        pattern=r"^[A-Za-z0-9_-]{1,128}$",
    ),
]
_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"{prefix}{n}" for prefix in ("COM", "LPT") for n in range(1, 10)),
}


def safe_document_id(value: str) -> bool:
    return value.upper() not in _RESERVED


class ManifestEntry(BaseModel):
    document_id: DocumentID
    path: Annotated[str, Field(min_length=1)]
    source_type: SourceType
    sha256: SHA256
    is_synthetic: bool
    verification_status: Annotated[str, Field(min_length=1)]
    source_url: str | None = None
    license: str | None = None
    version: str | int | None = None
    title: str | None = None
    publication_date: str | None = None


class ManifestValidator:
    def __init__(
        self, root: Path | None = None, config: IngestionConfig | None = None
    ) -> None:
        self.root = root
        self.config = config or IngestionConfig()

    def validate(self, manifest_path: Path) -> list[ManifestEntry]:
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            entries = TypeAdapter(list[ManifestEntry]).validate_python(raw)
        except (OSError, ValueError, ValidationError) as error:
            raise IngestionError(IngestionErrorCode.INVALID_MANIFEST) from error
        root = self.root
        if root is None:
            root = (
                manifest_path.parents[2]
                if manifest_path.parent.name == "metadata"
                and manifest_path.parent.parent.name == "data"
                else manifest_path.parent
            )
        counts = Counter(entry.document_id.casefold() for entry in entries)
        for entry in entries:
            if counts[entry.document_id.casefold()] > 1 or not safe_document_id(
                entry.document_id
            ):
                raise IngestionError(
                    IngestionErrorCode.INVALID_MANIFEST, entry.document_id
                )
            check_relative(entry.path)
            path = root / entry.path
            if is_excluded(Path(entry.path)):
                # Inventory excludes these entries without touching their files.
                continue
            allowed = (
                [root / source for source in SOURCE_ROOTS] if self.root else [root]
            )
            resolved = validate_location(path, allowed, self.config.follow_symlinks)
            if not resolved.is_file():
                raise IngestionError(
                    IngestionErrorCode.FILE_NOT_FOUND, entry.document_id
                )
        return entries
