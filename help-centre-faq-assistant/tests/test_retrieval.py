"""Unit tests for the knowledge base and retrieval (Member 1).

They read the same data files as the application and the measurement
script, so a test and a measurement can never disagree about the data.
"""

from __future__ import annotations

import json
import re
from collections import Counter

import pytest

from src.contracts import ARTICLE_CATEGORIES, ARTICLE_ID_PATTERN, RetrievalHit, RetrievalOutcome
from src.retrieval import load_articles, retrieve
from src.retrieval import retriever as retriever_module
from src.retrieval.indexer import (
    ARTICLES_PATH,
    DATA_DIR,
    PRODUCT_CATEGORY,
    PRODUCT_WORDS,
    Indexer,
    build_index,
    products_named,
)

QUESTION_FILES = ("eval_questions.json", "eval_questions_check.json", "eval_questions_products.json")


def read_questions(name):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


QUESTIONS = read_questions("eval_questions.json")
DIRECT = [q for q in QUESTIONS if q["kind"] == "direct"]
NOT_COVERED = [q for q in QUESTIONS if not q["answerable"]]  # missing and out_of_domain

# Low enough to let any real match through. Used where a test is about the
# ranking or the shape of the result, and not about the threshold itself.
LOW = 0.01


@pytest.fixture(autouse=True)
def no_settings_from_the_environment(monkeypatch):
    """The tests must not depend on a setting on the machine that runs them."""
    monkeypatch.delenv("MIN_RETRIEVAL_SCORE", raising=False)
    monkeypatch.delenv("RETRIEVAL_TOP_K", raising=False)


# ----------------------------------------------------------- the article file

def test_article_file_is_sound():
    articles = load_articles()
    ids = [article["article_id"] for article in articles]

    assert len(articles) >= 12
    assert len(set(ids)) == len(ids)
    assert all(re.fullmatch(ARTICLE_ID_PATTERN, article_id) for article_id in ids)
    assert all(article["category"] in ARTICLE_CATEGORIES for article in articles)

    per_category = Counter(article["category"] for article in articles)
    assert all(per_category[category] >= 2 for category in ARTICLE_CATEGORIES)


def _repeat_an_id(articles):
    articles[1]["article_id"] = articles[0]["article_id"]


def _drop_a_key(articles):
    del articles[0]["title"]


def _empty_the_content(articles):
    articles[0]["content"] = "   "


def _keywords_as_one_string(articles):
    articles[0]["keywords"] = "send back, exchange"


