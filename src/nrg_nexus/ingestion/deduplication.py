from pathlib import Path
from typing import Literal

from .registry import DocumentRegistry


class DuplicateChecker:
    def __init__(self, registry: DocumentRegistry) -> None:
        self.registry = registry

    def check(
        self,
        document_id: str,
        content_sha256: str,
        parser_version: str,
        config_fp: str | None = None,
    ) -> Literal["new", "unchanged", "modified"]:
        current = self.registry.get_current_version(document_id)
        if current is None:
            return "new"
        if (
            current["content_sha256"] == content_sha256
            and current["parser_version"] == parser_version
            and (
                config_fp is None
                or current["ingestion_config_fingerprint"] == config_fp
            )
            and Path(current["artifact_path"]).is_file()
        ):
            return "unchanged"
        return "modified"
