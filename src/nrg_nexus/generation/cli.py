"""Generation CLI — generate and benchmark subcommands.

Usage:
    python -m nrg_nexus.generation.cli generate --query "text" [--top-k N] [--json]
    python -m nrg_nexus.generation.cli benchmark [--fixture PATH]
        [--variant all|GB05-01..04]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m nrg_nexus.generation.cli",
        description="NRG Nexus grounded generation CLI",
    )
    sub = parser.add_subparsers(dest="command")

    # generate subcommand (FR-05-035, AC-05-041..043)
    gen = sub.add_parser("generate", help="Generate a grounded answer")
    gen.add_argument("--query", required=True, help="Question text")
    gen.add_argument("--top-k", type=int, default=10, help="Retrieval top-k")
    gen.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Output JSON",
    )

    # benchmark subcommand (FR-05-036, AC-05-044)
    bench = sub.add_parser("benchmark", help="Run generation benchmark")
    bench.add_argument(
        "--fixture",
        default="data/evaluation/golden_questions.json",
        help="Path to golden questions JSON",
    )
    bench.add_argument(
        "--variant",
        default="all",
        choices=["all", "GB05-01", "GB05-02", "GB05-03", "GB05-04"],
        help="Benchmark variant to run",
    )

    return parser


def _run_generate(args: argparse.Namespace) -> int:
    """Execute generate subcommand. Returns exit code."""
    from nrg_nexus.generation.config import GenerationConfig
    from nrg_nexus.generation.exceptions import ErrorCode, GenerationError
    from nrg_nexus.generation.ollama import OllamaProvider
    from nrg_nexus.generation.service import GenerationService
    from nrg_nexus.retrieval.config import RetrievalConfig
    from nrg_nexus.retrieval.models import RetrievalRequest
    from nrg_nexus.retrieval.service import RetrievalService

    root = Path.cwd()

    # Build retrieval request
    retrieval_request = RetrievalRequest(query=args.query, top_k=args.top_k)

    try:
        # Retrieve
        retrieval_config = RetrievalConfig()
        retrieval_svc = RetrievalService(root, retrieval_config)
        retrieval_response = retrieval_svc.retrieve(retrieval_request)

        # Generate
        config = GenerationConfig()
        try:
            provider = OllamaProvider(config=config)
        except GenerationError as exc:
            if exc.code == ErrorCode.OLLAMA_UNAVAILABLE.value:
                print(f"{exc}", file=sys.stderr)
                return 1
            raise
        svc = GenerationService(config=config, ollama_provider=provider)
        resp = svc.generate(args.query, retrieval_response)

    except GenerationError as exc:
        print(f"{exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json_output:
        print(resp.model_dump_json(indent=2))
    else:
        if resp.answer is not None:
            print(f"Answer: {resp.answer}")
        else:
            print(f"ABSTAIN: {resp.abstention_reason}")
        if resp.citations:
            print("\nCitations:")
            for cit in resp.citations:
                titles = ", ".join(cit.section_titles) if cit.section_titles else "—"
                print(f"  [{cit.child_chunk_id}] {cit.relative_path} | {titles}")

    return 0


def _run_benchmark(args: argparse.Namespace) -> int:
    """Execute benchmark subcommand. Returns exit code (always 0)."""
    import datetime
    import time

    from nrg_nexus.generation.config import GenerationConfig
    from nrg_nexus.generation.exceptions import GenerationError
    from nrg_nexus.generation.ollama import OllamaProvider
    from nrg_nexus.generation.service import GenerationService
    from nrg_nexus.retrieval.config import RetrievalConfig
    from nrg_nexus.retrieval.models import RetrievalRequest
    from nrg_nexus.retrieval.service import RetrievalService

    fixture_path = Path(args.fixture)
    if not fixture_path.exists():
        print(f"Fixture not found: {fixture_path}", file=sys.stderr)
        return 0  # benchmark failures are recorded, not raised

    with fixture_path.open("r", encoding="utf-8") as fh:
        questions_data = json.load(fh)

    # Support both a list and a dict with 'questions' key
    if isinstance(questions_data, list):
        all_questions = questions_data
    elif isinstance(questions_data, dict):
        all_questions = questions_data.get("questions", [])
    else:
        all_questions = []

    answerable = [q for q in all_questions if q.get("answerable") is True]

    root = Path.cwd()

    # Variant configurations
    variant_configs: dict[str, dict[str, float]] = {
        "GB05-01": {"dense_weight": 1.0, "sparse_weight": 0.0},
        "GB05-02": {"dense_weight": 0.0, "sparse_weight": 1.0},
        "GB05-03": {"dense_weight": 1.0, "sparse_weight": 1.0},
        "GB05-04": {"dense_weight": 1.0, "sparse_weight": 1.0, "top_k": 5.0},
    }

    if args.variant == "all":
        variants_to_run = list(variant_configs.keys())
    else:
        variants_to_run = [args.variant]

    variants_report: dict[str, object] = {}
    report: dict[str, object] = {
        "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
        "fixture": str(fixture_path),
        "answerable_count": len(answerable),
        "variants": variants_report,
    }

    try:
        retrieval_config = RetrievalConfig()
        retrieval_svc = RetrievalService(root, retrieval_config)
    except Exception as exc:
        print(f"Retrieval setup failed: {exc}", file=sys.stderr)
        retrieval_svc = None

    gen_config = GenerationConfig()
    try:
        provider: OllamaProvider | None = OllamaProvider(config=gen_config)
    except GenerationError:
        provider = None

    for variant_id in variants_to_run:
        v_cfg = variant_configs[variant_id]
        results: list[dict[str, object]] = []

        for q in answerable:
            query_text = q.get("question", "")
            t_start = time.perf_counter()
            answered = False
            abstained = False
            citation_count = 0
            layer4_warning = False
            error_msg: str | None = None

            try:
                if retrieval_svc is None:
                    raise RuntimeError("Retrieval service unavailable")


                top_k = v_cfg.get("top_k", 10.0)
                dense_w = v_cfg.get("dense_weight", 1.0)
                sparse_w = v_cfg.get("sparse_weight", 1.0)

                req = RetrievalRequest(
                    query=query_text,
                    top_k=int(top_k),
                    dense_weight=float(dense_w),
                    sparse_weight=float(sparse_w),
                )
                retrieval_resp = retrieval_svc.retrieve(req)

                if provider is None:
                    raise GenerationError(
                        "ERR-GEN-001", "Ollama unavailable"
                    )

                svc = GenerationService(
                    config=gen_config, ollama_provider=provider
                )
                gen_resp = svc.generate(query_text, retrieval_resp)
                answered = gen_resp.answer is not None
                abstained = gen_resp.abstention_reason is not None
                citation_count = len(gen_resp.citations)
                layer4_warning = any(
                    "ERR-GEN-011" in w
                    for w in gen_resp.diagnostics.warnings
                )
            except Exception as exc:
                error_msg = type(exc).__name__

            latency = (time.perf_counter() - t_start) * 1000
            results.append(
                {
                    "question": query_text[:80],  # truncate for report
                    "answered": answered,
                    "abstained": abstained,
                    "citation_count": citation_count,
                    "layer4_warning": layer4_warning,
                    "latency_ms": round(latency, 1),
                    "error": error_msg,
                }
            )

        # Aggregate
        total = len(results)
        answered_n = sum(1 for r in results if r["answered"])
        abstained_n = sum(1 for r in results if r["abstained"])
        from typing import cast as _cast
        cit_counts = [
            int(_cast(float, r["citation_count"])) for r in results
        ]
        lat_values = [float(_cast(float, r["latency_ms"])) for r in results]
        mean_cit = sum(cit_counts) / max(total, 1)
        mean_lat = sum(lat_values) / max(total, 1)

        variants_report[variant_id] = {
            "answer_rate": round(answered_n / max(total, 1), 3),
            "abstention_rate": round(abstained_n / max(total, 1), 3),
            "mean_citation_count": round(mean_cit, 2),
            "mean_latency_ms": round(mean_lat, 1),
            "results": results,
        }
        print(
            f"{variant_id}: answer_rate={answered_n}/{total} "
            f"abstention_rate={abstained_n}/{total} "
            f"mean_latency={mean_lat:.0f}ms"
        )

    # Write report
    ts = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%SZ")
    report_dir = Path("data/reports/generation")
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"benchmark_{ts}.json"
    try:
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nReport: {report_path}")
    except OSError as exc:
        print(f"Could not write report: {exc}", file=sys.stderr)

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "generate":
        return _run_generate(args)
    elif args.command == "benchmark":
        return _run_benchmark(args)
    else:
        parser.print_help()
        return 0


if __name__ == "__main__":
    sys.exit(main())
