from nrg_nexus.ingestion.normalization import TextNormalizer


def test_nfc_line_endings_and_controls() -> None:
    raw = " \x00Cafe\u0301\r\nnext\rline\t1\x1f "
    assert TextNormalizer.normalize(raw) == "Café\nnext\nline\t1"
