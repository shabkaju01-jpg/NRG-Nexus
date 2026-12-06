"""Tests for BM25Scorer with hand-verified calculations."""
import math

from nrg_nexus.retrieval.sparse.bm25 import BM25Scorer

# 3-document, 2-term corpus:
# Doc 0: "energy market" -> tokens ["energy", "market"], len=2
# Doc 1: "energy energy" -> tokens ["energy", "energy"], len=2 (freq energy=2)
# Doc 2: "solar power"   -> tokens ["solar", "power"], len=2
#
# k1=1.5, b=0.75, N=3, avgdl=2.0
# df("energy") = 2 (docs 0 and 1)
# df("market") = 1 (doc 0)
# df("solar")  = 1 (doc 2)
#
# IDF("energy") = ln((3-2+0.5)/(2+0.5)+1) = ln(1.5/2.5+1) = ln(0.6+1) = ln(1.6)
# IDF("market") = ln((3-1+0.5)/(1+0.5)+1) = ln(2.5/1.5+1) = ln(1.667+1) = ln(2.667)
#
# TF(term, doc, freq) = freq*(k1+1) / (freq + k1*(1 - b + b*(doc_len/avgdl)))
# For doc_len=2, avgdl=2.0: denominator factor = 1 - 0.75 + 0.75*(2/2) = 0.25 + 0.75 = 1.0
# So TF = freq*2.5 / (freq + 1.5*1.0) = freq*2.5 / (freq + 1.5)
#
# TF("energy", doc0, freq=1) = 1*2.5 / (1+1.5) = 2.5/2.5 = 1.0
# TF("energy", doc1, freq=2) = 2*2.5 / (2+1.5) = 5.0/3.5 ≈ 1.42857
# TF("market", doc0, freq=1) = 1.0

K1 = 1.5
B = 0.75
N = 3
AVGDL = 2.0


def idf(N: int, df: int) -> float:
    return math.log((N - df + 0.5) / (df + 0.5) + 1)


def tf(freq: int, doc_len: int, avgdl: float) -> float:
    return (freq * (K1 + 1)) / (freq + K1 * (1 - B + B * (doc_len / avgdl)))


def test_idf_formula():
    scorer = BM25Scorer()
    # IDF for term in 2 of 3 docs
    expected = math.log((3 - 2 + 0.5) / (2 + 0.5) + 1)
    assert abs(scorer.idf(3, 2) - expected) < 1e-9


def test_tf_formula():
    scorer = BM25Scorer()
    # freq=1, doc_len=2, avgdl=2.0
    expected = (1 * (K1 + 1)) / (1 + K1 * (1 - B + B * (2 / 2.0)))
    assert abs(scorer.tf(1, 2, 2.0) - expected) < 1e-9


def test_bm25_score_3doc_2term():
    scorer = BM25Scorer()

    # Build postings: term -> [(sparse_doc_id, term_freq)]
    postings = {
        "energy": [(0, 1), (1, 2)],
        "market": [(0, 1)],
        "solar": [(2, 1)],
        "power": [(2, 1)],
    }
    doc_lengths = {0: 2, 1: 2, 2: 2}

    # Query: "energy market"
    scores = scorer.score(["energy", "market"], postings, doc_lengths, N=3, avgdl=2.0)

    # Doc 2 should not appear (no matching terms)
    assert 2 not in scores

    # Doc 0 score = IDF(energy)*TF(energy,doc0) + IDF(market)*TF(market,doc0)
    expected_doc0 = idf(3, 2) * tf(1, 2, 2.0) + idf(3, 1) * tf(1, 2, 2.0)
    assert abs(scores[0] - expected_doc0) < 1e-9

    # Doc 1 score = IDF(energy)*TF(energy,doc1) only (no "market" in doc1)
    expected_doc1 = idf(3, 2) * tf(2, 2, 2.0)
    assert abs(scores[1] - expected_doc1) < 1e-9


def test_zero_score_docs_excluded():
    scorer = BM25Scorer()
    postings = {"energy": [(0, 1)]}
    doc_lengths = {0: 2, 1: 5}
    scores = scorer.score(["solar"], postings, doc_lengths, N=2, avgdl=3.5)
    assert len(scores) == 0


def test_empty_index_returns_empty():
    scorer = BM25Scorer()
    scores = scorer.score(["energy"], {}, {}, N=0, avgdl=0.0)
    assert scores == {}


def test_term_not_in_postings():
    scorer = BM25Scorer()
    postings = {"energy": [(0, 1)]}
    scores = scorer.score(["solar"], postings, {0: 2}, N=1, avgdl=2.0)
    assert scores == {}
