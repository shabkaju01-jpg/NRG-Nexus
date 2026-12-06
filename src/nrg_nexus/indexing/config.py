import hashlib
from pathlib import Path
from typing import Annotated, Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

MODEL_NAME: Final = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION: Final = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
DIMENSION: Final = 384
MODEL_LIMIT = 256


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ChunkingConfig(Settings):
    parent_target_tokens: Annotated[int, Field(ge=500, le=800)] = 650
    parent_max_tokens: Annotated[int, Field(ge=500, le=800)] = 800
    child_target_tokens: Annotated[int, Field(ge=180, le=220)] = 200
    child_overlap_tokens: Annotated[int, Field(ge=30, le=40)] = 35

    @model_validator(mode="after")
    def validate_targets(self) -> Self:
        if self.parent_max_tokens < self.parent_target_tokens:
            raise ValueError("parent_max_tokens must cover parent_target_tokens")
        return self

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()[:8]


class EmbeddingConfig(Settings):
    model_name: Literal["sentence-transformers/all-MiniLM-L6-v2"] = MODEL_NAME
    model_revision: Literal["1110a243fdf4706b3f48f1d95db1a4f5529b4d41"] = MODEL_REVISION
    dimension: Literal[384] = DIMENSION
    device: Literal["cpu"] = "cpu"
    batch_size: Annotated[int, Field(ge=1, le=16)] = 16
    normalize_embeddings: Literal[True] = True
    trust_remote_code: Literal[False] = False
    local_files_only: Literal[True] = True


class CacheConfig(Settings):
    enabled: bool = True
    path: Path = Path("data/databases/embedding_cache.sqlite3")


class VectorStoreConfig(Settings):
    path: Path = Path("data/indexes/chroma")
    collection_prefix: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{3,40}$")] = (
        "nrg_nexus"
    )
    distance_metric: Literal["cosine"] = "cosine"


class RegistryConfig(Settings):
    path: Path = Path("data/databases/indexing.sqlite3")
    ingestion_path: Path = Path("data/databases/documents.sqlite3")
    processed_root: Path = Path("data/processed/documents")


class ExecutionConfig(Settings):
    max_workers: Literal[1] = 1
    allow_partial_documents: bool = False
    allow_remote_sources: Literal[False] = False
    log_document_content: Literal[False] = False


class LimitsConfig(Settings):
    max_documents_per_run: Annotated[int, Field(ge=1, le=1000)] = 100
    max_child_chunks_per_document: Annotated[int, Field(ge=1, le=10000)] = 2000
    max_artifact_bytes: Annotated[int, Field(ge=1024, le=128 * 1024**2)] = 32 * 1024**2


class IndexingConfig(Settings):
    enabled: bool = True
    chunking: ChunkingConfig = ChunkingConfig()
    embedding: EmbeddingConfig = EmbeddingConfig()
    cache: CacheConfig = CacheConfig()
    vector_store: VectorStoreConfig = VectorStoreConfig()
    registry: RegistryConfig = RegistryConfig()
    execution: ExecutionConfig = ExecutionConfig()
    limits: LimitsConfig = LimitsConfig()

    @property
    def fingerprint(self) -> str:
        payload = (
            self.chunking.model_dump_json()
            + self.embedding.model_dump_json()
            + self.vector_store.model_dump_json()
        )
        return hashlib.sha256(payload.encode()).hexdigest()[:8]

    def resolve_path(self, root: Path, path: Path) -> Path:
        base = root.resolve()
        candidate = base / path
        if ".." in path.parts or not candidate.is_relative_to(base):
            raise ValueError("Configured path must be contained in the repository")
        resolved = candidate.resolve()
        if not resolved.is_relative_to(base):
            raise ValueError("Configured path must be contained in the repository")
        return resolved