@pytest.mark.parametrize(
    "damage, message",
    [
        (_repeat_an_id, "more than one article"),
        (_drop_a_key, "missing key 'title'"),
        (_empty_the_content, "'content' must be text"),
        (_keywords_as_one_string, "'keywords' must be a list"),
    ],
)
def test_loader_rejects_a_broken_file(tmp_path, damage, message):
    articles = json.loads(ARTICLES_PATH.read_text(encoding="utf-8"))
    damage(articles)
    broken = tmp_path / "help_articles.json"
    broken.write_text(json.dumps(articles), encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        load_articles(broken)


# --------------------------------------------------------- the question files

@pytest.mark.parametrize("name", QUESTION_FILES)
def test_question_file_is_labelled_consistently(name):
    article_ids = {article["article_id"] for article in load_articles()}

    for item in read_questions(name):
        assert set(item) == {"question", "answerable", "expected_article_id", "kind"}
        if item["answerable"]:
            assert item["kind"] in ("direct", "paraphrase")
            assert item["expected_article_id"] in article_ids
        else:
            assert item["kind"] in ("missing", "out_of_domain")
            assert item["expected_article_id"] is None


def test_no_question_is_in_two_files():
    questions = [item["question"].lower() for name in QUESTION_FILES for item in read_questions(name)]

    assert len(set(questions)) == len(questions)


def test_product_questions_are_all_uncovered_and_name_a_product():
    index = build_index()

    for item in read_questions("eval_questions_products.json"):
        assert item["answerable"] is False
        assert products_named(index.words_of(item["question"]))


# ------------------------------------------------------- answers and refusals
# These two use the default threshold, so they fail if it is set too high or too low.

@pytest.mark.parametrize("item", DIRECT, ids=[q["expected_article_id"] for q in DIRECT])
def test_direct_question_ranks_its_own_article_first(item):
    outcome = retrieve(item["question"])

    assert outcome["found"] is True
    assert outcome["results"][0]["article_id"] == item["expected_article_id"]


@pytest.mark.parametrize("item", NOT_COVERED, ids=[q["question"][:24] for q in NOT_COVERED])
def test_question_no_article_covers_is_not_found(item):
    outcome = retrieve(item["question"])

    assert outcome["found"] is False
    assert outcome["results"] == []


@pytest.mark.parametrize(
    "question, article_id",
    [
        ("Where is my order?", "ART-09"),
        ("How long does delivery take?", "ART-07"),
        ("When will I get my refund?", "ART-10"),
    ],
)
def test_question_words_point_to_the_right_article(question, article_id):
    # Without "where", "how long" and "when" these three are just "order", "delivery" and "refund".
    outcome = retrieve(question, min_score=LOW)

    assert outcome["results"][0]["article_id"] == article_id


@pytest.mark.parametrize("query", ["", "   \n\t "])
def test_empty_question_is_not_found(query):
    outcome = retrieve(query, min_score=0.0)

    assert outcome["found"] is False
    assert outcome["top_score"] == 0.0
    assert outcome["results"] == []


# ----------------------------------------------- words the articles never use

def test_known_share_counts_the_words_the_articles_use():
    index = build_index()

    assert index.known_share("refund") == 1.0
    assert index.known_share("Can you gift wrap my order?") == pytest.approx(1 / 3)  # only "order"
    assert index.known_share("zzz qqq") == 0.0
    assert index.known_share("") == 0.0
    assert index.known_share("the of and") == 0.0  # nothing but common words


def test_unknown_words_lower_the_score():
    # Both questions reach the index as the one word "order".
    plain = retrieve("order", min_score=0.0)
    padded = retrieve("Can you gift wrap my order?", min_score=0.0)

    assert padded["top_score"] == pytest.approx(plain["top_score"] / 3, abs=0.001)


def test_uncovered_questions_score_well_below_the_direct_ones():
    def best(items):
        return [retrieve(item["question"], min_score=0.0)["top_score"] for item in items]

    highest_uncovered = max(best(NOT_COVERED))
    lowest_direct = min(best(DIRECT))

    # A threshold needs room on both sides, so ask for a factor of two.
    assert highest_uncovered * 2 < lowest_direct


# ------------------------------------------------ questions that name a product

def ranked_ids(question):
    index = build_index()
    return [index.articles[position]["article_id"] for position, _ in index.search(question, top_k=15)]


def test_each_product_article_describes_one_product():
    index = build_index()

    for article, products in zip(index.articles, index.article_products):
        if article["category"] == PRODUCT_CATEGORY:
            assert len(products) == 1, article["article_id"]
            assert products <= set(PRODUCT_WORDS)
        else:
            assert products == set()


def test_product_name_alone_earns_no_score():
    # "Aurora" and "Buds" are all this question shares with the two articles about them.
    question = "What colours do Aurora Buds come in?"

    assert "ART-01" not in ranked_ids(question) and "ART-03" not in ranked_ids(question)
    assert retrieve(question)["found"] is False


def test_product_article_does_not_answer_for_the_other_product():
    buds = retrieve("How long does the Aurora Buds battery last?")
    watch = retrieve("How long does the smartwatch battery last?")

    assert buds["found"] is True and buds["results"][0]["article_id"] == "ART-01"
    assert "ART-01" not in ranked_ids("How long does the smartwatch battery last?")
    assert watch["found"] is False


def test_question_that_names_both_products_keeps_both_kinds_of_article():
    assert ranked_ids("Can I pair my earbuds with my smartwatch?")[0] == "ART-03"


def test_product_name_does_not_block_an_article_about_no_product():
    # The return window article describes no single product, so a watch question may use it.
    outcome = retrieve("How long do I have to return my smartwatch?")

    assert outcome["found"] is True and outcome["results"][0]["article_id"] == "ART-04"


def test_most_uncovered_product_questions_are_refused():
    questions = read_questions("eval_questions_products.json")
    answered = [item["question"] for item in questions if retrieve(item["question"])["found"]]

    # 17 of the 24 were answered before the two rules. docs/retrieval_eval.md names the 5 that remain.
    assert len(answered) <= 5, answered


# -------------------------------------------------------------- the threshold

def test_threshold_passed_to_the_call_is_used():
    question = DIRECT[0]["question"]

    refused = retrieve(question, min_score=0.99)
    answered = retrieve(question, min_score=LOW)

    assert refused["found"] is False and refused["results"] == []
    assert refused["threshold"] == 0.99
    assert refused["top_score"] == answered["top_score"] > 0
    assert answered["found"] is True and answered["threshold"] == LOW


def test_threshold_order_is_call_then_environment_then_default(monkeypatch):
    question = DIRECT[0]["question"]
    assert retrieve(question)["threshold"] == retriever_module.DEFAULT_MIN_SCORE

    monkeypatch.setenv("MIN_RETRIEVAL_SCORE", "0.02")
    assert retrieve(question)["threshold"] == 0.02
    assert retrieve(question, min_score=0.5)["threshold"] == 0.5


def test_unusable_threshold_setting_is_reported(monkeypatch):
    monkeypatch.setenv("MIN_RETRIEVAL_SCORE", "high")

    with pytest.raises(ValueError, match="MIN_RETRIEVAL_SCORE"):
        retrieve("return window")


# A score is from 0 to 1. 45 and nan would refuse every question, -1 would answer every one.
@pytest.mark.parametrize("value", ["45", "-1", "1.01", "nan", "inf"])
def test_threshold_setting_outside_0_to_1_is_reported(monkeypatch, value):
    monkeypatch.setenv("MIN_RETRIEVAL_SCORE", value)

    with pytest.raises(ValueError, match="MIN_RETRIEVAL_SCORE must be between 0 and 1"):
        retrieve("return window")


@pytest.mark.parametrize("value", [45, -1, float("nan")])
def test_threshold_argument_outside_0_to_1_is_reported(value):
    with pytest.raises(ValueError, match="min_score must be between 0 and 1"):
        retrieve("return window", min_score=value)


def test_thresholds_of_0_and_1_are_allowed():
    question = DIRECT[0]["question"]

    assert retrieve(question, min_score=0)["found"] is True
    assert retrieve(question, min_score=1)["found"] is False


# ------------------------------------------------------ how many are returned

MANY_MATCHES = "return refund delivery warranty order"  # words from more than five articles


def test_top_k_order_is_call_then_environment_then_default(monkeypatch):
    assert len(retrieve(MANY_MATCHES, min_score=LOW)["results"]) == retriever_module.DEFAULT_TOP_K == 3

    monkeypatch.setenv("RETRIEVAL_TOP_K", "5")
    assert len(retrieve(MANY_MATCHES, min_score=LOW)["results"]) == 5
    assert len(retrieve(MANY_MATCHES, top_k=2, min_score=LOW)["results"]) == 2

    monkeypatch.setenv("RETRIEVAL_TOP_K", "0")  # below 1 is treated as 1, as for the argument
    assert len(retrieve(MANY_MATCHES, min_score=LOW)["results"]) == 1


def test_unusable_top_k_setting_is_reported(monkeypatch):
    monkeypatch.setenv("RETRIEVAL_TOP_K", "many")

    with pytest.raises(ValueError, match="RETRIEVAL_TOP_K"):
        retrieve("return window")


# ------------------------------------------------------- shape and stability

@pytest.mark.parametrize("top_k", [1, 3, 5])
def test_results_are_best_first_and_within_top_k(top_k):
    outcome = retrieve(MANY_MATCHES, top_k=top_k, min_score=LOW)
    scores = [hit["score"] for hit in outcome["results"]]

    assert 1 <= len(scores) <= top_k
    assert scores == sorted(scores, reverse=True)
    assert all(0 < score <= 1 for score in scores)
    assert outcome["top_score"] == scores[0]


def test_top_k_below_one_returns_one_result():
    assert len(retrieve("return", top_k=0, min_score=LOW)["results"]) == 1


def test_outcome_and_hits_have_exactly_the_contract_keys():
    outcome = retrieve(DIRECT[0]["question"], min_score=LOW)

    assert set(outcome) == set(RetrievalOutcome.__annotations__)
    assert all(set(hit) == set(RetrievalHit.__annotations__) for hit in outcome["results"])


def test_content_is_the_article_text_unchanged():
    by_id = {article["article_id"]: article for article in load_articles()}
    hit = retrieve(DIRECT[0]["question"], min_score=LOW)["results"][0]

    assert hit["content"] == by_id[hit["article_id"]]["content"]


def test_same_question_gives_the_same_outcome():
    question = DIRECT[0]["question"]

    assert retrieve(question, min_score=LOW) == retrieve(question, min_score=LOW)


def test_index_is_built_once(monkeypatch):
    builds = []
    real_build = Indexer.build

    def counting_build(self, articles=None):
        builds.append(1)
        return real_build(self, articles)

    monkeypatch.setattr(Indexer, "build", counting_build)
    monkeypatch.setattr(retriever_module, "_shared", None)  # start with no retriever

    retrieve("refund")
    retrieve("warranty")

    assert len(builds) == 1
