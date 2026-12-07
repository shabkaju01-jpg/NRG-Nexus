from collections.abc import Sequence
from functools import cached_property, lru_cache
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer as FastTokenizer

from ..config import MODEL_LIMIT, EmbeddingConfig
from ..exceptions import ErrorCode, IndexingError
from .fingerprint import model_fingerprint
from .validation import validate_embedding

_MODEL_FILES = [
    "*.json",
    "1_Pooling/config.json",
    "model.safetensors",
    "vocab.txt",
]


def model_snapshot(config: EmbeddingConfig, *, provision: bool = False) -> Path:
    from huggingface_hub import snapshot_download

    try:
        return Path(
            snapshot_download(
                config.model_name,
                revision=config.model_revision,
                local_files_only=not provision,
                allow_patterns=_MODEL_FILES,
            )
        )
    except (OSError, ValueError) as error:
        raise IndexingError(
            ErrorCode.MODEL_NOT_AVAILABLE, "Run provision-model"
        ) from error


@lru_cache(maxsize=1)
def _model(snapshot: Path) -> Any:
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(
        str(snapshot),
        device="cpu",
        trust_remote_code=False,
        local_files_only=True,
        model_kwargs={"use_safetensors": True},
    )
    if model.max_seq_length != MODEL_LIMIT:
        raise IndexingError(ErrorCode.MODEL_NOT_AVAILABLE, "Unexpected sequence limit")
    return model


class ModelTokenizer:
    def __init__(self, tokenizer: Any) -> None:
        self._tokenizer = tokenizer

    def count(self, text: str) -> int:
        encoded = self._tokenizer(text, add_special_tokens=True, truncation=False)
        return len(encoded["input_ids"])

    def offsets(self, text: str) -> list[tuple[int, int]]:
        encoded = self._tokenizer(
            text,
            add_special_tokens=False,
            return_offsets_mapping=True,
            truncation=False,
        )
        return [(start, end) for start, end in encoded["offset_mapping"] if end > start]


class SnapshotTokenizer:
    """Tokenize chunk candidates directly from the pinned model snapshot."""

    def __init__(self, snapshot: Path) -> None:
        self.tokenizer = FastTokenizer.from_file(str(snapshot / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()

    def count(self, text: str) -> int:
        return len(self.tokenizer.encode(text).ids)

    def offsets(self, text: str) -> list[tuple[int, int]]:
        return [
            (start, end)
            for start, end in self.tokenizer.encode(
                text, add_special_tokens=False
            ).offsets
            if end > start
        ]


class SentenceTransformerProvider:
    def __init__(self, config: EmbeddingConfig) -> None:
        self.config = config

    @cached_property
    def snapshot(self) -> Path:
        return model_snapshot(self.config)

    @cached_property
    def fingerprint(self) -> str:
        try:
            return model_fingerprint(self.snapshot, self.config)
        except (OSError, ValueError) as error:
            raise IndexingError(
                ErrorCode.MODEL_NOT_AVAILABLE, "Run provision-model"
            ) from error

    @cached_property
    def model(self) -> Any:
        try:
            return _model(self.snapshot)
        except (OSError, ValueError, RuntimeError) as error:
            raise IndexingError(
                ErrorCode.MODEL_NOT_AVAILABLE, "Run provision-model"
            ) from error

    @cached_property
    def tokenizer(self) -> ModelTokenizer:
        return ModelTokenizer(self.model.tokenizer)

    @cached_property
    def chunk_tokenizer(self) -> SnapshotTokenizer:
        return SnapshotTokenizer(self.snapshot)

    def embed(self, inputs: Sequence[str]) -> list[tuple[float, ...]]:
        import torch

        # TD-019: Pre-embed assertion — count tokens with truncation=False so
        # oversized input raises an error instead of being silently truncated.
        for item in inputs:
            token_count = self.tokenizer.count(item)
            if token_count > MODEL_LIMIT:
                raise IndexingError(
                    ErrorCode.RESOURCE_LIMIT_EXCEEDED,
                    f"Embedding input has {token_count} tokens,"
                    f" exceeds limit {MODEL_LIMIT}",
                )
        if not inputs:
            return []
        with torch.inference_mode():
            values = self.model.encode(
                list(inputs),
                batch_size=self.config.batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        return [validate_embedding(row) for row in values]
