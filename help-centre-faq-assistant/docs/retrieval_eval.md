# Retrieval measurements and the answer threshold

Measured on 7 December 2026, with the code and data of the commit that last changed this file.

## Result

`DEFAULT_MIN_SCORE` is **0.10**. `retrieve` answers when the best article scores at or above it, and reports `found: False` otherwise, which the assistant turns into the offer of a ticket.

On the two general question files this gives no false answer. Questions that name a product are the weak spot: of 24 that no article covers, 5 are still answered from an unrelated article, down from 17 before the two rules described under "Questions that name a product".

## Reproduce

From `help-centre-faq-assistant/`:

    python scripts/eval_retrieval.py
    python scripts/eval_retrieval.py --questions data/eval_questions_check.json
    python scripts/eval_retrieval.py --questions data/eval_questions_products.json

Add `--details` for one line per question, or `--step 0.01` for a finer threshold table.

## What is measured

| term | meaning |
|---|---|
| Recall@1, Recall@3 | share of the answerable questions whose expected article is ranked first, or among the first three |
| MRR | mean of 1 / rank of the expected article |
| false answers | questions no article covers whose best score reaches the threshold |
| needless tickets | questions an article covers whose best score falls below the threshold |
| wrong article | questions an article covers that are answered from a different article |

Three question files are measured:

- `data/eval_questions.json`, 42 questions. The article keywords were written with these questions in view, so its figures are optimistic.
- `data/eval_questions_check.json`, 27 questions. Written after the keywords and not used to choose them, with the exceptions noted under Limits. This is the fairer picture of a question the module has never seen.
- `data/eval_questions_products.json`, 24 questions that name a product and that no article covers. Added after the review of the module showed that neither file above has such a question.

## Labelled questions

    42 labelled questions from eval_questions.json, 15 articles, default threshold 0.10

    Ranking, over the questions the articles can answer (threshold 0.0)

    | questions  |  n | Recall@1 | Recall@3 |  MRR  |
    |------------|---:|---------:|---------:|------:|
    | direct     | 15 |     1.00 |     1.00 | 1.000 |
    | paraphrase | 15 |     1.00 |     1.00 | 1.000 |
    | all        | 30 |     1.00 |     1.00 | 1.000 |

    Best score per question, by kind

    | kind          |  n |  min   | median |  max   |
    |---------------|---:|-------:|-------:|-------:|
    | direct        | 15 | 0.1916 | 0.3227 | 0.4063 |
    | paraphrase    | 15 | 0.1163 | 0.1748 | 0.2407 |
    | missing       |  7 | 0.0000 | 0.0296 | 0.0545 |
    | out_of_domain |  5 | 0.0000 | 0.0000 | 0.0354 |

    The error rates at each threshold

    | threshold | false answers   | needless tickets | wrong article   |
    |----------:|----------------:|-----------------:|----------------:|
    |      0.05 |  1 of 12 (  8%) |   0 of 30 (  0%) |  0 of 30 (  0%) |
    |      0.10 |  0 of 12 (  0%) |   0 of 30 (  0%) |  0 of 30 (  0%) |  <- default
    |      0.15 |  0 of 12 (  0%) |   6 of 30 ( 20%) |  0 of 30 (  0%) |
    |      0.20 |  0 of 12 (  0%) |  13 of 30 ( 43%) |  0 of 30 (  0%) |
    |      0.25 |  0 of 12 (  0%) |  17 of 30 ( 57%) |  0 of 30 (  0%) |
    |      0.30 |  0 of 12 (  0%) |  22 of 30 ( 73%) |  0 of 30 (  0%) |
    |      0.35 |  0 of 12 (  0%) |  25 of 30 ( 83%) |  0 of 30 (  0%) |
    |      0.40 |  0 of 12 (  0%) |  28 of 30 ( 93%) |  0 of 30 (  0%) |
    |      0.45 |  0 of 12 (  0%) |  30 of 30 (100%) |  0 of 30 (  0%) |
    |      0.50 |  0 of 12 (  0%) |  30 of 30 (100%) |  0 of 30 (  0%) |
    |      0.55 |  0 of 12 (  0%) |  30 of 30 (100%) |  0 of 30 (  0%) |
    |      0.60 |  0 of 12 (  0%) |  30 of 30 (100%) |  0 of 30 (  0%) |
    |      0.65 |  0 of 12 (  0%) |  30 of 30 (100%) |  0 of 30 (  0%) |
    |      0.70 |  0 of 12 (  0%) |  30 of 30 (100%) |  0 of 30 (  0%) |
    |      0.75 |  0 of 12 (  0%) |  30 of 30 (100%) |  0 of 30 (  0%) |
    |      0.80 |  0 of 12 (  0%) |  30 of 30 (100%) |  0 of 30 (  0%) |
    |      0.85 |  0 of 12 (  0%) |  30 of 30 (100%) |  0 of 30 (  0%) |
    |      0.90 |  0 of 12 (  0%) |  30 of 30 (100%) |  0 of 30 (  0%) |
    |      0.95 |  0 of 12 (  0%) |  30 of 30 (100%) |  0 of 30 (  0%) |

    false answers: questions no article covers whose best score reaches the threshold
    needless tickets: questions an article covers whose best score falls below it
    wrong article: questions an article covers that are answered from a different article

