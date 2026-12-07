"""Help article loading and index construction (Member 1).

Responsibilities:
    * ``load_articles``  -> read and check ``data/help_articles.json``.
    * ``Indexer``        -> build a TF-IDF index over the articles and search it.
                            A score is the cosine similarity, scaled down
                            for a question with words that no article uses.
                            An article that matches a question only on a
                            product's name gets no score.
    * ``build_index``    -> convenience wrapper that loads + builds in one call.

The index uses scikit-learn's ``TfidfVectorizer``, which is one of the
pinned packages. Nothing is downloaded and no network is used.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer

from src.contracts import ARTICLE_CATEGORIES, ARTICLE_ID_PATTERN

# Project-relative default location of the FAQ corpus.
DATA_DIR: Path = Path(__file__).resolve().parent.parent.parent / "data"
ARTICLES_PATH: Path = DATA_DIR / "help_articles.json"

# One help article as a plain dict, with the keys listed below.
Article = dict[str, Any]

# Words that are dropped from articles and questions before indexing. The
# list is short on purpose. scikit-learn's built-in English list also drops
# "where", "when", "how", "not" and "back", and a help centre needs those:
# without them "Where is my order?" is the single word "order".
COMMON_WORDS: list[str] = (
    "a an the this that these those "                               # pointers
    "i me my mine we us our you your yours he she it its they them their "
    "am is are was were be been being do does did doing have has had having "
    "can could will would shall should may might must "
    "to of in on at by for from with about into as and or but if so than then there "
    "please any some also just very too "                           # fillers
    "what which who whom why"                                       # no topic in these
).split()

# The products the shop sells and the words customers use for each of them.
# A product's name says which product a question is about. It does not say
# what is asked, so a name alone never earns an article a score (see
# ``Indexer.can_answer``). A new product needs a line here.
PRODUCT_WORDS: dict[str, tuple[str, ...]] = {
    "Aurora Buds": ("buds", "earbuds", "earbud", "earphones"),
    "Aurora Pulse": ("pulse", "smartwatch", "watch"),
}
BRAND_WORDS: tuple[str, ...] = ("aurora",)
NAME_WORDS: frozenset[str] = frozenset(BRAND_WORDS).union(*PRODUCT_WORDS.values())

# The articles in this category describe one product each.
PRODUCT_CATEGORY: str = "product"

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


def article_text(article: Article) -> str:
    """The text that is indexed for one article: title, keywords and content."""
    return " ".join([article["title"], " ".join(article["keywords"]), article["content"]])


def products_named(words: set[str]) -> set[str]:
    """The products that a set of words names, by their keys in ``PRODUCT_WORDS``."""
    return {product for product, names in PRODUCT_WORDS.items() if words.intersection(names)}


class Indexer:
    """A TF-IDF index over the help articles.

    Attributes:
        articles: The articles the index was built from, in file order.
        vectorizer: The fitted ``TfidfVectorizer``. It holds the vocabulary
            and turns a question into the same kind of vector as an article.
        matrix: One row of TF-IDF weights per article, each of length 1.
        article_words: The distinct single words of each article.
        article_products: The product each article in the product category
            describes, as a set. Empty for every other article.
    """

    def __init__(self, articles: list[Article] | None = None) -> None:
        self.articles: list[Article] = articles or []
        self.vectorizer: TfidfVectorizer | None = None
        self.matrix: Any | None = None
        self.article_words: list[set[str]] = []
        self.article_products: list[set[str]] = []
        self._split: Any | None = None  # the vectorizer's own way of splitting text into terms

    def build(self, articles: list[Article] | None = None) -> "Indexer":
        """Fit the vectorizer on the articles and keep their matrix.

        The same articles always give the same index, so the same question
        always gets the same scores.
        """
        if articles is not None:
            self.articles = articles
        if not self.articles:
            raise ValueError("cannot build an index without articles")

        self.vectorizer = TfidfVectorizer(
            lowercase=True,        # "Return" and "return" are one term
            stop_words=COMMON_WORDS,  # drop words such as "the" and "my"; keep "where", "not"
            ngram_range=(1, 2),    # index single words and pairs of words
            sublinear_tf=True,     # a repeated word counts 1 + ln(count), not count
        )
        self.matrix = self.vectorizer.fit_transform(
            article_text(article) for article in self.articles
        )
        self._split = self.vectorizer.build_analyzer()
        self.article_words = [self.words_of(article_text(article)) for article in self.articles]
        self.article_products = [
            products_named(words) if article["category"] == PRODUCT_CATEGORY else set()
            for article, words in zip(self.articles, self.article_words)
        ]
        return self

    def is_built(self) -> bool:
        """Return whether the index has been built."""
        return self.matrix is not None

    def words_of(self, text: str) -> set[str]:
        """The distinct single words of ``text``, taken the way the index takes them.

        Lower case, with the common words dropped. Pairs of words are left out.
        """
        if self._split is None:
            raise RuntimeError("call build() before words_of()")
        return {term for term in self._split(text) if " " not in term}

    def known_share(self, query: str) -> float:
        """Share of the words in ``query`` that occur in at least one article.

        The words are taken the way the index takes them: lower case, with
        the common words dropped, and each distinct word counted once.
        "Can you gift wrap my order?" leaves gift, wrap and order. Only
        "order" is in an article, so the share is one third. A query with
        no words left has a share of 0.0.
        """
        if self.vectorizer is None or self._split is None:
            raise RuntimeError("call build() before known_share()")

        words = self.words_of(query)
        if not words:
            return 0.0
        known = sum(1 for word in words if word in self.vectorizer.vocabulary_)
        return known / len(words)

    def can_answer(self, position: int, words: set[str]) -> bool:
        """Whether the article at ``position`` may score for a question with these words.

        Two cases are ruled out. In both, the match is on a product's name
        and not on what is asked:

        * The only words shared are product names. "What is the price of
          Aurora Buds?" shares nothing else with the pairing article.
        * The article describes one product and the question names only
          the other. "How long does the smartwatch battery last?" is not
          answered by the article on the Aurora Buds battery.
        """
        shared = words & self.article_words[position]
        if not shared - NAME_WORDS:
            return False
        described, asked = self.article_products[position], products_named(words)
        return not (described and asked and not described & asked)

    def search(self, query: str, top_k: int = 3) -> list[tuple[int, float]]:
        """Score every article against ``query`` and return the best ones.

        The score is the cosine similarity multiplied by ``known_share``.
        The vectorizer drops a word it has never seen, so on its own the
        cosine only says how well an article matches the part of the query
        the index understood. The multiplication counts the rest against it.
        An article that ``can_answer`` rules out scores 0.

        Returns:
            Up to ``top_k`` pairs of (position of the article in
            ``self.articles``, score from 0 to 1), best first. An article
            that shares no term with the query scores 0 and is left out, so
            the list can be shorter than ``top_k`` or empty.
        """
        if self.vectorizer is None or self.matrix is None:
            raise RuntimeError("call build() before search()")

        query_vector = self.vectorizer.transform([query])
        # Every row has length 1, so this dot product is the cosine similarity.
        cosine = (self.matrix @ query_vector.T).toarray().ravel()
        scores = cosine * self.known_share(query)
        words = self.words_of(query)
        for position in range(len(scores)):
            if scores[position] > 0 and not self.can_answer(position, words):
                scores[position] = 0.0
        # Best score first. On a tie the earlier article wins, so the order is stable.
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
        return [(i, float(scores[i])) for i in order[:top_k] if scores[i] > 0]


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
    """
    if articles is None:
        articles = load_articles(path)
    return Indexer(articles).build(articles)
