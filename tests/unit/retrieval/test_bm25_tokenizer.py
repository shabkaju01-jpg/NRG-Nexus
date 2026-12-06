"""Tests for BM25Tokenizer."""

from nrg_nexus.retrieval.sparse.tokenizer import BM25Tokenizer


def test_lowercase():
    t = BM25Tokenizer()
    tokens = t.tokenize("HELLO World")
    assert "hello" in tokens
    assert "world" in tokens


def test_discard_short_tokens():
    t = BM25Tokenizer()
    tokens = t.tokenize("I a hello")
    assert "i" not in tokens
    assert "a" not in tokens
    assert "hello" in tokens


def test_exactly_2_chars_accepted():
    t = BM25Tokenizer()
    tokens = t.tokenize("go")
    assert "go" in tokens


def test_discard_long_tokens():
    t = BM25Tokenizer()
    long_token = "x" * 65
    tokens = t.tokenize(f"hello {long_token} world")
    assert long_token not in tokens
    assert "hello" in tokens
    assert "world" in tokens


def test_exactly_64_chars_accepted():
    t = BM25Tokenizer()
    token = "a" * 64
    tokens = t.tokenize(token)
    assert token in tokens


def test_punctuation_stripped():
    t = BM25Tokenizer()
    tokens = t.tokenize("hello, world! foo.")
    assert "hello" in tokens
    assert "world" in tokens
    assert "foo" in tokens
    assert "hello," not in tokens


def test_hyphen_between_alnum_preserved():
    t = BM25Tokenizer()
    tokens = t.tokenize("wind-energy solar-power")
    assert "wind-energy" in tokens
    assert "solar-power" in tokens


def test_hyphen_at_start_stripped():
    t = BM25Tokenizer()
    tokens = t.tokenize("-hello world")
    # "-hello" should not keep leading hyphen
    assert "hello" in tokens
    assert "-hello" not in tokens


def test_hyphen_at_end_stripped():
    t = BM25Tokenizer()
    tokens = t.tokenize("hello- world")
    assert "hello" in tokens
    assert "hello-" not in tokens


def test_empty_string():
    t = BM25Tokenizer()
    assert t.tokenize("") == []


def test_whitespace_only():
    t = BM25Tokenizer()
    assert t.tokenize("   ") == []


def test_numbers_preserved():
    t = BM25Tokenizer()
    tokens = t.tokenize("2024 energy market")
    assert "2024" in tokens


def test_min_len_2():
    t = BM25Tokenizer()
    tokens = t.tokenize("ab cd ef")
    assert "ab" in tokens
    assert "cd" in tokens
