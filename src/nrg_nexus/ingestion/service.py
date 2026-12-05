from collections import Counter
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from .config import IngestionConfig
from .deduplication import DuplicateChecker
from .exceptions import IngestionError, IngestionErrorCode
from .hashing import sha256_file, sha256_text
from .loaders.factory import LoaderFactory
from .manifest import ManifestEntry
from .metadata import MetadataEnricher
from .models import (
    DocumentOutcome,
    ExtractionStatus,
    IngestionReport,
    NormalizedDocument,
)
from .persistence import ArtifactStore
from .registry import DocumentRegistry
from .reporting import IngestionReporter
from .validators import SOURCE_ROOTS, FileValidator, check_relative
from .versioning import VersionManager


class IngestionService:
    def __init__(
        self,
        config: IngestionConfig,
        registry: DocumentRegistry,
        store: ArtifactStore,
        reporter: IngestionReporter,
    ) -> None:
        self.config = config
        self.registry = registry
        self.store = store
        self.reporter = reporter
        self.validator = FileValidator(config)
        self.enricher = MetadataEnricher(config)
        self.duplicates = DuplicateChecker(registry)
        self.versions = VersionManager(registry)

    def ingest_one(
        self, entry: ManifestEntry, run_id: str, root: Path, dry_run: bool = False
    ) -> DocumentOutcome:
        started = perf_counter()
        outcome = DocumentOutcome(
            source_id=entry.document_id,
            document_id=entry.document_id,
            status="skipped",
            error_code=None,
            duration_ms=0,
            artifact_path=None,
        )
        try:
            transaction = nullcontext() if dry_run else self.registry.transaction()
            with transaction:
                if self.config.enabled:
                    self._process(entry, run_id, root, outcome, dry_run)
                if not dry_run:
                    outcome.duration_ms = (perf_counter() - started) * 1000
                    self._record_event(run_id, outcome)
        except Exception as error:
            outcome.status = "failed"
            code = (
                error.error_code
                if isinstance(error, IngestionError)
                else IngestionErrorCode.PARSER_FAILURE
            )
            outcome.error_code = code.value
            outcome.artifact_path = None
            outcome.duration_ms = (perf_counter() - started) * 1000
            if not dry_run:
                try:
                    self._record_event(run_id, outcome)
                except IngestionError:
                    outcome.error_code = IngestionErrorCode.DATABASE_FAILURE.value
        outcome.duration_ms = (perf_counter() - started) * 1000
        self.reporter.emit(run_id, outcome)
        return outcome

    def _process(
        self,
        entry: ManifestEntry,
        run_id: str,
        root: Path,
        outcome: DocumentOutcome,
        dry_run: bool,
    ) -> None:
        check_relative(entry.path)
        root = root.resolve()
        path = root / entry.path
        allowed = [root / source for source in SOURCE_ROOTS]
        resolved = self.validator.validated_path(path, allowed)
        checksum = sha256_file(resolved)
        if self.config.verify_manifest_checksum and checksum != entry.sha256:
            raise IngestionError(IngestionErrorCode.CHECKSUM_MISMATCH)
        loader = LoaderFactory.for_path(resolved)
        if not dry_run:
            outcome.status = self.duplicates.check(
                entry.document_id,
                checksum,
                loader.PARSER_VERSION,
                self.config.config_fingerprint(),
            )
            if outcome.status == "unchanged":
                current = self.registry.get_current_version(entry.document_id)
                if current is not None:
                    outcome.artifact_path = current["artifact_path"]
                return
        result = loader.load(resolved, self.config)
        if result.extraction_status == ExtractionStatus.FAILED:
            raise IngestionError(IngestionErrorCode.PARSER_FAILURE)
        if sha256_file(resolved) != checksum:
            raise IngestionError(IngestionErrorCode.CHECKSUM_MISMATCH)
        if not dry_run:
            data = self.enricher.enrich(
                entry, result, run_id, root, content_sha256=checksum
            )
            self._persist(data, outcome)

    def _persist(self, data: dict[str, object], outcome: DocumentOutcome) -> None:
        document = NormalizedDocument.model_validate({**data, "version_number": 1})
        outcome.document_id = document.document_id
        version_number = self.versions.next_version_number(document.document_id)
        version_id = document.version_id
        if self.registry.has_version(version_id):
            version_id = sha256_text(
                f"{version_id}:{document.ingestion_config_fingerprint}:{version_number}"
            )[:16]
        document = NormalizedDocument.model_validate(
            {
                **data,
                "version_number": version_number,
                "version_id": version_id,
            }
        )
        path = self.store.write(document)
        self.registry.upsert_document(
            document.document_id,
            document.source_id,
            document.source_type.value,
            document.relative_path,
            document.ingested_at,
        )
        self.registry.add_version(
            document.version_id,
            document.document_id,
            document.version_number,
            document.content_sha256,
            document.parser_version,
            document.ingestion_config_fingerprint,
            str(path),
            document.extraction_status.value,
            document.ingested_at,
        )
        self.registry.update_current_version(
            document.document_id,
            document.version_id,
            document.ingested_at,
        )
        outcome.artifact_path = str(path)

    def _record_event(self, run_id: str, outcome: DocumentOutcome) -> None:
        self.registry.add_event(
            str(uuid4()),
            run_id,
            outcome.source_id,
            outcome.document_id,
            outcome.status,
            outcome.error_code,
            outcome.duration_ms,
            datetime.now(UTC),
        )

    def ingest_batch(
        self, entries: list[ManifestEntry], root: Path, dry_run: bool = False
    ) -> IngestionReport:
        run_id = str(uuid4())
        started = datetime.now(UTC)
        clock = perf_counter()
        if not dry_run:
            with self.registry.transaction():
                self.store.discard_interrupted_writes()
                self.registry.create_run(run_id, started)
        outcomes = [self.ingest_one(entry, run_id, root, dry_run) for entry in entries]
        totals = Counter(outcome.status for outcome in outcomes)
        completed = datetime.now(UTC)
        counts = {
            "discovered_count": len(entries),
            "processed_count": totals["new"] + totals["modified"],
            "unchanged_count": totals["unchanged"],
            "skipped_count": totals["skipped"],
            "failed_count": totals["failed"],
        }
        consistent = True
        if not dry_run:
            with self.registry.transaction():
                consistent = not self.store.reconcile(self.registry)
                status = "failed" if totals["failed"] or not consistent else "completed"
                self.registry.complete_run(run_id, completed, status, counts)
        return IngestionReport(
            run_id=run_id,
            started_at=started,
            completed_at=completed,
            modified_count=totals["modified"],
            duration_ms=(perf_counter() - clock) * 1000,
            outcomes=outcomes,
            registry_consistent=consistent,
            **counts,
        )
