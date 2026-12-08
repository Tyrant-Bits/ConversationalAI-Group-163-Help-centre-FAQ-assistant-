# Help-Centre FAQ Assistant

A deterministic help-centre assistant for the fictional **Aurora Store**. It answers only from the bundled help articles and shows the source for each answer. When no article covers a question, it says so and offers a support ticket. It collects and validates the ticket details, shows a draft and waits for an explicit yes before saving, then reports the id returned by the ticket service. It can also look up tickets by id or email.

The assistant uses no language model and makes no network calls. All shop data, tickets, and conversations are synthetic.

## Requirements

- Python 3.10 or newer (tested on 3.10 and 3.12)
- A virtual environment

## Setup

The commands below use `python3.12`; substitute `python3.10` when using Python 3.10.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Copy `.env.example` afresh rather than reusing an old `.env`. `app.py` loads `.env`, so a stale file from an earlier version can still set the old retrieval threshold `0.45`; the app will then refuse questions while the tests still pass, because the tests do not read `.env`.

## Running

Web chat:

```bash
streamlit run app.py
```

Console chat:

```bash
python app.py
```

Console commands:

- `/new` — reset the conversation and start a new session id
- `/state` — print the latest conversation state as JSON
- `quit` or `exit` — leave the chat

## Tests and measurements

```bash
pytest -q
pytest -m scenario -v
python scripts/scenario_report.py
python scripts/eval_retrieval.py
```

`pytest -m scenario -v` lists the ten end-to-end scenarios. `python scripts/scenario_report.py` regenerates `docs/test_table.md` from those tests. Retrieval measurements are reproduced by `python scripts/eval_retrieval.py`; the measured tables and their limits are in `docs/retrieval_eval.md`.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `MIN_RETRIEVAL_SCORE` | `0.10` | Minimum similarity score for an article to be used as an answer. |
| `RETRIEVAL_TOP_K` | `3` | Number of candidate articles retrieval considers. |
| `TICKETS_PATH` | `data/runtime/tickets.json` when blank | Runtime ticket store path. |
| `SERVICE_FAILURE_MODE` | blank/off | Set to `unavailable` to simulate a ticket-system outage. |
| `LOG_DIR` | `logs` | Root directory for transcript logs. |

## Transcripts

Each chat turn is appended as one JSON line under `logs/transcripts/`; this runtime output is git-ignored. Set `LOG_DIR` to write them somewhere else. `docs/transcripts/` holds the five report transcripts. They were produced by running the real console chat with scripted input and exporting the resulting JSONL logs with `export_markdown`.

## Module map

| Member | Area | Responsibility |
|---|---|---|
| Member 1 Prithvi Mohanty | `src/retrieval/` | Help-article loading, indexing, retrieval scores, thresholds, and retrieval measurements. |
| Member 2 Ashwin Kanth | `src/dialogue/` | Rule-based intent and slot extraction, conversation state, and the dialogue orchestrator. |
| Member 3 Piyali Sarkar | `src/services/` | Input validation and the file-backed mock ticket service. |
| Member 4 Sri Rama Krishna (plan owner) | `app.py`, `src/transcript.py`, `tests/`, README, release | Chat entrypoints, transcript logging, tests, documentation, and release preparation. |

Member 4's work was built by Piyali Sarkar (foundation, app, transcript log, README) and Prithvi Mohanty (end-to-end tests and test table) after a hand-over; see the commit history.

## File layout

Generated from `git ls-files`:

```text
.env.example
.gitignore
README.md
app.py
data/eval_questions.json
data/eval_questions_check.json
data/eval_questions_products.json
data/help_articles.json
data/mock_tickets.json
docs/retrieval_eval.md
docs/test_table.md
docs/transcripts/S1_faq_answer.md
docs/transcripts/S2_ticket_created.md
docs/transcripts/S3_email_correction.md
docs/transcripts/S4_ticket_lookup.md
docs/transcripts/S5_out_of_scope.md
logs/transcripts/.gitkeep
pytest.ini
requirements.txt
scripts/eval_retrieval.py
scripts/scenario_report.py
src/__init__.py
src/contracts.py
src/dialogue/__init__.py
src/dialogue/nlu.py
src/dialogue/orchestrator.py
src/dialogue/state.py
src/retrieval/__init__.py
src/retrieval/indexer.py
src/retrieval/retriever.py
src/services/__init__.py
src/services/ticket_service.py
src/services/validator.py
src/transcript.py
tests/__init__.py
tests/conftest.py
tests/test_app.py
tests/test_dialogue.py
tests/test_edge_cases.py
tests/test_nlu.py
tests/test_retrieval.py
tests/test_scenarios.py
tests/test_services.py
tests/test_transcript.py
```

## Prayogshala notes

The documented lab is the Conversational AI course (AIMLCZG521) at <https://prayogshala.bits-pilani.ac.in>, opened with BITS single sign-on. It launches JupyterLab, and the work is done in its terminal. Usage costs budget per minute while the session runs. The session ends after 15 idle minutes, and the pod and all files are deleted when it is stopped. Keep the Prayogshala tab open and save evidence before stopping.

Steps for the lab terminal:

```bash
python3 --version
git clone https://github.com/Tyrant-Bits/ConversationalAI-Group-163-Help-centre-FAQ-assistant-.git
cd ConversationalAI-Group-163-Help-centre-FAQ-assistant-/help-centre-faq-assistant
git checkout assignment-1
python3 -m venv .venv && . .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
pytest -q
python app.py
```

The project needs Python 3.10 or newer. The Streamlit page may not open from the lab, so the console chat is the evidence there. No lab run has been performed yet and no lab result is claimed here.

Screenshots to capture in the lab:

1. The session panel showing the course and Running.
2. `python3 --version`.
3. The clone with `git log -1`.
4. The install finishing.
5. The `pytest` summary line.
6. One scenario in the console chat.

## Known limitations

- A question that names a product the articles do not cover can still be answered from an unrelated article. Of the 24 questions in `data/eval_questions_products.json`, 5 are still answered wrongly; see Limits in `docs/retrieval_eval.md`.
- The 0.10 retrieval threshold was measured on small question sets.
- The ticket store is a file with no locking, so two processes writing at once can lose an update or reuse an id.
- Order ids are checked for format only, and duplicate tickets are not detected.
- The outage toggle is process-wide, not per browser tab.
- Understanding is rule-based and English only, so unusual phrasing gets a request to rephrase.
- The Streamlit page may not open in the lab.
