"""Measure retrieval on a file of labelled questions (Member 1).

Run from the project folder:

    python scripts/eval_retrieval.py              # the three tables
    python scripts/eval_retrieval.py --step 0.01  # a finer threshold table
    python scripts/eval_retrieval.py --details    # one line per question as well
    python scripts/eval_retrieval.py --questions data/eval_questions_check.json
    python scripts/eval_retrieval.py --questions data/eval_questions_products.json

It goes through ``retrieve``, the same function the assistant calls, with a
threshold of 0.0, so every score is seen and nothing is cut off. It only
reads the data files and prints; it changes nothing.

``data/eval_questions.json`` is the set the keywords were written against.
``data/eval_questions_check.json`` was not used for that, so it is the fairer
picture of questions the module has never seen.
``data/eval_questions_products.json`` holds questions that name a product and
that no article covers, such as "What is the price of Aurora Buds?".
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # so "src" is importable

from src.retrieval import load_articles, retrieve  # noqa: E402
from src.retrieval.indexer import DATA_DIR  # noqa: E402
from src.retrieval.retriever import DEFAULT_MIN_SCORE  # noqa: E402

QUESTIONS_PATH = DATA_DIR / "eval_questions.json"
KINDS = ("direct", "paraphrase", "missing", "out_of_domain")


def measure(questions: list[dict]) -> list[dict]:
    """One row per question: its best score and where the right article ranked."""
    every_article = len(load_articles())
    rows = []
    for item in questions:
        outcome = retrieve(item["question"], top_k=every_article, min_score=0.0)
        ranked = [hit["article_id"] for hit in outcome["results"]]
        expected = item["expected_article_id"]
        rows.append(
            {
                "kind": item["kind"],
                "answerable": item["answerable"],
                "question": item["question"],
                "expected": expected,
                "top_score": outcome["top_score"],
                "top_article": ranked[0] if ranked else None,
                # 1 = ranked first; 0 = not returned at all, or nothing was expected
                "rank": ranked.index(expected) + 1 if expected in ranked else 0,
            }
        )
    return rows


def ranking_line(rows: list[dict]) -> tuple[int, float, float, float]:
    """n, Recall@1, Recall@3 and MRR for a set of answerable questions."""
    n = len(rows)
    recall_1 = sum(row["rank"] == 1 for row in rows) / n
    recall_3 = sum(1 <= row["rank"] <= 3 for row in rows) / n
    mrr = sum(1 / row["rank"] for row in rows if row["rank"]) / n
    return n, recall_1, recall_3, mrr


def rates(rows: list[dict], threshold: float) -> tuple[int, int, int, int, int]:
    """Counts behind the three error rates at one threshold."""

    def answered(row: dict) -> bool:  # the same rule as ``found`` in retrieve
        return row["top_score"] > 0 and row["top_score"] >= threshold

    answerable = [row for row in rows if row["answerable"]]
    unanswerable = [row for row in rows if not row["answerable"]]
    false_answers = sum(answered(row) for row in unanswerable)
    needless_tickets = sum(not answered(row) for row in answerable)
    wrong_article = sum(answered(row) and row["rank"] != 1 for row in answerable)
    return false_answers, len(unanswerable), needless_tickets, wrong_article, len(answerable)


def share(count: int, total: int) -> str:
    """'3 of 12 ( 25%)', or a dash when the file has no question of that sort."""
    return f"{count:>2} of {total} ({count / total:>4.0%})" if total else "-"


def thresholds(step: float) -> list[float]:
    count = round(0.95 / step)
    return [round(step * i, 4) for i in range(1, count + 1) if step * i <= 0.95 + 1e-9]


def print_ranking(rows: list[dict]) -> None:
    answerable = [row for row in rows if row["answerable"]]
    if not answerable:
        print("No article covers any question in this file, so there is no ranking to measure.")
        return
    print("Ranking, over the questions the articles can answer (threshold 0.0)\n")
    print("| questions  |  n | Recall@1 | Recall@3 |  MRR  |")
    print("|------------|---:|---------:|---------:|------:|")
    groups = [(kind, [row for row in answerable if row["kind"] == kind]) for kind in ("direct", "paraphrase")]
    for name, group in groups + [("all", answerable)]:
        if not group:  # the check file has no direct questions
            continue
        n, recall_1, recall_3, mrr = ranking_line(group)
        print(f"| {name:<10} | {n:>2} | {recall_1:>8.2f} | {recall_3:>8.2f} | {mrr:>5.3f} |")


def print_scores(rows: list[dict]) -> None:
    print("\nBest score per question, by kind\n")
    print("| kind          |  n |  min   | median |  max   |")
    print("|---------------|---:|-------:|-------:|-------:|")
    for kind in KINDS:
        scores = [row["top_score"] for row in rows if row["kind"] == kind]
        if not scores:
            continue
        print(
            f"| {kind:<13} | {len(scores):>2} | {min(scores):.4f} |"
            f" {statistics.median(scores):.4f} | {max(scores):.4f} |"
        )


def print_thresholds(rows: list[dict], step: float) -> None:
    print("\nThe error rates at each threshold\n")
    print("| threshold | false answers   | needless tickets | wrong article   |")
    print("|----------:|----------------:|-----------------:|----------------:|")
    for threshold in thresholds(step):
        false_answers, unanswerable, needless, wrong, answerable = rates(rows, threshold)
        mark = "  <- default" if abs(threshold - DEFAULT_MIN_SCORE) < 1e-9 else ""
        print(
            f"| {threshold:>9.2f} | {share(false_answers, unanswerable):>15} |"
            f" {share(needless, answerable):>16} | {share(wrong, answerable):>15} |{mark}"
        )
    print("\nfalse answers: questions no article covers whose best score reaches the threshold")
    print("needless tickets: questions an article covers whose best score falls below it")
    print("wrong article: questions an article covers that are answered from a different article")


def print_details(rows: list[dict]) -> None:
    print("\nEvery question, highest score first within its kind\n")
    for kind in KINDS:
        of_kind = sorted((r for r in rows if r["kind"] == kind), key=lambda r: -r["top_score"])
        if not of_kind:
            continue
        print(f"{kind}:")
        for row in of_kind:
            if row["answerable"]:
                note = "ok" if row["rank"] == 1 else f"expected {row['expected']} at rank {row['rank'] or 'none'}"
            else:
                note = ""
            print(f"  {row['top_score']:.4f}  {row['top_article'] or '-':<7} {note:<32} {row['question']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure retrieval on a file of labelled questions.")
    parser.add_argument("--questions", type=Path, default=QUESTIONS_PATH, help="the question file to measure")
    parser.add_argument("--step", type=float, default=0.05, help="gap between thresholds (default 0.05)")
    parser.add_argument("--details", action="store_true", help="also print one line per question")
    args = parser.parse_args()
    if not 0 < args.step <= 0.5:
        parser.error("--step must be above 0 and at most 0.5")

    if not args.questions.is_file():
        parser.error(f"no question file at {args.questions}")

    questions = json.loads(args.questions.read_text(encoding="utf-8"))
    rows = measure(questions)

    print(
        f"{len(questions)} labelled questions from {args.questions.name},"
        f" {len(load_articles())} articles, default threshold {DEFAULT_MIN_SCORE:.2f}\n"
    )
    print_ranking(rows)
    print_scores(rows)
    print_thresholds(rows, args.step)
    if args.details:
        print_details(rows)


if __name__ == "__main__":
    main()
