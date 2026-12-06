# Retrieval measurements and the answer threshold

Measured on 6 December 2026, with the code and data of the commit that adds this file.

## Result

`DEFAULT_MIN_SCORE` is **0.10**. `retrieve` answers when the best article scores at or above it, and reports `found: False` otherwise, which the assistant turns into the offer of a ticket.

## Reproduce

From `help-centre-faq-assistant/`:

    python scripts/eval_retrieval.py
    python scripts/eval_retrieval.py --questions data/eval_questions_check.json

Add `--details` for one line per question, or `--step 0.01` for a finer threshold table.

## What is measured

| term | meaning |
|---|---|
| Recall@1, Recall@3 | share of the answerable questions whose expected article is ranked first, or among the first three |
| MRR | mean of 1 / rank of the expected article |
| false answers | questions no article covers whose best score reaches the threshold |
| needless tickets | questions an article covers whose best score falls below the threshold |
| wrong article | questions an article covers that are answered from a different article |

Two question files are measured:

- `data/eval_questions.json`, 42 questions. The article keywords were written with these questions in view, so its figures are optimistic.
- `data/eval_questions_check.json`, 27 questions. Written after the keywords and not used to choose them, with the one exception noted under Limits. This is the fairer picture of a question the module has never seen.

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
    | missing       |  7 | 0.0000 | 0.0330 | 0.0545 |
    | out_of_domain |  5 | 0.0000 | 0.0000 | 0.0354 |

    The error rates at each threshold

    | threshold | false answers   | needless tickets | wrong article   |
    |----------:|----------------:|-----------------:|----------------:|
    |      0.05 |  2 of 12 ( 17%) |   0 of 30 (  0%) |  0 of 30 (  0%) |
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
    | missing       |  8 | 0.0000 | 0.0220 | 0.0905 |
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

## Why 0.10

An invented answer is worse than a needless ticket, so the first test of a threshold is its false-answer count. 0.05 fails it on both files (2 of 12 and 4 of 12). 0.10 is the lowest value in the table with no false answer on either file, and going higher gains nothing on that count while it sends answerable questions to a ticket: at 0.15 the assistant refuses 6 of 30 labelled and 10 of 15 check questions that an article covers. At 0.10 the check file shows the price that remains: 4 of 15 covered questions are refused and 2 of 15 are answered from the wrong article. The highest score of an uncovered check question is 0.0905, so the margin below 0.10 is thin. A deployment that fears a wrong answer more than a ticket can set `MIN_RETRIEVAL_SCORE` higher without a code change.

## How the scores got here

All on the 42 labelled questions, threshold 0.10.

| state of the module | paraphrase Recall@1 | highest score of an uncovered question | false answers | needless tickets |
|---|---:|---:|---:|---:|
| TF-IDF as first built | 0.67 | 0.1837 | 5 of 12 | 3 of 30 |
| score multiplied by the share of the question's words that the articles use | 0.67 | 0.0612 | 0 of 12 | 9 of 30 |
| own short stop list, and customer words added to the keywords | 1.00 | 0.0545 | 0 of 12 | 0 of 30 |

The first row is the reason the scaffold's 0.45 could not stay: TF-IDF ignores words it has never seen, so "Can you gift wrap my order?" was scored as the single word "order" and reached 0.18, as high as a real question. The lowest score of a direct question stayed at 0.19 through all three states.

## Limits

- The keywords were tuned on the labelled file. Its Recall@1 of 1.00 is not what a new question gets. The check file's 0.67 at rank 1 and 0.93 within the first three is closer.
- The check file is small, and it is not perfectly clean: the keyword "pay for delivery" was removed after that file showed it caused a false answer. Nothing else was changed in response to it. With 12 uncovered questions, one question moves the false-answer rate by 8 points.
- TF-IDF matches words, not meaning. "My smartwatch will not turn on any more, can I get a replacement?" does not reach the warranty claim article (rank 14). There is no stemming either, so "ship" and "shipping" are different words.
- A long question full of words the articles never use is pushed towards a ticket by the known-word share, even when one article covers it.
