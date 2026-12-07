from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from nrg_nexus.indexing.config import IndexingConfig


class RetrievalConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = True
    top_k: Annotated[int, Field(ge=1, le=50)] = 10
    rrf_k: Annotated[int, Field(ge=10, le=200)] = 60
    dense_weight: Annotated[float, Field(ge=0.0, le=1.0)] = 1.0
    sparse_weight: Annotated[float, Field(ge=0.0, le=1.0)] = 1.0
    parent_budget_tokens: Annotated[int, Field(ge=100, le=4000)] = 2000
    sparse_db_path: Path = Path("data/databases/sparse_index.sqlite3")
    report_dir: Path = Path("data/reports/retrieval")
    indexing: IndexingConfig = Field(default_factory=IndexingConfig)
