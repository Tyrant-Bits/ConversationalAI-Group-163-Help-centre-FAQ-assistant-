"""The answer-or-ticket decision on top of the search index (Member 1).

``retrieve(query)`` scores a question against the help articles and returns
the contract's ``RetrievalOutcome``. ``found`` is True only when the best
article scores above zero and at or above the threshold. When ``found`` is
False the result list is empty, so a caller cannot quote a weak match by
accident.
"""

from __future__ import annotations

import os

from src.contracts import ENV_MIN_SCORE, ENV_TOP_K, RetrievalHit, RetrievalOutcome
from src.retrieval.indexer import Article, Indexer, build_index

# Set from the measurements. docs/retrieval_eval.md has the tables and the reasoning.
DEFAULT_MIN_SCORE: float = 0.10

# The most articles one call returns. The assistant quotes the first one.
DEFAULT_TOP_K: int = 3

# The article fields copied into a hit. The score is added to them.
HIT_FIELDS: tuple[str, ...] = ("article_id", "title", "category", "section", "content")


def _in_range(value: float, name: str, given: object) -> float:
    """Return ``value`` if a score can be compared with it, else raise ValueError."""
    # Written this way round so that nan fails as well: every comparison with nan is False.
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1, got {given!r}")
    return value


def resolve_min_score(min_score: float | None = None) -> float:
    """Return the threshold to apply.

    The first of these that has a value wins: the ``min_score`` argument,
    the environment variable ``MIN_RETRIEVAL_SCORE``, ``DEFAULT_MIN_SCORE``.
    A score is always from 0 to 1, so a threshold outside that range, or
    one that is not a number, raises ValueError: 45 would refuse every
    question and -1 would answer every one, without a word of warning.
    """
    if min_score is not None:
        return _in_range(float(min_score), "min_score", min_score)
    raw = os.getenv(ENV_MIN_SCORE, "").strip()
    if not raw:
        return DEFAULT_MIN_SCORE
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"{ENV_MIN_SCORE} must be a number such as 0.2, got {raw!r}") from None
    return _in_range(value, ENV_MIN_SCORE, raw)


def resolve_top_k(top_k: int | None = None) -> int:
    """Return the most articles to return.

    The first of these that has a value wins: the ``top_k`` argument, the
    environment variable ``RETRIEVAL_TOP_K``, ``DEFAULT_TOP_K``. A value
    below 1 is treated as 1.
    """
    if top_k is None:
        raw = os.getenv(ENV_TOP_K, "").strip()
        if not raw:
            return DEFAULT_TOP_K
        try:
            top_k = int(raw)
        except ValueError:
            raise ValueError(f"{ENV_TOP_K} must be a whole number such as 3, got {raw!r}") from None
    return max(1, top_k)


def _hit(article: Article, score: float) -> RetrievalHit:
    """Copy one article into a hit, with its score rounded and kept in 0..1."""
    hit = {name: article[name] for name in HIT_FIELDS}
    hit["score"] = round(min(1.0, max(0.0, score)), 4)
    return hit


class Retriever:
    """Holds one built index and turns its scores into an outcome.

    Args:
        indexer: A built or unbuilt :class:`Indexer`. When omitted, one is
            built from the bundled articles the first time it is needed.
    """

    def __init__(self, indexer: Indexer | None = None) -> None:
        self.indexer = indexer

    def _index(self) -> Indexer:
        """Return the index, building it the first time only."""
        if self.indexer is None:
            self.indexer = build_index()
        elif not self.indexer.is_built():
            self.indexer.build()
        return self.indexer

    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        min_score: float | None = None,
    ) -> RetrievalOutcome:
        """Score ``query`` and decide whether the articles can answer it.

        Args:
            query: The user's question. An empty one is simply not found.
            top_k: The most articles to return. See ``resolve_top_k``.
            min_score: The threshold for this call. See ``resolve_min_score``.

        Returns:
            ``found``, ``top_score``, ``threshold`` and ``results``. The
            results are best first and are empty when ``found`` is False.
        """
        threshold = resolve_min_score(min_score)
        text = query if isinstance(query, str) else ""
        index = self._index()

        hits = [
            _hit(index.articles[position], score)
            for position, score in index.search(text, top_k=resolve_top_k(top_k))
        ]
        # A score can round down to 0.0. A hit with score 0 is never returned.
        hits = [hit for hit in hits if hit["score"] > 0]

        top_score = hits[0]["score"] if hits else 0.0
        found = top_score > 0 and top_score >= threshold
        return {
            "found": found,
            "top_score": top_score,
            "threshold": threshold,
            "results": hits if found else [],
        }


_shared: Retriever | None = None


def get_retriever() -> Retriever:
    """Return the one shared retriever, creating it on first use."""
    global _shared
    if _shared is None:
        _shared = Retriever()
    return _shared


def retrieve(
    query: str,
    top_k: int | None = None,
    min_score: float | None = None,
) -> RetrievalOutcome:
    """Answer the contract's ``retrieve`` call with the shared retriever.

    The articles are loaded and indexed on the first call and reused after
    that, so every question in a process is scored against the same index.
    """
    return get_retriever().retrieve(query, top_k=top_k, min_score=min_score)
