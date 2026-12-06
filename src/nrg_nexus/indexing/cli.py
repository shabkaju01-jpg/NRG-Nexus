import argparse
import json
import sys
from pathlib import Path

from .config import IndexingConfig
from .embeddings.sentence_transformer import model_snapshot
from .exceptions import ErrorCode, IndexingError
from .reporting import summarize
from .service import IndexingService


def _error_exit(code: ErrorCode) -> int:
    if code == ErrorCode.RESOURCE_LIMIT_EXCEEDED:
        return 5
    if code in {
        ErrorCode.INDEX_INCONSISTENT,
        ErrorCode.COLLECTION_INCOMPATIBLE,
        ErrorCode.COLLECTION_MISSING,
    }:
        return 4
    return 3


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and maintain the local index")
    parser.add_argument(
        "command",
        choices=[
            "plan",
            "build",
            "update",
            "status",
            "validate",
            "reconcile",
            "rebuild",
            "cache-status",
            "cache-cleanup",
            "provision-model",
        ],
    )
    parser.add_argument("--config", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--prune", action="store_true")
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    if args.command in {"rebuild", "cache-cleanup"} and not (args.yes or args.dry_run):
        parser.error("This command requires --yes")
    if args.prune and args.command != "reconcile":
        parser.error("--prune requires reconcile")
    result: dict[str, object]
    exit_code = 0
    try:
        root = Path.cwd()
        default = root / "config/indexing.json"
        config_path = args.config or (default if default.exists() else None)
        config = (
            IndexingConfig.model_validate_json(config_path.read_bytes())
            if config_path
            else IndexingConfig()
        )
        service = IndexingService(root, config)
        command = args.command
        if command == "plan" or (
            args.dry_run and command in {"build", "update", "rebuild"}
        ):
            report = service.plan()
            result = summarize(report)
            exit_code = max(
                (
                    _error_exit(item.error_code)
                    for item in report.outcomes
                    if item.error_code
                ),
                default=0,
            )
        elif command in {"build", "update", "rebuild"}:
            report = service.index(rebuild=command == "rebuild")
            result = summarize(report)
            exit_code = max(
                (
                    _error_exit(item.error_code)
                    for item in report.outcomes
                    if item.error_code
                ),
                default=0,
            )
        elif command == "status":
            result = service.status()
        elif command in {"validate", "reconcile"}:
            repair = command == "reconcile" and not args.dry_run
            health = (
                service.validate()
                if command == "validate"
                else service.reconcile(repair=repair, prune=repair and args.prune)
            )
            result = dict(health)
            if health["inconsistent"] or (not repair and any(health.values())):
                exit_code = 4
        elif command == "cache-status":
            result = {"entries": service.cache.count() if service.cache else 0}
        elif command == "cache-cleanup":
            removed = 0
            if not args.dry_run:
                removed = service.cleanup_cache()
            result = {"removed": removed}
        else:
            if not args.dry_run:
                model_snapshot(config.embedding, provision=True)
            result = {
                "model": config.embedding.model_name,
                "revision": config.embedding.model_revision,
            }
    except IndexingError as error:
        result = {"error": error.code, "message": str(error)}
        exit_code = _error_exit(error.code)
    except (OSError, ValueError, RuntimeError):
        result = {"error": "CONFIG_OR_IO_ERROR"}
        exit_code = 2
    if args.verbose:
        print(
            f"indexing {args.command} completed with exit code {exit_code}",
            file=sys.stderr,
        )
    print(json.dumps(result, indent=None if args.json else 2), file=sys.stdout)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
