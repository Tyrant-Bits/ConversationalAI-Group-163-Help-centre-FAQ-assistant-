"""Retrieval package (Member 1).

Loads ``data/help_articles.json``, builds a TF-IDF index, and exposes
``retrieve(query, top_k, min_score)``, which returns the shared contract's
``RetrievalOutcome``.

Public API:
    from src.retrieval import retrieve, Retriever, Indexer, build_index, load_articles
"""

from src.retrieval.indexer import Indexer, build_index, load_articles
from src.retrieval.retriever import Retriever, retrieve

__all__ = [
    "Indexer",
    "Retriever",
    "build_index",
    "load_articles",
    "retrieve",
]
