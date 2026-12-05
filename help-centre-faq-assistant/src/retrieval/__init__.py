"""Retrieval package (Member 1).

Loads ``data/help_articles.json``, builds a search index, and exposes
``retrieve(query, top_k)`` with a confidence threshold and citation metadata.

Public API:
    from src.retrieval import build_index, Indexer, Retriever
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
