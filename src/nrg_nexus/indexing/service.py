import sqlite3
from collections.abc import Callable, Iterator
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from nrg_nexus.ingestion.models import NormalizedDocument
from nrg_nexus.ingestion.registry import Row

from .artifact_reader import ArtifactReader
from .chunking.child import ChildChunker
from .chunking.parent import ParentChunker
from .config import IndexingConfig
from .eligibility import EligibilityPolicy
from .embeddings.base import EmbeddingProvider
from .embeddings.cache import CacheRepository
from .embeddings.sentence_transformer import SentenceTransformerProvider
from .embeddings.validation import validate_embedding
from .exceptions import ErrorCode, IndexingError
from .models import ChildChunk, DocumentOutcome, IndexingReport
from .reconciliation import Reconciler
from .registry import IndexingRegistry
from .registry_adapter import IngestionRegistryAdapter
from .reporting import record
from .tokenizer import Tokenizer
from .vector_store.base import VectorStore, VectorWrite
from .vector_store.chroma import ChromaVectorStore
from .versioning import IndexManager


class IndexingService:
    def __init__(
        self,
        root: Path,
        config: IndexingConfig,
        provider: EmbeddingProvider | None = None,
        vector_factory: Callable[..., VectorStore] = ChromaVectorStore,
    ) -> None:
        self.root = root.resolve()
        self.config = config
        self.provider = provider or SentenceTransformerProvider(config.embedding)
        self.vector_factory = vector_factory
        registry = config.registry
        self.registry = IndexingRegistry(config.resolve_path(root, registry.path))
        self.ingestion = IngestionRegistryAdapter(
            config.resolve_path(root, registry.ingestion_path)
        )
        cache_path = config.resolve_path(root, config.cache.path)
        self.cache = CacheRepository(cache_path) if config.cache.enabled else None
        self.vector_path = config.resolve_path(root, config.vector_store.path)
        self.report_path = config.resolve_path(root, Path("data/reports/indexing"))
        self.reader = ArtifactReader(
            root,
            config.resolve_path(root, registry.processed_root),
            config.limits.max_artifact_bytes,
        )
        self.policy = EligibilityPolicy(
            allow_partial=config.execution.allow_partial_documents
        )
        if self.registry.path in {
            cache_path,
            config.resolve_path(root, registry.ingestion_path),
        }:
            raise ValueError("Index registry must use a dedicated database")
        if self.cache and cache_path == config.resolve_path(
            root, registry.ingestion_path
        ):
            raise ValueError("Embedding cache must use a dedicated database")

    def _new_report(self) -> IndexingReport:
        return IndexingReport(run_id=uuid4().hex, started_at=datetime.now(UTC))

    def _discover(self) -> Iterator[tuple[Row, Row | None, DocumentOutcome]]:
        if not self.config.enabled:
            return
        documents = self.ingestion.list_documents()
        if len(documents) > self.config.limits.max_documents_per_run:
            raise IndexingError(ErrorCode.RESOURCE_LIMIT_EXCEEDED, "Document count")
        for document in documents:
            document_id = document["document_id"]
            version = self.ingestion.get_current_version(document_id)
            outcome = DocumentOutcome(
                document_id=document_id,
                source_id=document["source_id"],
                version_id=version["version_id"] if version else None,
                status="planned",
            )
            reason = (
                self.policy.skip_reason(document, version)
                if version
                else "no_current_version"
            )
            if reason:
                outcome.status = "skipped"
                outcome.reason = reason
            yield document, version, outcome

    def plan(self) -> IndexingReport:
        report = self._new_report()
        tokenizer: Tokenizer | None = None
        if isinstance(self.provider, SentenceTransformerProvider):
            try:
                tokenizer = self.provider.chunk_tokenizer
            except (IndexingError, OSError, ValueError):
                pass
        for document, version, outcome in self._discover():
            report.outcomes.append(outcome)
            if version and outcome.status == "planned":
                try:
                    artifact = self.reader.read(document, version)
                    if tokenizer is None:
                        outcome.reason = "local_tokenizer_unavailable"
                    else:
                        parents = ParentChunker(self.config.chunking, tokenizer)
                        children = ChildChunker(self.config.chunking, tokenizer)
                        count = 0
                        for parent in parents.split(artifact):
                            for _ in children.split(artifact, parent):
                                count += 1
                                if (
                                    count
                                    > self.config.limits.max_child_chunks_per_document
                                ):
                                    raise IndexingError(
                                        ErrorCode.RESOURCE_LIMIT_EXCEEDED
                                    )
                        outcome.estimated_child_chunks = count
                        report.estimated_child_chunks += count
                except IndexingError as error:
                    outcome.status = "failed"
                    outcome.error_code = error.code
        report.completed_at = datetime.now(UTC)
        return report

    def _store(self, manifest: sqlite3.Row, *, create: bool) -> VectorStore:
        path = self.config.resolve_path(self.root, Path(manifest["store_path"]))
        if not create and not (path / "chroma.sqlite3").is_file():
            raise IndexingError(ErrorCode.COLLECTION_MISSING)
        return self.vector_factory(
            path,
            manifest["collection_name"],
            manifest["model_fingerprint"],
            manifest["chunking_config_fp"],
            manifest["indexing_config_fp"],
            create=create,
        )

    def _reconciler(self, connection: sqlite3.Connection) -> Reconciler:
        return Reconciler(connection, self._store, self.provider, self.cache)

    def _check_health(self, connection: sqlite3.Connection) -> None:
        result = self._reconciler(connection).run(repair=True)
        if result.inconsistent:
            raise IndexingError(ErrorCode.INDEX_INCONSISTENT, "Registry counts")

    def _embeddings(
        self, children: list[ChildChunk], fingerprint: str, report: IndexingReport
    ) -> list[tuple[float, ...]]:
        vectors: list[tuple[float, ...]] = []
        batch_size = self.config.embedding.batch_size
        for start in range(0, len(children), batch_size):
            batch = children[start : start + batch_size]
            available = [
                self.cache.get(child.embedding_input_sha256, fingerprint)
                if self.cache
                else None
                for child in batch
            ]
            missing = [
                child.embedding_input_text
                for child, vector in zip(batch, available, strict=True)
                if vector is None
            ]
            report.cache_misses += len(missing) if self.cache else 0
            report.cache_hits += len(batch) - len(missing)
            computed = self.provider.embed(missing) if missing else []
            if len(computed) != len(missing):
                raise IndexingError(
                    ErrorCode.INVALID_EMBEDDING, "Unexpected batch size"
                )
            report.embeddings_generated += len(computed)
            pending = iter(computed)
            for child, vector in zip(batch, available, strict=True):
                if vector is None:
                    vector = validate_embedding(next(pending))
                    if self.cache:
                        self.cache.put(
                            child.embedding_input_sha256, fingerprint, vector
                        )
                vectors.append(vector)
        return vectors

    def _stage(
        self,
        artifact: NormalizedDocument,
        generation: str,
        manager: IndexManager,
        store: VectorStore,
        report: IndexingReport,
        fingerprint: str,
    ) -> None:
        started = perf_counter()
        provider = self.provider
        if isinstance(provider, SentenceTransformerProvider):
            _ = provider.model
        if "model_load" not in report.durations_ms:
            self._timing(report, "model_load", started)
        started = perf_counter()
        tokenizer = (
            provider.chunk_tokenizer
            if isinstance(provider, SentenceTransformerProvider)
            else provider.tokenizer
        )
        parents = []
        children = []
        child_chunker = ChildChunker(self.config.chunking, tokenizer)
        for context in ParentChunker(self.config.chunking, tokenizer).split(artifact):
            parents.append(context.chunk)
            for child in child_chunker.split(artifact, context):
                children.append(child)
                if len(children) > self.config.limits.max_child_chunks_per_document:
                    raise IndexingError(
                        ErrorCode.RESOURCE_LIMIT_EXCEEDED, "Child chunks"
                    )
        if not children:
            raise IndexingError(ErrorCode.ARTIFACT_INVALID, "No indexable segments")
        self._timing(report, "chunking", started)
        started = perf_counter()
        vectors = self._embeddings(children, fingerprint, report)
        self._timing(report, "embedding", started)
        started = perf_counter()
        manager.stage(generation, parents, children)
        writes: list[VectorWrite] = [
            (f"{generation}:{chunk.child_chunk_id}", chunk, vector)
            for chunk, vector in zip(children, vectors, strict=True)
        ]
        try:
            store.upsert(generation, writes)
            manager.validate_document(generation, artifact.document_id, store.ids())
        except IndexingError as error:
            if error.code != ErrorCode.INDEX_INCONSISTENT:
                raise
            store.upsert(generation, writes)
            manager.validate_document(generation, artifact.document_id, store.ids())
        self._timing(report, "persistence", started)
        report.parent_chunks += len(parents)
        report.child_chunks += len(children)
        report.vectors_written += len(children)

    @staticmethod
    def _timing(report: IndexingReport, name: str, started: float) -> None:
        report.durations_ms[name] = (
            report.durations_ms.get(name, 0) + (perf_counter() - started) * 1000
        )

    def _verify_current(self, document_id: str, version_id: str | None) -> None:
        current = self.ingestion.get_current_version(document_id)
        if current is None or current["version_id"] != version_id:
            raise IndexingError(
                ErrorCode.INDEX_INCONSISTENT, "Upstream version changed"
            )

    def index(self, *, rebuild: bool = False) -> IndexingReport:
        report = self._new_report()
        started = perf_counter()
        discovered = list(self._discover())
        if not self.config.enabled:
            report.completed_at = datetime.now(UTC)
            return report
        with self.registry.writer() as connection:
            manager = IndexManager(connection)
            manager.recover_staging()
            if not rebuild:
                self._check_health(connection)
            active = manager.active_generation()
            versions = manager.active_versions()
            fingerprint = self.provider.fingerprint if discovered or active else ""
            compatible = bool(
                active
                and active["model_fingerprint"] == fingerprint
                and active["indexing_config_fp"] == self.config.fingerprint
            )
            if active and not compatible and not rebuild:
                raise IndexingError(
                    ErrorCode.COLLECTION_INCOMPATIBLE, "Run rebuild --yes"
                )
            report.model_fingerprint = fingerprint
            generation = report.run_id
            collection = (
                active["collection_name"]
                if active and compatible
                else f"{self.config.vector_store.collection_prefix}_{fingerprint}_v1"
            )
            if active and not compatible:
                collection = (
                    f"{self.config.vector_store.collection_prefix}_{generation}_v1"
                )
            staged: list[DocumentOutcome] = []
            store: VectorStore | None = None
            for document, version, outcome in discovered:
                report.outcomes.append(outcome)
                if outcome.status == "skipped" or version is None:
                    continue
                doc_started = perf_counter()
                try:
                    artifact = self.reader.read(document, version)
                    if (
                        compatible
                        and not rebuild
                        and versions.get(outcome.document_id) == outcome.version_id
                    ):
                        outcome.status = "unchanged"
                        continue
                    if store is None:
                        manager.start(
                            generation,
                            collection,
                            self.vector_path.relative_to(self.root).as_posix(),
                            fingerprint,
                            self.config.fingerprint,
                            self.config.chunking.fingerprint,
                        )
                        report.generation_id = generation
                        manifest = connection.execute(
                            "SELECT * FROM index_generations WHERE generation_id=?",
                            (generation,),
                        ).fetchone()
                        store = self._store(manifest, create=True)
                    self._stage(
                        artifact, generation, manager, store, report, fingerprint
                    )
                    self._verify_current(outcome.document_id, outcome.version_id)
                    if rebuild:
                        staged.append(outcome)
                    else:
                        report.vectors_retired += manager.publish(
                            generation, [outcome.document_id], rebuild=False
                        )
                        outcome.status = "indexed"
                except IndexingError as error:
                    if store is None and report.generation_id:
                        raise
                    if store is not None:
                        manager.fail(generation, outcome.document_id)
                    outcome.status = "failed"
                    outcome.error_code = error.code
                    outcome.requires_reindex = True
                finally:
                    outcome.duration_ms = (perf_counter() - doc_started) * 1000
                if not rebuild and store is not None:
                    self._check_health(connection)
            if rebuild and staged:
                self._finish_rebuild(manager, generation, staged, report)
            manager.recover_staging()
            self._check_health(connection)
            report.reconciliation_status = "clean"
            if report.generation_id is None and active:
                report.generation_id = active["generation_id"]
            self._timing(report, "total", started)
            report.storage_bytes = self._storage_bytes()
            record(connection, report, self.report_path)
        return report

    def _finish_rebuild(
        self,
        manager: IndexManager,
        generation: str,
        staged: list[DocumentOutcome],
        report: IndexingReport,
    ) -> None:
        try:
            for outcome in staged:
                self._verify_current(outcome.document_id, outcome.version_id)
        except IndexingError as error:
            outcome.status = "failed"
            outcome.error_code = error.code
            outcome.requires_reindex = True
        if any(outcome.status == "failed" for outcome in report.outcomes):
            for outcome in staged:
                outcome.status = "failed"
                outcome.error_code = outcome.error_code or ErrorCode.INDEX_INCONSISTENT
                outcome.requires_reindex = True
            return
        report.vectors_retired += manager.publish(
            generation, [outcome.document_id for outcome in staged], rebuild=True
        )
        for outcome in staged:
            outcome.status = "indexed"

    def _storage_bytes(self) -> int:
        files = [self.registry.path]
        if self.cache:
            files.append(self.cache.path)
        if self.vector_path.exists():
            files.extend(path for path in self.vector_path.rglob("*") if path.is_file())
        return sum(path.stat().st_size for path in files if path.exists())

    def status(self) -> dict[str, object]:
        if not self.registry.path.exists():
            return {"generation": None, "active_versions": {}, "requires_reindex": []}
        with self.registry.connect() as connection:
            manager = IndexManager(connection)
            active = manager.active_generation()
            versions = manager.active_versions()
        stale = []
        for document, version in versions.items():
            upstream = self.ingestion.get_current_version(document)
            if upstream is None or upstream["version_id"] != version:
                stale.append(document)
        return {
            "generation": dict(active) if active else None,
            "active_versions": versions,
            "requires_reindex": stale,
        }

    def validate(self) -> dict[str, int]:
        health = self.reconcile(repair=False)
        versions = {}
        if self.registry.path.exists():
            with self.registry.connect() as connection:
                versions = IndexManager(connection).active_versions()
        health["unindexed"] = sum(
            outcome.status == "planned"
            and versions.get(outcome.document_id) != outcome.version_id
            for _, _, outcome in self._discover()
        )
        health["inconsistent"] += len(self.ingestion.reconcile())
        return health

    def cleanup_cache(self) -> int:
        if not self.cache or not self.cache.path.exists():
            return 0
        with self.registry.writer() as connection:
            retain = frozenset(
                row[0]
                for row in connection.execute(
                    """SELECT DISTINCT g.model_fingerprint FROM index_generations g
                       JOIN indexed_document_versions d USING(generation_id)
                       WHERE d.status IN ('active','staging')"""
                )
            )
            return self.cache.cleanup(self.provider.fingerprint, retain=retain)

    def reconcile(self, *, repair: bool, prune: bool = False) -> dict[str, int]:
        if not self.registry.path.exists():
            return {"missing": 0, "orphaned": 0, "inconsistent": 0}
        context = self.registry.writer() if repair else self.registry.connect()
        with context as connection:
            manager = IndexManager(connection)
            if repair:
                manager.recover_staging()
            if prune:
                if not self.config.enabled:
                    raise ValueError("Prune requires indexing to be enabled")
                eligible = {
                    outcome.document_id
                    for _, _, outcome in self._discover()
                    if outcome.status == "planned"
                }
                with connection:
                    for document in manager.active_versions().keys() - eligible:
                        manager.retire_document(document)
            return asdict(self._reconciler(connection).run(repair=repair))
