"""A small TF-IDF retrieval index (pure Python, no third-party deps).

Documents are added as (doc_id, text) pairs, chunked, and indexed with
term-frequency / inverse-document-frequency weights. Queries are scored by
cosine similarity against every chunk.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass

from .chunking import chunk_text

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Small stopword list: common words that carry no retrieval signal.
STOPWORDS = frozenset(
    "a an the and or of to in on for with at by from is are was were be been "
    "i my me do does did what which who when where how many much any".split()
)


def tokenize(text: str) -> list[str]:
    """Lowercase, split on non-alphanumerics, drop stopwords and 1-char tokens."""
    return [t for t in _TOKEN_RE.findall(text.lower()) if len(t) > 1 and t not in STOPWORDS]


@dataclass
class SearchHit:
    doc_id: str
    chunk: str
    score: float


class TfidfIndex:
    """In-memory TF-IDF index over chunked documents."""

    def __init__(self, max_chars: int = 400, overlap: int = 80):
        self.max_chars = max_chars
        self.overlap = overlap
        self._chunks: list[tuple[str, str]] = []  # (doc_id, chunk_text)
        self._vectors: list[dict[str, float]] = []  # tf-idf weight per term
        self._norms: list[float] = []
        self._idf: dict[str, float] = {}

    def add_document(self, doc_id: str, text: str) -> int:
        """Add a document; returns the number of chunks indexed."""
        chunks = chunk_text(text, self.max_chars, self.overlap)
        for chunk in chunks:
            self._chunks.append((doc_id, chunk))
        return len(chunks)

    def build(self) -> None:
        """Compute IDF and per-chunk TF-IDF vectors. Call after adding docs."""
        n = len(self._chunks)
        doc_freq: Counter[str] = Counter()
        tokenized: list[list[str]] = []
        for _, chunk in self._chunks:
            tokens = tokenize(chunk)
            tokenized.append(tokens)
            doc_freq.update(set(tokens))
        self._idf = {
            term: math.log((1 + n) / (1 + df)) + 1.0 for term, df in doc_freq.items()
        }
        self._vectors = []
        self._norms = []
        for tokens in tokenized:
            counts = Counter(tokens)
            total = max(len(tokens), 1)
            vec = {
                term: (count / total) * self._idf[term]
                for term, count in counts.items()
            }
            self._vectors.append(vec)
            self._norms.append(math.sqrt(sum(w * w for w in vec.values())))

    def __len__(self) -> int:
        return len(self._chunks)

    def search(self, query: str, k: int = 3) -> list[SearchHit]:
        """Return the top-``k`` chunks by cosine similarity to ``query``."""
        if not self._chunks:
            return []
        q_counts = Counter(tokenize(query))
        if not q_counts:
            return []
        total = sum(q_counts.values())
        q_vec = {
            term: (count / total) * self._idf[term]
            for term, count in q_counts.items()
            if term in self._idf
        }
        if not q_vec:
            return []
        q_norm = math.sqrt(sum(w * w for w in q_vec.values()))
        if q_norm == 0:
            return []

        scored: list[SearchHit] = []
        for (doc_id, chunk), vec, norm in zip(self._chunks, self._vectors, self._norms):
            if norm == 0:
                continue
            dot = sum(weight * vec.get(term, 0.0) for term, weight in q_vec.items())
            score = dot / (q_norm * norm)
            if score > 0:
                scored.append(SearchHit(doc_id=doc_id, chunk=chunk, score=score))
        scored.sort(key=lambda h: h.score, reverse=True)
        return scored[:k]
