"""Evaluation reporting."""
import json
from pathlib import Path

from .models import EvaluationResult


def write_report(results: list[EvaluationResult], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report = [r.model_dump() for r in results]
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
