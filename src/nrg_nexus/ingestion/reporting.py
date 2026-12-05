import json
import logging

from .models import DocumentOutcome


class IngestionReporter:
    def __init__(self, logger: logging.Logger | None = None) -> None:
        self.logger = logger if logger is not None else logging.getLogger(__name__)

    def emit(self, run_id: str, outcome: DocumentOutcome) -> None:
        self.logger.info(
            json.dumps(
                {
                    "run_id": run_id,
                    **outcome.model_dump(exclude={"artifact_path"}),
                }
            )
        )
