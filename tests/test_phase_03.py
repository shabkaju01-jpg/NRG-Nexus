from datetime import UTC, datetime

from nrg_nexus.indexing.config import DIMENSION, MODEL_LIMIT, IndexingConfig
from nrg_nexus.indexing.embeddings.validation import validate_embedding
from nrg_nexus.indexing.models import IndexingReport
from nrg_nexus.indexing.reporting import summarize


def test_phase_03_contract():
    config = IndexingConfig()
    assert config.embedding.device == "cpu"
    assert config.embedding.dimension == DIMENSION == 384
    assert config.chunking.child_target_tokens < MODEL_LIMIT == 256
    assert config.vector_store.distance_metric == "cosine"
    assert len(validate_embedding((1.0,) + (0.0,) * 383)) == DIMENSION
    report = IndexingReport(run_id="fixture", started_at=datetime.now(UTC))
    assert summarize(report)["cache_hit_rate"] == 0
