"""FAQ article loading & index construction (Member 1).

Responsibilities:
    * ``load_articles``  -> read ``data/help_articles.json`` into typed records.
    * ``Indexer``        -> build a searchable index over the articles.
    * ``build_index``    -> convenience wrapper that loads + builds in one call.

The heavy embedding backends (``sentence-transformers`` / ``faiss-cpu``) are
imported lazily so the scaffold imports cleanly without them. A lightweight
``scikit-learn`` (TF-IDF) fallback is used otherwise.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# Project-relative default location of the FAQ corpus.
DATA_DIR: Path = Path(__file__).resolve().parent.parent.parent / "data"
ARTICLES_PATH: Path = DATA_DIR / "help_articles.json"

# A single FAQ article as a plain dict. Kept dict-typed for the scaffold;
# Member 1 may upgrade this to a dataclass/pydantic model later.
Article = dict[str, Any]


def load_articles(path: Path | str = ARTICLES_PATH) -> list[Article]:
    """Load FAQ articles from a JSON file.

    Args:
        path: Filesystem path to the articles JSON (default: the bundled
            ``data/help_articles.json``).

    Returns:
        A list of article dicts, each expected to contain ``id``, ``title``,
        ``category``, ``section`` and ``content``.

    Raises:
        FileNotFoundError: If ``path`` does not exist.
        json.JSONDecodeError: If the file is not valid JSON.

    TODO(Member 1): Validate the schema of each record (required fields,
    non-empty content) and normalise/trim text before returning.
    """
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    # TODO(Member 1): validate each record's schema and dedupe by id.
    return data


class Indexer:
    """Builds a search index over a collection of FAQ articles.

    Attributes:
        articles: The article records the index was built from.
        index: Backend-specific index object (e.g. TF-IDF matrix, FAISS index).
    """

    def __init__(self, articles: list[Article] | None = None) -> None:
        self.articles: list[Article] = articles or []
        self.index: Any | None = None

    def build(self, articles: list[Article] | None = None) -> "Indexer":
        """(Re)build the underlying index.

        TODO(Member 1): Implement indexing. Prefer a lazy sentence-transformers /
        faiss-cpu backend when available and fall back to a scikit-learn TF-IDF
        vectorizer otherwise. Guard the heavy imports with try/except so the
        scaffold still builds with only the core dependencies installed.
        """
        if articles is not None:
            self.articles = articles
        # TODO(Member 1): populate ``self.index`` from ``self.articles``.
        return self

    def is_built(self) -> bool:
        """Return whether the index has been built."""
        return self.index is not None


def build_index(
    articles: list[Article] | None = None,
    path: Path | str = ARTICLES_PATH,
) -> Indexer:
    """Load articles (if needed) and return a built :class:`Indexer`.

    Args:
        articles: Optional pre-loaded articles. If ``None`` they are loaded
            from ``path`` via :func:`load_articles`.
        path: Source for articles when ``articles`` is not supplied.

    Returns:
        A built :class:`Indexer` ready to be wrapped by the retriever.

    TODO(Member 1): Wire the chosen backend (TF-IDF / embeddings / FAISS).
    """
    if articles is None:
        articles = load_articles(path)
    return Indexer(articles).build(articles)
