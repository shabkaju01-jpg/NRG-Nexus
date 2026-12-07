"""CLI for Phase 04 hybrid retrieval."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _make_service(args: argparse.Namespace):  # type: ignore[no-untyped-def]
    from nrg_nexus.retrieval.config import RetrievalConfig
    from nrg_nexus.retrieval.service import RetrievalService

    root = Path.cwd()
    config_kwargs: dict[str, Any] = {}
    if hasattr(args, "top_k") and args.top_k is not None:
        config_kwargs["top_k"] = args.top_k

    config = RetrievalConfig(**config_kwargs)
    return RetrievalService(root, config), config


def cmd_search(args: argparse.Namespace) -> int:
    from nrg_nexus.retrieval.exceptions import RetrievalError
    from nrg_nexus.retrieval.models import RetrievalFilters, RetrievalRequest

    service, config = _make_service(args)

    filters_dict: dict[str, Any] = {}
    if hasattr(args, "filters") and args.filters:
        try:
            filters_dict = json.loads(args.filters)
        except json.JSONDecodeError as exc:
            print(f"Invalid filters JSON: {exc}", file=sys.stderr)
            return 2

    request = RetrievalRequest(
        query=args.query,
        top_k=args.top_k or config.top_k,
        filters=(
            RetrievalFilters(**filters_dict) if filters_dict else RetrievalFilters()
        ),
    )

    try:
        response = service.retrieve(request)
        print(response.model_dump_json(indent=2))
        return 0
    except RetrievalError as exc:
        print(f"Retrieval error: {exc}", file=sys.stderr)
        code = str(exc.code)
        if "ERR-RET-003" in code or "ERR-RET-004" in code:
            return 4
        if "ERR-RET-002" in code:
            return 2
        return 3


def cmd_sync(args: argparse.Namespace) -> int:
    service, _ = _make_service(args)
    result = service.sync()
    print(json.dumps(result, indent=2))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    service, _ = _make_service(args)
    health = service.validate()
    print(json.dumps(health, indent=2))
    if not health.get("generation_ok") or not health.get("sparse_synced"):
        return 3
    return 0


def cmd_benchmark(args: argparse.Namespace) -> int:
    from nrg_nexus.retrieval.benchmark import BenchmarkRunner

    service, _ = _make_service(args)
    _default_fixture = Path("tests/fixtures/retrieval_queries.json")
    _default_output = Path("data/reports/retrieval/benchmark.json")
    fixture_path = (
        Path(args.fixture)
        if hasattr(args, "fixture") and args.fixture
        else _default_fixture
    )
    output_path = (
        Path(args.output)
        if hasattr(args, "output") and args.output
        else _default_output
    )

    runner = BenchmarkRunner(service)
    report = runner.run(fixture_path, output_path)
    print(json.dumps(report, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m nrg_nexus.retrieval.cli")
    parser.add_argument("--top-k", type=int, default=None, dest="top_k")
    parser.add_argument("--filters", type=str, default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--verbose", action="store_true")

    sub = parser.add_subparsers(dest="command")

    p_search = sub.add_parser("search")
    p_search.add_argument("query")

    sub.add_parser("sync")
    sub.add_parser("validate")

    p_bench = sub.add_parser("benchmark")
    p_bench.add_argument("--fixture", type=str, default=None)
    p_bench.add_argument("--output", type=str, default=None)

    args = parser.parse_args(argv)

    if args.command == "search":
        return cmd_search(args)
    elif args.command == "sync":
        return cmd_sync(args)
    elif args.command == "validate":
        return cmd_validate(args)
    elif args.command == "benchmark":
        return cmd_benchmark(args)
    else:
        parser.print_help()
        return 2


if __name__ == "__main__":
    sys.exit(main())
