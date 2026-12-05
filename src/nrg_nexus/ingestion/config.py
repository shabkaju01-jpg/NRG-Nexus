import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from .hashing import sha256_text

Extension = Literal[".pdf", ".docx", ".md", ".txt"]
EXTENSIONS: tuple[Extension, ...] = (".pdf", ".docx", ".md", ".txt")


class IngestionConfig(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    enabled: bool = True
    allowed_extensions: list[Extension] = Field(
        default_factory=lambda: list(EXTENSIONS)
    )
    max_file_size_mb: PositiveInt = 25
    max_pdf_pages: PositiveInt = 500
    max_extracted_characters: PositiveInt = 2_000_000
    max_docx_uncompressed_mb: PositiveInt = 100
    max_workers: Literal[1] = 1
    verify_manifest_checksum: bool = True
    follow_symlinks: bool = False
    allow_remote_sources: Literal[False] = False
    preserve_page_boundaries: bool = True
    preserve_version_history: Literal[True] = True
    registry_path: str = "data/databases/documents.sqlite3"
    processed_path: str = "data/processed/documents"
    log_document_content: Literal[False] = False

    def config_fingerprint(self) -> str:
        fields = self.model_dump(
            include={
                "max_pdf_pages",
                "max_extracted_characters",
                "max_docx_uncompressed_mb",
                "preserve_page_boundaries",
            }
        )
        return sha256_text(json.dumps(fields, sort_keys=True))[:8]
