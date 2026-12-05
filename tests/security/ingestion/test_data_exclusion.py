from datetime import UTC, datetime

import pytest

from nrg_nexus.ingestion.config import IngestionConfig
from nrg_nexus.ingestion.exceptions import IngestionError
from nrg_nexus.ingestion.validators import FileValidator


@pytest.mark.parametrize(
    ("path", "error"),
    [
        ("data/evaluation/prompt.txt", "SOURCE_NOT_ALLOWED"),
        ("data/metadata/notice.txt", "SOURCE_NOT_ALLOWED"),
        ("data/raw/synthetic/energy.csv", "UNSUPPORTED_FORMAT"),
    ],
)
def test_source_exclusions(tmp_path, path, error) -> None:
    source = tmp_path / path
    source.parent.mkdir(parents=True)
    source.write_text("content", encoding="utf-8")
    with pytest.raises(IngestionError, match=error):
        FileValidator(IngestionConfig()).validate(source, [tmp_path])


def test_sql_values_are_bound(service) -> None:
    value = "source'); DROP TABLE documents; --"
    service.registry.upsert_document(
        "doc", value, "reference", "file.txt", datetime.now(UTC)
    )
    assert service.registry.list_documents()[0]["source_id"] == value
