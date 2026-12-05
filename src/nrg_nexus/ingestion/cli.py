"""Command-line interface for the local document ingestion pipeline."""

import argparse
import json
import logging
from pathlib import Path
from tempfile import NamedTemporaryFile

from .config import IngestionConfig
from .discovery import DocumentDiscovery
from .exceptions import IngestionError, IngestionErrorCode
from .hashing import sha256_file
from .models import IngestionReport
from .persistence import ArtifactStore
from .registry import DocumentRegistry
from .reporting import IngestionReporter
from .service import IngestionService
from .validators import SOURCE_ROOTS, FileValidator


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path.cwd(), help="Dataset project root"
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("data/metadata/manifest.json"),
        help="Manifest file, relative to the root or absolute",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    discover = commands.add_parser(
        "discover", help="List eligible and deferred sources"
    )
    discover.add_argument(
        "--directory", type=Path, help="Scan an allowlisted source directory"
    )
    commands.add_parser(
        "validate", help="Validate eligible files and manifest checksums"
    )
    one = commands.add_parser("ingest-one", help="Ingest one manifest entry")
    one.add_argument("source_id")
    commands.add_parser("ingest-dataset", help="Ingest all eligible sources")
    commands.add_parser("dry-run", help="Validate and parse without saving results")
    commands.add_parser("list-documents", help="List registered documents")
    commands.add_parser("show-report", help="Show the last saved ingestion report")
    return parser


def _save_report(path: Path, report: IngestionReport) -> None:
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write(report.model_dump_json(indent=2).encode("utf-8"))
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _execute(args: argparse.Namespace, config: IngestionConfig) -> int:
    root = args.root.resolve()
    registry_path = root / config.registry_path
    report_path = registry_path.with_name("last-ingestion-report.json")
    command = args.command
    if command == "show-report":
        print(
            IngestionReport.model_validate_json(
                report_path.read_bytes()
            ).model_dump_json()
        )
        return 0
    if command == "list-documents":
        if not registry_path.is_file():
            print("[]")
            return 0
        registry = DocumentRegistry(registry_path)
        try:
            print(json.dumps(registry.list_documents()))
        finally:
            registry.close()
        return 0
    discovery = DocumentDiscovery(config, root)
    if command == "discover" and args.directory:
        paths = discovery.discover_directory(args.directory)
        print(json.dumps([path.relative_to(root).as_posix() for path in paths]))
        return 0
    entries = discovery.discover_from_manifest(root / args.manifest)
    if command == "discover":
        print(
            json.dumps(
                {
                    "eligible": [entry.document_id for entry in entries],
                    "deferred": discovery.deferred,
                    "excluded": discovery.excluded,
                }
            )
        )
        return 0
    if command == "validate":
        validator = FileValidator(config)
        failures = []
        for entry in entries:
            path = root / entry.path
            try:
                validator.validate(path, [root / source for source in SOURCE_ROOTS])
                if (
                    config.verify_manifest_checksum
                    and sha256_file(path) != entry.sha256
                ):
                    raise IngestionError(IngestionErrorCode.CHECKSUM_MISMATCH)
            except IngestionError as error:
                failures.append(
                    {"source_id": entry.document_id, "error_code": error.error_code}
                )
        print(
            json.dumps(
                {"validated": len(entries) - len(failures), "failures": failures}
            )
        )
        return int(bool(failures))
    if command == "ingest-one":
        entries = [entry for entry in entries if entry.document_id == args.source_id]
        if not entries:
            raise IngestionError(IngestionErrorCode.FILE_NOT_FOUND)
    dry_run = command == "dry-run"
    registry = DocumentRegistry(":memory:" if dry_run else registry_path)
    try:
        service = IngestionService(
            config,
            registry,
            ArtifactStore(root / config.processed_path),
            IngestionReporter(),
        )
        report = service.ingest_batch(entries, root, dry_run=dry_run)
        if not dry_run:
            _save_report(report_path, report)
        print(report.model_dump_json())
        return int(report.failed_count > 0 or not report.registry_consistent)
    finally:
        registry.close()


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        return _execute(args, IngestionConfig())
    except IngestionError as error:
        logging.error(json.dumps({"error_code": error.error_code}))
    except (OSError, ValueError):
        logging.error(json.dumps({"error_code": IngestionErrorCode.PARSER_FAILURE}))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