## Check questions

    27 labelled questions from eval_questions_check.json, 15 articles, default threshold 0.10

    Ranking, over the questions the articles can answer (threshold 0.0)

    | questions  |  n | Recall@1 | Recall@3 |  MRR  |
    |------------|---:|---------:|---------:|------:|
    | paraphrase | 15 |     0.67 |     0.93 | 0.783 |
    | all        | 15 |     0.67 |     0.93 | 0.783 |

    Best score per question, by kind

    | kind          |  n |  min   | median |  max   |
    |---------------|---:|-------:|-------:|-------:|
    | paraphrase    | 15 | 0.0532 | 0.1255 | 0.2391 |
    | missing       |  8 | 0.0000 | 0.0086 | 0.0905 |
    | out_of_domain |  4 | 0.0000 | 0.0269 | 0.0682 |

    The error rates at each threshold

    | threshold | false answers   | needless tickets | wrong article   |
    |----------:|----------------:|-----------------:|----------------:|
    |      0.05 |  4 of 12 ( 33%) |   0 of 15 (  0%) |  5 of 15 ( 33%) |
    |      0.10 |  0 of 12 (  0%) |   4 of 15 ( 27%) |  2 of 15 ( 13%) |  <- default
    |      0.15 |  0 of 12 (  0%) |  10 of 15 ( 67%) |  0 of 15 (  0%) |
    |      0.20 |  0 of 12 (  0%) |  14 of 15 ( 93%) |  0 of 15 (  0%) |
    |      0.25 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.30 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.35 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.40 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.45 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.50 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.55 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.60 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.65 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.70 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.75 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.80 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.85 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.90 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |
    |      0.95 |  0 of 12 (  0%) |  15 of 15 (100%) |  0 of 15 (  0%) |

    false answers: questions no article covers whose best score reaches the threshold
    needless tickets: questions an article covers whose best score falls below it
    wrong article: questions an article covers that are answered from a different article

## Questions that name a product

    24 labelled questions from eval_questions_products.json, 15 articles, default threshold 0.10

    No article covers any question in this file, so there is no ranking to measure.

    Best score per question, by kind

    | kind          |  n |  min   | median |  max   |
    |---------------|---:|-------:|-------:|-------:|
    | missing       | 24 | 0.0000 | 0.0296 | 0.1493 |

    The error rates at each threshold

    | threshold | false answers   | needless tickets | wrong article   |
    |----------:|----------------:|-----------------:|----------------:|
    |      0.05 | 11 of 24 ( 46%) |                - |               - |
    |      0.10 |  5 of 24 ( 21%) |                - |               - |  <- default
    |      0.15 |  0 of 24 (  0%) |                - |               - |
    |      0.20 |  0 of 24 (  0%) |                - |               - |
    |      0.25 |  0 of 24 (  0%) |                - |               - |
    |      0.30 |  0 of 24 (  0%) |                - |               - |
    |      0.35 |  0 of 24 (  0%) |                - |               - |
    |      0.40 |  0 of 24 (  0%) |                - |               - |
    |      0.45 |  0 of 24 (  0%) |                - |               - |
    |      0.50 |  0 of 24 (  0%) |                - |               - |
    |      0.55 |  0 of 24 (  0%) |                - |               - |
    |      0.60 |  0 of 24 (  0%) |                - |               - |
    |      0.65 |  0 of 24 (  0%) |                - |               - |
    |      0.70 |  0 of 24 (  0%) |                - |               - |
    |      0.75 |  0 of 24 (  0%) |                - |               - |
    |      0.80 |  0 of 24 (  0%) |                - |               - |
    |      0.85 |  0 of 24 (  0%) |                - |               - |
    |      0.90 |  0 of 24 (  0%) |                - |               - |
    |      0.95 |  0 of 24 (  0%) |                - |               - |

    false answers: questions no article covers whose best score reaches the threshold
    needless tickets: questions an article covers whose best score falls below it
    wrong article: questions an article covers that are answered from a different article

