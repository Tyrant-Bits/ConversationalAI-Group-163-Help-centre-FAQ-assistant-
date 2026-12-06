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
import re
from pathlib import Path
from typing import Any

from src.contracts import ARTICLE_CATEGORIES, ARTICLE_ID_PATTERN

# Project-relative default location of the FAQ corpus.
DATA_DIR: Path = Path(__file__).resolve().parent.parent.parent / "data"
ARTICLES_PATH: Path = DATA_DIR / "help_articles.json"

# One help article as a plain dict, with the keys listed below.
Article = dict[str, Any]

# Keys every article must have. The text fields must not be empty.
TEXT_FIELDS: tuple[str, ...] = ("article_id", "title", "category", "section", "content")
REQUIRED_FIELDS: tuple[str, ...] = TEXT_FIELDS + ("keywords",)


def _check_article(article: Any, position: int, seen_ids: set[str]) -> None:
    """Raise ValueError if one article breaks a rule.

    ``position`` counts from 1 and ``seen_ids`` holds the ids of the
    articles before this one. Every message names the article.
    """
    label = f"article {position}"
    if not isinstance(article, dict):
        raise ValueError(f"{label}: expected an object with keys, got {type(article).__name__}")

    # Add the id to the label when there is one, so the article is easy to find.
    article_id = article.get("article_id")
    if isinstance(article_id, str) and article_id.strip():
        label = f"{label} ({article_id})"

    for name in REQUIRED_FIELDS:
        if name not in article:
            raise ValueError(f"{label}: missing key '{name}'")

    for name in TEXT_FIELDS:
        value = article[name]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label}: '{name}' must be text and must not be empty")

    keywords = article["keywords"]
    is_text_list = isinstance(keywords, list) and all(
        isinstance(k, str) and k.strip() for k in keywords
    )
    if not is_text_list:
        raise ValueError(f"{label}: 'keywords' must be a list of words or phrases")

    if not re.fullmatch(ARTICLE_ID_PATTERN, article_id):
        raise ValueError(f"{label}: the id must look like ART-01")
    if article_id in seen_ids:
        raise ValueError(f"{label}: the id is used by more than one article")
    if article["category"] not in ARTICLE_CATEGORIES:
        allowed = ", ".join(ARTICLE_CATEGORIES)
        raise ValueError(f"{label}: category '{article['category']}' is not one of: {allowed}")


def load_articles(path: Path | str = ARTICLES_PATH) -> list[Article]:
    """Read the help articles and check every one of them.

    Args:
        path: The articles JSON file (default: ``data/help_articles.json``).

    Returns:
        The articles in file order. Each has ``article_id``, ``title``,
        ``category``, ``section``, ``keywords`` and ``content``, unchanged.

    Raises:
        FileNotFoundError: If ``path`` does not exist.
        json.JSONDecodeError: If the file is not valid JSON.
        ValueError: If an article is missing a key, has an empty text
            field, has an id in the wrong format or a repeated id, or has a
            category outside ``ARTICLE_CATEGORIES``. A broken article file
            is our own mistake, not something a user did, so it raises.
    """
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    if not isinstance(data, list) or not data:
        raise ValueError(f"{path}: expected a list with at least one article")

    seen_ids: set[str] = set()
    for position, article in enumerate(data, start=1):
        _check_article(article, position, seen_ids)
        seen_ids.add(article["article_id"])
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
