import json
import re
import sqlite3
from pathlib import Path

import pytest
from tests.conftest import create_entry

from nrg_nexus.indexing.cli import main
from nrg_nexus.indexing.config import IndexingConfig, RegistryConfig
from nrg_nexus.indexing.exceptions import ErrorCode, IndexingError
from nrg_nexus.indexing.service import IndexingService
from nrg_nexus.indexing.vector_store.chroma import ChromaVectorStore


class WordTokenizer:
    def count(self, text):
        return len(self.offsets(text)) + 2

    def offsets(self, text):
        return [match.span() for match in re.finditer(r"\S+", text)]


class FakeProvider:
    fingerprint = "0123456789abcdef"
    tokenizer = WordTokenizer()
    calls = 0
    fail = False

    def embed(self, inputs):
        self.calls += len(inputs)
        if self.fail:
            raise IndexingError(ErrorCode.INVALID_EMBEDDING)
        return [(1.0,) + (0.0,) * 383 for _ in inputs]


@pytest.fixture
def configured(tmp_path, service, entry):
    service.ingest_batch([entry], tmp_path)
    config = IndexingConfig(
        registry=RegistryConfig(
            path=Path("index.sqlite"),
            ingestion_path=Path("db.sqlite"),
            processed_root=Path("artifacts"),
        )
    )
    return config, FakeProvider()


def test_lifecycle(tmp_path, configured, service):
    config, provider = configured
    index = IndexingService(tmp_path, config, provider)
    initial = index.index()
    assert initial.outcomes[0].status == "indexed"
    assert initial.child_chunks == 1
    assert initial.embeddings_generated == provider.calls == 1
    assert initial.cache_hits == 0

    restarted = IndexingService(tmp_path, config, provider)
    repeated = restarted.index()
    assert repeated.outcomes[0].status == "unchanged"
    assert repeated.cache_hits == repeated.embeddings_generated == 0
    assert restarted.status()["active_versions"]

    old_id = restarted.status()["active_versions"]["REPORT"]
    revised = create_entry(tmp_path, "report.txt", "REPORT", b"Revised energy data.\n")
    assert service.ingest_batch([revised], tmp_path).modified_count == 1
    provider.fail = True
    failed = restarted.index()
    assert failed.outcomes[0].requires_reindex
    status = restarted.status()
    assert status["active_versions"]["REPORT"] == old_id
    assert status["requires_reindex"] == ["REPORT"]

    provider.fail = False
    replacement = restarted.index()
    assert replacement.outcomes[0].status == "indexed"
    assert replacement.vectors_retired == 1
    assert restarted.status()["active_versions"]["REPORT"] != old_id

    copy = create_entry(tmp_path, "copy.txt", "COPY", b"Revised energy data.\n")
    service.ingest_batch([copy], tmp_path)
    added = restarted.index()
    assert added.cache_hits == 1
    assert set(restarted.status()["active_versions"]) == {"COPY", "REPORT"}
    rebuilt = restarted.index(rebuild=True)
    assert rebuilt.cache_hits == 2
    assert rebuilt.vectors_retired == 2
    assert not any(restarted.reconcile(repair=False).values())
    assert not any(restarted.validate().values())


def test_recovery_and_prune(tmp_path, configured, service):
    config, provider = configured
    index = IndexingService(tmp_path, config, provider)
    index.index()
    with index.registry.writer() as connection:
        manifest = connection.execute("SELECT * FROM index_generations").fetchone()
        store = index._store(manifest, create=False)
        assert isinstance(store, ChromaVectorStore)
        store.delete(store.ids())
        store.collection.upsert(
            ids=["orphan"], embeddings=[[1.0] + [0.0] * 383], documents=["fixture"]
        )
        with connection:
            connection.execute(
                """INSERT INTO index_generations
                   SELECT 'interrupted',collection_name,store_path,model_fingerprint,
                       indexing_config_fp,
                       chunking_config_fp,'staging',created_at,NULL
                   FROM index_generations"""
            )
    assert index.reconcile(repair=False) == {
        "missing": 1,
        "orphaned": 1,
        "inconsistent": 0,
    }
    assert index.reconcile(repair=True)["missing"] == 1
    assert not any(index.reconcile(repair=False).values())
    with index.registry.connect() as connection:
        assert (
            connection.execute(
                "SELECT status FROM index_generations WHERE generation_id='interrupted'"
            ).fetchone()[0]
            == "failed"
        )
    service.registry._write("UPDATE documents SET current_version_id=NULL", ())
    index.reconcile(repair=True, prune=True)
    assert index.status()["active_versions"] == {}


