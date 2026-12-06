"""Dataset loading for retrieval evaluation."""
import json
from pathlib import Path

from .models import EvaluationQuery


def load_queries(path: Path) -> list[EvaluationQuery]:
    """Load evaluation queries from a JSON fixture file."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return [EvaluationQuery(**item) for item in data]
