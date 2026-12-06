"""Okapi BM25 scorer."""
import math

K1: float = 1.5
B: float = 0.75


class BM25Scorer:
    k1: float = K1
    b: float = B

    def idf(self, N: int, df: int) -> float:
        """IDF = ln((N - df + 0.5) / (df + 0.5) + 1)"""
        return math.log((N - df + 0.5) / (df + 0.5) + 1)

    def tf(self, freq: int, doc_len: int, avgdl: float) -> float:
        """Okapi TF = freq*(k1+1) / (freq + k1*(1 - b + b*|d|/avgdl))"""
        return (freq * (self.k1 + 1)) / (
            freq + self.k1 * (1 - self.b + self.b * (doc_len / avgdl))
        )

    def score(
        self,
        query_terms: list[str],
        postings: dict[str, list[tuple[int, int]]],
        doc_lengths: dict[int, int],
        N: int,
        avgdl: float,
    ) -> dict[int, float]:
        """Return {internal_doc_id -> bm25_score} for docs with score > 0."""
        scores: dict[int, float] = {}
        if N == 0 or avgdl == 0.0:
            return scores

        for term in set(query_terms):
            if term not in postings:
                continue
            term_postings = postings[term]
            df = len(term_postings)
            idf_val = self.idf(N, df)
            for doc_id, freq in term_postings:
                doc_len = doc_lengths.get(doc_id, 0)
                tf_val = self.tf(freq, doc_len, avgdl)
                scores[doc_id] = scores.get(doc_id, 0.0) + idf_val * tf_val

        return {doc_id: s for doc_id, s in scores.items() if s > 0}
