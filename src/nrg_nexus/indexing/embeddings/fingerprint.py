import json
from importlib.metadata import version
from pathlib import Path

from ..chunking.base import digest
from ..config import EmbeddingConfig


def model_fingerprint(snapshot: Path, config: EmbeddingConfig) -> str:
    tokenizer = (snapshot / "tokenizer.json").read_text(encoding="utf-8")
    tokenizer_config = json.loads(
        (snapshot / "tokenizer_config.json").read_text(encoding="utf-8")
    )
    pooling = json.loads(
        (snapshot / "1_Pooling/config.json").read_text(encoding="utf-8")
    )
    metadata = {
        "model": config.model_name,
        "revision": config.model_revision,
        "tokenizer": digest(tokenizer),
        "tokenizer_config": tokenizer_config,
        "pooling": pooling,
        "normalize": config.normalize_embeddings,
        "dimension": config.dimension,
        "dependencies": {
            name: version(name)
            for name in ("sentence-transformers", "torch", "transformers", "tokenizers")
        },
    }
    return digest(json.dumps(metadata, sort_keys=True, separators=(",", ":")))[:16]
