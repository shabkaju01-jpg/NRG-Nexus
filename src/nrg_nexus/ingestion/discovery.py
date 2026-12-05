from pathlib import Path

from .config import IngestionConfig
from .exceptions import IngestionError, IngestionErrorCode
from .manifest import ManifestEntry, ManifestValidator
from .validators import SOURCE_ROOTS, is_excluded, validate_location


class DocumentDiscovery:
    def __init__(self, config: IngestionConfig, root: Path) -> None:
        self.config = config
        self.root = root.resolve()
        self.deferred: list[str] = []
        self.excluded: list[str] = []

    def discover_from_manifest(self, manifest_path: Path) -> list[ManifestEntry]:
        self.deferred = []
        self.excluded = []
        entries = ManifestValidator(self.root, self.config).validate(manifest_path)
        eligible = []
        for entry in entries:
            path = Path(entry.path)
            if is_excluded(path) or any(part.startswith(".") for part in path.parts):
                self.excluded.append(entry.document_id)
            elif path.suffix.lower() not in self.config.allowed_extensions:
                self.deferred.append(entry.document_id)
            else:
                eligible.append(entry)
        return eligible

    def discover_directory(self, source_root: Path) -> list[Path]:
        allowed = [self.root / source for source in SOURCE_ROOTS]
        if not source_root.is_absolute():
            source_root = self.root / source_root
        validate_location(source_root, allowed, self.config.follow_symlinks)
        if not source_root.is_dir():
            raise IngestionError(IngestionErrorCode.FILE_NOT_FOUND)
        seen: set[Path] = set()
        found = []
        pending = [source_root]
        while pending:
            directory = pending.pop()
            resolved = directory.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            for path in sorted(directory.iterdir()):
                if path.name.startswith("."):
                    continue
                try:
                    validate_location(path, allowed, self.config.follow_symlinks)
                except IngestionError:
                    continue
                if path.is_dir():
                    pending.append(path)
                elif (
                    path.is_file()
                    and path.suffix.lower() in self.config.allowed_extensions
                ):
                    found.append(path)
        return sorted(found)
