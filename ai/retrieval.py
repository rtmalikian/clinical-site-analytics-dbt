"""TF-IDF retrieval over source snippets with citations.

Pure-Python, embedding-free vector search: snippets are vectorized with
TF-IDF weights and ranked by cosine similarity. Every result carries the
snippet id and the exact source text so downstream extraction can cite it.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


@dataclass
class RetrievalResult:
    snippet_id: str
    score: float
    citation: str  # exact source text

    def to_dict(self) -> dict:
        return {"snippet_id": self.snippet_id, "score": round(self.score, 4), "citation": self.citation}


class TfidfIndex:
    """In-memory TF-IDF index over source snippets."""

    def __init__(self, snippets: list[dict]):
        self.snippets = {s["snippet_id"]: s for s in snippets}
        docs = {sid: _tokenize(s["text"]) for sid, s in self.snippets.items()}
        n = max(len(docs), 1)
        df: Counter = Counter()
        for tokens in docs.values():
            df.update(set(tokens))
        self.idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}
        self.vectors = {sid: self._vectorize(tokens) for sid, tokens in docs.items()}

    def _vectorize(self, tokens: list[str]) -> dict[str, float]:
        counts = Counter(tokens)
        vec = {t: (1 + math.log(c)) * self.idf.get(t, 1.0) for t, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}

    def search(self, query: str, top_k: int = 3) -> list[RetrievalResult]:
        qvec = self._vectorize(_tokenize(query))
        scored = []
        for sid, vec in self.vectors.items():
            score = sum(qvec.get(t, 0.0) * w for t, w in vec.items())
            if score > 0:
                scored.append(RetrievalResult(sid, score, self.snippets[sid]["text"]))
        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:top_k]
