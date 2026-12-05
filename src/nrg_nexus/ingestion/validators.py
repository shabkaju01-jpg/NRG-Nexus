from os.path import abspath
from pathlib import Path, PureWindowsPath

from .config import IngestionConfig
from .exceptions import IngestionError, IngestionErrorCode

SOURCE_ROOTS = (
    Path("data/raw/public"),
    Path("data/raw/synthetic"),
    Path("data/raw/reference"),
    Path("data/raw/external/canada_electricity"),
)


def is_excluded(path: Path) -> bool:
    parts = [part.casefold() for part in path.parts]
    return any(
        a == "data" and b in ("evaluation", "metadata")
        for a, b in zip(parts, parts[1:], strict=False)
    )


def check_relative(value: str) -> None:
    windows_path = PureWindowsPath(value)
    if (
        Path(value).is_absolute()
        or windows_path.anchor
        or ":" in value
        or "\x00" in value
        or ".." in windows_path.parts
        or value.startswith("~")
    ):
        raise IngestionError(IngestionErrorCode.PATH_OUTSIDE_ROOT)


def validate_location(
    path: Path, allowed_roots: list[Path], follow_symlinks: bool
) -> Path:
    try:
        resolved = path.resolve()
        if is_excluded(path) or is_excluded(resolved):
            raise IngestionError(IngestionErrorCode.SOURCE_NOT_ALLOWED)
        if not any(
            resolved.is_relative_to(Path(abspath(root))) for root in allowed_roots
        ):
            raise IngestionError(IngestionErrorCode.PATH_OUTSIDE_ROOT)
        if not follow_symlinks and any(
            item.is_symlink() or item.is_junction() for item in (path, *path.parents)
        ):
            raise IngestionError(IngestionErrorCode.PATH_OUTSIDE_ROOT)
        return resolved
    except (OSError, RuntimeError, ValueError) as error:
        raise IngestionError(IngestionErrorCode.PATH_OUTSIDE_ROOT) from error


class FileValidator:
    def __init__(self, config: IngestionConfig) -> None:
        self.config = config

    def validate(self, path: Path, allowed_roots: list[Path]) -> None:
        self.validated_path(path, allowed_roots)

    def validated_path(self, path: Path, allowed_roots: list[Path]) -> Path:
        resolved = validate_location(path, allowed_roots, self.config.follow_symlinks)
        if (
            path.suffix.lower() not in self.config.allowed_extensions
            or resolved.suffix.lower() != path.suffix.lower()
        ):
            raise IngestionError(IngestionErrorCode.UNSUPPORTED_FORMAT)
        try:
            if not resolved.is_file():
                raise IngestionError(IngestionErrorCode.FILE_NOT_FOUND)
            size = resolved.stat().st_size
            if size > self.config.max_file_size_mb * 1024 * 1024:
                raise IngestionError(IngestionErrorCode.FILE_TOO_LARGE)
            with resolved.open("rb") as stream:
                header = stream.read(8)
                if not header or (
                    path.suffix.lower() == ".pdf" and not header.startswith(b"%PDF-")
                ):
                    raise IngestionError(IngestionErrorCode.INVALID_FILE_SIGNATURE)
        except OSError as error:
            raise IngestionError(IngestionErrorCode.FILE_NOT_FOUND) from error
        return resolved
