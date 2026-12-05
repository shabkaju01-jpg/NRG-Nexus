from .hashing import sha256_text
from .registry import DocumentRegistry


class VersionManager:
    def __init__(self, registry: DocumentRegistry) -> None:
        self.registry = registry

    def next_version_number(self, document_id: str) -> int:
        return self.registry.max_version_number(document_id) + 1

    @staticmethod
    def compute_version_id(
        document_id: str, content_sha256: str, parser_version: str
    ) -> str:
        return sha256_text(f"{document_id}:{content_sha256}:{parser_version}")[:16]