def test_collection_metadata_mismatch(tmp_path):
    ChromaVectorStore(tmp_path, "test_collection", "a", "b", "c", create=True)
    with pytest.raises(IndexingError, match=ErrorCode.COLLECTION_INCOMPATIBLE):
        ChromaVectorStore(tmp_path, "test_collection", "other", "b", "c", create=True)


def test_dry_run_and_cli(tmp_path, configured, monkeypatch, capsys):
    config, _ = configured
    monkeypatch.chdir(tmp_path)
    Path("options.json").write_text(config.model_dump_json())
    args = ["--config", "options.json", "--json"]
    assert main(["build", "--dry-run", *args]) == 0
    assert json.loads(capsys.readouterr().out)["counts"]["planned"] == 1
    assert not (tmp_path / config.registry.path).exists()
    assert not (tmp_path / config.cache.path).exists()
    assert not (tmp_path / config.vector_store.path).exists()
    assert main(["cache-status", *args]) == 0
    assert json.loads(capsys.readouterr().out) == {"entries": 0}
    assert main(["status", *args]) == 0
    assert json.loads(capsys.readouterr().out)["generation"] is None
    assert main(["validate", *args]) == 4
    assert json.loads(capsys.readouterr().out)["unindexed"] == 1
    with pytest.raises(SystemExit, match="2"):
        main(["rebuild", *args])
    Path("invalid.json").write_text('{"unexpected":true}')
    assert main(["plan", "--config", "invalid.json"]) == 2


def test_writer_lock_excludes_second_run(tmp_path, configured):
    config, provider = configured
    index = IndexingService(tmp_path, config, provider)
    with (
        index.registry.writer(),
        pytest.raises(IndexingError, match=ErrorCode.REGISTRY_UNAVAILABLE),
    ):
        with index.registry.writer():
            pytest.fail("second writer acquired the lock")
    with sqlite3.connect(index.registry.path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1


def test_failed_rebuild_preserves_complete_previous_generation(
    tmp_path, configured, service
):
    config, provider = configured
    index = IndexingService(tmp_path, config, provider)
    index.index()
    before = index.status()
    extra = create_entry(tmp_path, "extra.txt", "EXTRA", b"Uncached input\n")
    service.ingest_batch([extra], tmp_path)
    provider.fail = True
    result = index.index(rebuild=True)
    assert all(outcome.status == "failed" for outcome in result.outcomes)
    assert index.status() == before
    assert not any(index.reconcile(repair=False).values())


def test_post_stage_version_change_keeps_active_version(
    tmp_path, configured, service, monkeypatch
):
    config, provider = configured
    index = IndexingService(tmp_path, config, provider)
    index.index()
    version = index.status()["active_versions"]["REPORT"]
    revised = create_entry(tmp_path, "report.txt", "REPORT", b"Stage this update.\n")
    service.ingest_batch([revised], tmp_path)

    def conflict(*_):
        raise IndexingError(ErrorCode.INDEX_INCONSISTENT)

    monkeypatch.setattr(index, "_verify_current", conflict)
    failed = index.index()
    assert failed.outcomes[0].status == "failed"
    assert index.status()["active_versions"]["REPORT"] == version
    assert not any(index.reconcile(repair=False).values())
