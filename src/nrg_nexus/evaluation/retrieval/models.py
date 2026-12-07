"""Data models for retrieval evaluation."""
from pydantic import BaseModel, ConfigDict, Field


class EvaluationQuery(BaseModel):
    model_config = ConfigDict(frozen=True)

    query_id: str
    query: str
    relevant_chunk_ids: list[str] = Field(default_factory=list)


class MetricsAtK(BaseModel):
    model_config = ConfigDict(frozen=True)

    k: int
    recall: float
    precision: float
    ndcg: float


class EvaluationResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    query_id: str
    retrieved_chunk_ids: list[str]
    metrics: list[MetricsAtK]
    mrr: float
