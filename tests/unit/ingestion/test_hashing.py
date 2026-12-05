from pathlib import Path

from nrg_nexus.ingestion.hashing import sha256_file, sha256_text


def test_known_sha256(tmp_path: Path) -> None:
    file = tmp_path / "report.txt"
    file.write_bytes(b"abc")
    expected = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert sha256_text("abc") == sha256_file(file) == expected
