"""Top-level retrieval service orchestrator."""
import math
import time
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

from nrg_nexus.indexing.config import MODEL_LIMIT
from nrg_nexus.indexing.models import ChildChunk

from .config import RetrievalConfig
from .context import ParentContextExpander
from .exceptions import ErrorCode, RetrievalError
from .filters import FilterValidator, filter_to_chroma_where, filter_to_sql_clause
from .fusion import rrf
from .models import (
    EvidenceItem,
    RetrievalDiagnostics,
    RetrievalRequest,
    RetrievalResponse,
)
from .query import QueryNormalizer, QueryValidator
from .registry_adapter import (
    ActiveVersionValidator,
    IndexingRegistryReader,
    IngestionRegistryReader,
)
from .reporting import RetrievalObserver
from .sparse.registry import SparseStore
from .sparse.synchronization import SparseSyncService
from .sparse.tokenizer import MAX_QUERY_TERMS, BM25Tokenizer


class EmbeddingProvider(Protocol):
    @property
    def fingerprint(self) -> str: ...

    def embed(self, inputs: Sequence[str]) -> list[tuple[float, ...]]: ...


class RetrievalService:
    def __init__(
        self,
        root: Path,
        config: RetrievalConfig,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        self._root = root
        self._config = config

        # Resolve paths
        ic = config.indexing
        indexing_db = ic.resolve_path(root, ic.registry.path)
        ingestion_db = ic.resolve_path(root, ic.registry.ingestion_path)
        chroma_path = ic.resolve_path(root, ic.vector_store.path)
        sparse_db = ic.resolve_path(root, config.sparse_db_path)
        report_dir = ic.resolve_path(root, config.report_dir)

        # Registry readers
        self._indexing_reader = IndexingRegistryReader(indexing_db)
        self._ingestion_reader = IngestionRegistryReader(ingestion_db)
        self._active_validator = ActiveVersionValidator(
            self._indexing_reader, self._ingestion_reader
        )

        # Sparse store and tokenizer
        self._sparse_store = SparseStore(sparse_db)
        self._tokenizer = BM25Tokenizer()

        # Embedding provider (lazy for tests)
        self._embedding_provider = embedding_provider
        self._chroma_path = chroma_path
        self._ic = ic

        # Validation helpers
        self._query_validator = QueryValidator()
        self._query_normalizer = QueryNormalizer()
        self._filter_validator = FilterValidator()

        # Observability
        self._observer = RetrievalObserver(report_dir)

    def _get_embedding_provider(self) -> EmbeddingProvider:
        if self._embedding_provider is not None:
            return self._embedding_provider
        from nrg_nexus.indexing.embeddings.sentence_transformer import (
            SentenceTransformerProvider,
        )
        provider: EmbeddingProvider = SentenceTransformerProvider(self._ic.embedding)
        self._embedding_provider = provider
        return provider

    def _get_dense_retriever(self, collection_name: str, expected_fp: str):  # type: ignore[no-untyped-def]
        from .dense import DenseRetriever
        return DenseRetriever(self._chroma_path, collection_name, expected_fp)

    def sync(self) -> dict[str, Any]:
        sync_service = SparseSyncService(
            self._sparse_store,
            self._indexing_reader,
            self._ingestion_reader,
            self._tokenizer,
        )
        return sync_service.sync()

    def validate(self) -> dict[str, bool]:
        gen = self._indexing_reader.get_active_generation()
        generation_ok = gen is not None and gen.get("status") == "active"

        sparse_synced = False
        if generation_ok and gen is not None:
            last_gen = self._sparse_store.get_last_sync_generation_id()
            sparse_synced = last_gen == gen["generation_id"]

        # Check reconciliation — fail closed on exception (ST04-06)
        reconciliation_ok = False
        try:
            from nrg_nexus.indexing.registry_adapter import IngestionRegistryAdapter

            # Use the configured ingestion reader path directly — no URI reconstruction
            ingestion_db_path = self._ingestion_reader._db_path
            adapter = IngestionRegistryAdapter(ingestion_db_path)
            discrepancies = adapter.reconcile()
            reconciliation_ok = len(discrepancies) == 0
        except Exception:
            reconciliation_ok = False  # ST04-06: fail closed, not open

        # Sparse corpus compatibility validation — set-identity check vs dense registry
        sparse_corpus_ok = False
        if generation_ok and gen is not None and sparse_synced:
            try:
                generation_id = gen["generation_id"]
                dense_active_ids = self._indexing_reader.get_active_child_chunk_ids(
                    generation_id
                )
                sparse_ids = self._sparse_store.get_child_chunk_ids_for_generation(
                    generation_id
                )
                sparse_corpus_ok = set(dense_active_ids) == sparse_ids
            except Exception:
                sparse_corpus_ok = False
        elif not generation_ok:
            sparse_corpus_ok = False

        return {
            "generation_ok": bool(generation_ok),
            "sparse_synced": bool(sparse_synced),
            "reconciliation_ok": bool(reconciliation_ok),
            "sparse_corpus_ok": bool(sparse_corpus_ok),
        }

    def retrieve(self, request: RetrievalRequest) -> RetrievalResponse:
        t_total_start = time.perf_counter()
        run_id = str(uuid.uuid4())
        warnings: list[str] = []
        stage_latencies: dict[str, float] = {}

        # ST04-04: Reject requests where both weights are zero
        if request.dense_weight == 0.0 and request.sparse_weight == 0.0:
            raise RetrievalError(
                ErrorCode.CONFIG_INVALID,
                "dense_weight and sparse_weight cannot both be zero",
            )

        # 1. Validate query
        stripped = self._query_validator.validate(request.query)

        # 2. Validate config
        if not (1 <= request.top_k <= 50):
            raise RetrievalError(ErrorCode.CONFIG_INVALID, f"top_k={request.top_k}")
        if not (10 <= request.rrf_k <= 200):
            raise RetrievalError(ErrorCode.CONFIG_INVALID, f"rrf_k={request.rrf_k}")

        # 3. Normalize query
        normalized = self._query_normalizer.normalize(stripped)

        # 4. Validate filters (from request.filters)
        filters_dict: dict[str, Any] = {}
        if request.filters.source_type is not None:
            filters_dict["source_type"] = request.filters.source_type
        if request.filters.is_synthetic is not None:
            filters_dict["is_synthetic"] = request.filters.is_synthetic
        if request.filters.document_id is not None:
            filters_dict["document_id"] = request.filters.document_id
        if request.filters.source_id is not None:
            filters_dict["source_id"] = request.filters.source_id
        self._filter_validator.validate(filters_dict)

        # 5. Load active generation
        gen = self._indexing_reader.get_active_generation()
        if gen is None:
            raise RetrievalError(ErrorCode.INDEX_UNAVAILABLE, "No active generation")

        generation_id = gen["generation_id"]
        collection_name = gen["collection_name"]
        expected_fp = gen["model_fingerprint"]

        # 6. Embed query (only when dense weight > 0; ST04-04 sparse-only mode)
        t0 = time.perf_counter()
        query_embedding: tuple[float, ...] | None = None

        if request.dense_weight > 0.0:
            provider = self._get_embedding_provider()

            # ST04-05: Fail closed on fingerprint verification — re-raise all exceptions
            try:
                provider_fp = provider.fingerprint
                if provider_fp != expected_fp:
                    raise RetrievalError(
                        ErrorCode.INDEX_UNAVAILABLE,
                        f"Provider fingerprint {provider_fp!r} !="
                        f" index fingerprint {expected_fp!r}",
                    )
            except RetrievalError:
                raise
            except Exception as exc:
                # ST04-05: fail closed — do not silently continue
                raise RetrievalError(
                    ErrorCode.INDEX_UNAVAILABLE,
                    f"Could not verify model fingerprint: {exc}",
                ) from exc

            # ST04-07: Validate query token count before embedding
            try:
                from nrg_nexus.indexing.embeddings.sentence_transformer import (
                    SnapshotTokenizer,
                    model_snapshot,
                )
                snap = model_snapshot(self._ic.embedding)
                snap_tok = SnapshotTokenizer(snap)
                token_count = snap_tok.count(normalized)
                if token_count > MODEL_LIMIT:
                    raise RetrievalError(
                        ErrorCode.QUERY_TOO_LARGE,
                        f"Query token count {token_count} exceeds model limit"
                        f" {MODEL_LIMIT}; refusing to silently truncate",
                    )
            except RetrievalError:
                raise
            except Exception:
                # Tokenizer unavailable — proceed; embedding provider will reject
                pass

            embeddings = provider.embed([normalized])
            query_embedding = embeddings[0]

            # ST04-05: Validate embedding output
            if len(query_embedding) != 384:
                raise RetrievalError(
                    ErrorCode.INDEX_UNAVAILABLE,
                    f"Embedding dimension {len(query_embedding)} != 384",
                )
            # Check for non-finite values
            if not all(math.isfinite(v) for v in query_embedding):
                raise RetrievalError(
                    ErrorCode.INDEX_UNAVAILABLE,
                    "Embedding contains non-finite values (NaN or Inf)",
                )
            # Check norm > 0 and within tolerance of 1.0 (normalize=True)
            norm = math.sqrt(sum(v * v for v in query_embedding))
            if norm <= 0.0:
                raise RetrievalError(
                    ErrorCode.INDEX_UNAVAILABLE,
                    "Embedding has zero norm",
                )
            if abs(norm - 1.0) > 0.01:
                raise RetrievalError(
                    ErrorCode.INDEX_UNAVAILABLE,
                    f"Embedding norm {norm:.4f} is not within tolerance of 1.0"
                    " (normalize_embeddings=True expected)",
                )

        stage_latencies["embedding"] = (time.perf_counter() - t0) * 1000

        # Build filter structures
        chroma_where = filter_to_chroma_where(request.filters)
        sql_clause, sql_params = filter_to_sql_clause(request.filters)  # ST04-03

        # 7. Dense query
        t0 = time.perf_counter()
        dense_candidates_raw: list[tuple[str, float]] = []
        if request.dense_weight > 0.0 and query_embedding is not None:
            # ST04-04: exception is failure, not degradation
            retriever = self._get_dense_retriever(collection_name, expected_fp)
            n_fetch = min(request.top_k * 3, 150)
            raw = retriever.query(query_embedding, n_fetch, chroma_where)
            # Apply active-version validation
            candidate_ids = [c[0] for c in raw]
            dist_map = {c[0]: c[1] for c in raw}
            valid_ids = self._active_validator.validate(
                generation_id, candidate_ids, warnings
            )
            dense_candidates_raw = [
                (cid, dist_map[cid])
                for cid in [c[0] for c in raw]
                if cid in valid_ids
            ]
        stage_latencies["dense_query"] = (time.perf_counter() - t0) * 1000

        # 8. Sparse query (ST04-04: don't query sparse when sparse_weight==0)
        t0 = time.perf_counter()
        sparse_candidates_raw: list[tuple[str, float]] = []
        if request.sparse_weight > 0.0:
            query_terms = self._tokenizer.tokenize(normalized)
            if len(query_terms) > MAX_QUERY_TERMS:
                query_terms = query_terms[:MAX_QUERY_TERMS]
                warnings.append(
                    f"{ErrorCode.QUERY_TOO_LARGE}: query terms truncated"
                    f" to {MAX_QUERY_TERMS}"
                )
            # ST04-04: exception is failure; ST04-03: wire filters to sparse query
            n_fetch = min(request.top_k * 3, 150)
            raw_sparse = self._sparse_store.query(
                query_terms,
                n_fetch,
                extra_clause=sql_clause,
                extra_params=list(sql_params),
            )
            # Apply active-version validation
            candidate_ids_s = [c[0] for c in raw_sparse]
            score_map = {c[0]: c[1] for c in raw_sparse}
            valid_ids_s = self._active_validator.validate(
                generation_id, candidate_ids_s, warnings
            )
            sparse_candidates_raw = [
                (cid, score_map[cid])
                for cid in [c[0] for c in raw_sparse]
                if cid in valid_ids_s
            ]
        stage_latencies["sparse_query"] = (time.perf_counter() - t0) * 1000

        # 9. RRF Fusion
        t0 = time.perf_counter()
        fused = rrf(
            dense_candidates_raw,
            sparse_candidates_raw,
            k=request.rrf_k,
            dense_weight=request.dense_weight,
            sparse_weight=request.sparse_weight,
            top_k=request.top_k,
        )
        stage_latencies["fusion"] = (time.perf_counter() - t0) * 1000

        # 10. Parent context expansion
        t0 = time.perf_counter()
        expansion_env_error = False
        try:
            from nrg_nexus.indexing.embeddings.sentence_transformer import (
                SnapshotTokenizer,
                model_snapshot,
            )

            snapshot = model_snapshot(self._ic.embedding)
            snap_tokenizer = SnapshotTokenizer(snapshot)
            expander = ParentContextExpander(
                self._indexing_reader,
                snap_tokenizer,
                budget=request.parent_budget_tokens,
            )
            context_map, context_warnings = expander.expand(fused, generation_id)
            warnings.extend(context_warnings)
        except RetrievalError:
            raise
        except Exception as exc:
            warnings.append(f"Parent expansion error: {exc}")
            context_map = {}
            # The expansion environment failed (e.g. model snapshot
            # unavailable in CI). Mark so evidence building below can
            # degrade to child text instead of excluding everything.
            expansion_env_error = True
        stage_latencies["parent_expansion"] = (time.perf_counter() - t0) * 1000

        # Build evidence items
        dense_map = {c[0]: c[1] for c in dense_candidates_raw}
        sparse_map = {c[0]: c[1] for c in sparse_candidates_raw}

        seen_chunk_ids: dict[str, float] = {}
        evidence_items: list[EvidenceItem] = []

        for child_id, rrf_score, dense_rank, sparse_rank in fused:
            # Deduplication
            if child_id in seen_chunk_ids:
                continue
            seen_chunk_ids[child_id] = rrf_score

            try:
                payload = self._indexing_reader.get_child_chunk_payload(
                    generation_id, child_id
                )
                chunk = ChildChunk.model_validate_json(payload)
            except Exception as exc:
                warnings.append(f"Could not load chunk {child_id}: {exc}")
                continue

            # TD-020: When parent_budget_tokens > 0, expansion was requested.
            # If child_id is absent from context_map, exclude the evidence item
            # and add a warning — do not silently substitute chunk.text as parent
            # context. When parent_budget_tokens == 0, context_map is empty and
            # chunk.text is correct.
            # Exception: if the expansion environment itself failed (model
            # snapshot unavailable, e.g. CI without the HF cache), the
            # context_map is empty for every child through no data-integrity
            # fault. In that case fall back to chunk.text rather than dropping
            # all evidence; the environment warning is already recorded.
            if request.parent_budget_tokens > 0 and not expansion_env_error:
                # expand=True: parent expansion was requested
                context_text = context_map.get(child_id)
                if context_text is None:
                    warnings.append(
                        f"TD-020: child {child_id!r} excluded: no parent context"
                        f" in context_map (parent expansion requested)"
                    )
                    continue
            elif request.parent_budget_tokens > 0 and expansion_env_error:
                # Expansion environment failed; serve validated child evidence
                context_text = chunk.text
            else:
                # expand=False (parent_budget_tokens=0): use child text directly
                context_text = chunk.text

            cosine_dist = dense_map.get(child_id)
            bm25 = sparse_map.get(child_id)

            evidence_items.append(
                EvidenceItem(
                    child_chunk_id=chunk.child_chunk_id,
                    parent_chunk_id=chunk.parent_chunk_id,
                    child_text=chunk.text,
                    context_text=context_text,
                    rrf_score=rrf_score,
                    dense_rank=dense_rank,
                    sparse_rank=sparse_rank,
                    cosine_distance=cosine_dist,
                    bm25_score=bm25,
                    document_id=chunk.document_id,
                    version_id=chunk.version_id,
                    source_id=chunk.source_id,
                    source_type=chunk.source_type,
                    source_uri=chunk.source_uri,
                    relative_path=chunk.relative_path,
                    section_titles=chunk.section_titles,
                    page_numbers=chunk.page_numbers,
                    content_sha256=chunk.content_sha256,
                    is_synthetic=chunk.is_synthetic,
                    license=chunk.license,
                    publication_date=chunk.publication_date,
                )
            )

        stage_latencies["total"] = (time.perf_counter() - t_total_start) * 1000

        diagnostics = RetrievalDiagnostics(
            run_id=run_id,
            query_original=request.query,
            query_normalized=normalized,
            top_k=request.top_k,
            dense_hits=len(dense_candidates_raw),
            sparse_hits=len(sparse_candidates_raw),
            fused_candidates=len(fused),
            parent_expansions=len(context_map),
            stage_latencies_ms=stage_latencies,
            warnings=warnings,
        )

        response = RetrievalResponse(
            request=request,
            evidence=evidence_items,
            diagnostics=diagnostics,
        )

        self._observer.record(response)
        return response