Before the two rules below, 17 of these 24 were answered at 0.10, each from an article that does not hold the answer. "What is the price of Aurora Buds?" scored 0.2180 and was answered from the Bluetooth pairing article. The product names are rare words that only the three product articles use, so a question that shared nothing but the name with an article scored as high as a real question (the lowest direct question scores 0.1916), and no threshold separated the two.

`Indexer.search` now applies two rules before the threshold is looked at:

1. An article gets no score from a question when the only words they share are product names. The name says which product is meant. It does not say what is asked.
2. A product article gets no score from a question that names only the other product. The battery article is about Aurora Buds, so it does not answer a battery question about the smartwatch.

The table above is measured with both rules: 5 of 24 are answered. The rules were written against these 24 questions, so this figure is optimistic in the same way as the labelled file's.

In the two general files nothing changes at 0.10: the same questions are answered, from the same articles, with the same scores. Two uncovered questions that used to get a small score from a product name alone now score 0 ("Is EMI available on the smartwatch?" and "Can I exchange my earbuds for a different colour?"), which is why the 0.05 row of the labelled table reads 1 of 12 where it read 2 of 12.

## Why 0.10

An invented answer is worse than a needless ticket, so the first test of a threshold is its false-answer count. 0.05 fails it on both general files (1 of 12 and 4 of 12). 0.10 is the lowest value in the table with no false answer on either of them, and going higher gains nothing on that count while it sends answerable questions to a ticket: at 0.15 the assistant refuses 6 of 30 labelled and 10 of 15 check questions that an article covers. At 0.10 the check file shows the price that remains: 4 of 15 covered questions are refused and 2 of 15 are answered from the wrong article. The highest score of an uncovered check question is 0.0905, so the margin below 0.10 is thin. A deployment that fears a wrong answer more than a ticket can set `MIN_RETRIEVAL_SCORE` higher without a code change.

## How the scores got here

All on the 42 labelled questions, threshold 0.10.

| state of the module | paraphrase Recall@1 | highest score of an uncovered question | false answers | needless tickets |
|---|---:|---:|---:|---:|
| TF-IDF as first built | 0.67 | 0.1837 | 5 of 12 | 3 of 30 |
| score multiplied by the share of the question's words that the articles use | 0.67 | 0.0612 | 0 of 12 | 9 of 30 |
| own short stop list, and customer words added to the keywords | 1.00 | 0.0545 | 0 of 12 | 0 of 30 |

The first row is the reason the scaffold's 0.45 could not stay: TF-IDF ignores words it has never seen, so "Can you gift wrap my order?" was scored as the single word "order" and reached 0.18, as high as a real question. The lowest score of a direct question stayed at 0.19 through all three states.

The product-name questions, on the 24 in `data/eval_questions_products.json`, threshold 0.10:

| state of the module | highest score | false answers |
|---|---:|---:|
| before the two product-name rules | 0.2180 | 17 of 24 |
| with both rules | 0.1493 | 5 of 24 |

## Limits

- The keywords were tuned on the labelled file. Its Recall@1 of 1.00 is not what a new question gets. The check file's 0.67 at rank 1 and 0.93 within the first three is closer.
- The check file is small and it is not a blind test. One person wrote the keywords and then the check questions. The review found five keywords from the keyword commit (tablet, too late, returning, delivery charge, account) that match words of a check question and of no labelled question. Without those five the check file's Recall@1 is 0.53 and not 0.67. The keyword "pay for delivery" was removed after that file showed it caused a false answer. A set written by someone who has not seen the keywords is still to be measured. With 12 uncovered questions, one question moves the false-answer rate by 8 points.
- Questions that name a product are only partly handled. 5 of the 24 in `data/eval_questions_products.json` are still answered from an article that does not hold the answer, because each shares an ordinary word with it. "What is the price of Aurora Buds?" meets "price" in the refund amount article. "How much does the Aurora Pulse cost?" meets "how much" and "cost" in the shipping charges article. Three questions about Aurora Buds meet "how", "time" or "noise cancelling" in the Aurora Buds battery article, and from there the product name carries the score. One more is refused only just, at 0.0995. The two rules also depend on the list of product names in `src/retrieval/indexer.py`, which has to grow with the catalogue, and "watch" used as a verb is read as the smartwatch.
- TF-IDF matches words, not meaning. "My smartwatch will not turn on any more, can I get a replacement?" does not reach the warranty claim article (rank 12). There is no stemming either, so "ship" and "shipping" are different words.
- A long question full of words the articles never use is pushed towards a ticket by the known-word share, even when one article covers it.
