"""FAQ retrieval with confidence thresholding (Member 1).

Responsibilities:
    * ``Retriever`` -> wrap an :class:`~src.retrieval.indexer.Indexer` and
      expose ``retrieve(query, top_k)`` returning ranked results.
    * ``retrieve``   -> module-level convenience wrapper.

Each result carries **citation metadata** (article id, title, section,
score) so downstream dialogue can surface a proper source reference.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

from src.retrieval.indexer import Indexer, build_index, load_articles


@dataclass
class RetrievalResult:
    """A single retrieved FAQ article plus its ranking metadata.

    Attributes:
        article: The source article dict (id, title, category, section, content).
        score: Similarity/relevance score in ``[0.0, 1.0]``.
        citation: Human-readable source reference for display.
    """

    article: dict[str, Any]
    score: float
    citation: str = field(default="")

    @property
    def article_id(self) -> str:
        """Convenience accessor for the article's id."""
        return str(self.article.get("id", ""))


def _default_min_score() -> float:
    """Read the confidence threshold from the environment (default 0.45)."""
    # TODO(Member 1): centralise config via python-dotenv / a Settings model.
    return float(os.getenv("MIN_RETRIEVAL_SCORE", "0.45"))


class Retriever:
    """Ranks FAQ articles for a natural-language query.

    Args:
        indexer: A built :class:`Indexer`. When omitted one is built from the
            bundled corpus on first use.
        min_score: Minimum similarity score for a result to be surfaced.
            Articles below this are dropped.
        top_k: Maximum number of results to return.
    """

    def __init__(
        self,
        indexer: Indexer | None = None,
        min_score: float | None = None,
        top_k: int = 5,
    ) -> None:
        self.indexer = indexer
        self.min_score = _default_min_score() if min_score is None else min_score
        self.top_k = top_k

    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        min_score: float | None = None,
    ) -> list[RetrievalResult]:
        """Return the top-k articles for ``query`` above the confidence threshold.

        Args:
            query: The user's natural-language question.
            top_k: Overrides the instance ``top_k`` for this call.
            min_score: Overrides the instance ``min_score`` for this call.

        Returns:
            A list of :class:`RetrievalResult`, best-first, each with citation
            metadata and a ``score`` >= the effective ``min_score``. May be
            empty when nothing clears the threshold.

        TODO(Member 1): Implement scoring against the backend index, apply the
        confidence threshold, and populate ``citation`` (e.g. "FAQ faq-0001 —
        account-security").
        """
        threshold = _default_min_score() if min_score is None else self.min_score
        # TODO(Member 1): run real retrieval + thresholding here.
        _ = threshold
        return []


def retrieve(
    query: str,
    top_k: int = 5,
    min_score: float | None = None,
) -> list[RetrievalResult]:
    """Module-level convenience wrapper around :meth:`Retriever.retrieve`.

    Builds a fresh retriever over the bundled corpus, ranks ``query`` and
    returns the confident results.

    TODO(Member 1): Consider caching the built index to avoid re-indexing on
    every call in the hot path.
    """
    _ = (load_articles, build_index)  # referenced so the import is not flagged
    retriever = Retriever(top_k=top_k, min_score=min_score)
    return retriever.retrieve(query, top_k=top_k)
