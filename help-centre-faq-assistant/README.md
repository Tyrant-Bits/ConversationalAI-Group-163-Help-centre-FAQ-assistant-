# Help-Centre FAQ Assistant

A task-oriented conversational AI assistant for a help centre. It answers
FAQ questions by retrieving from a knowledge base and, when a question cannot
be answered confidently, escalates to **ticket creation**. This is the
**Phase I scaffold**: a clean, modular, type-hinted boilerplate with stubs
(`TODO` markers) — the full business logic is implemented incrementally by the
team.

> Status: **Phase I scaffold** — signatures, docstrings, and data are in place;
> business logic is stubbed behind stable interfaces.

---

## Requirements

- Python **3.10+**
- A virtual environment (recommended)

## Setup

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate

# 2. Install dependencies
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 3. Configure environment (optional — the scaffold runs with safe defaults)
cp .env.example .env                # then edit .env with real values
```

Heavy ML dependencies (`sentence-transformers`, `faiss-cpu`) are optional in
Phase I: they are imported lazily and the scaffold falls back to a lightweight
`scikit-learn` / naive implementation, so it imports cleanly without them.

## Running

```bash
# Web UI (Streamlit)
streamlit run app.py

# Minimal CLI fallback loop
python app.py
```

## Testing

```bash
# From the project root
pytest

# With verbose output and coverage
pytest -v
```

The suite currently **collects and passes** — scenario tests are written as
stubs (they `pytest.skip` until the owning module is implemented).

---

## Project structure & 4-member module map

Each member owns a distinct area of the codebase to minimise merge conflicts.

| Member | Area | Files | Responsibility |
| ------ | ---- | ----- | -------------- |
| **1** | `src/retrieval/` | `indexer.py`, `retriever.py` | Load `data/help_articles.json`, build the search index, and `retrieve(query, top_k)` with a confidence threshold + citation metadata. |
| **2** | `src/dialogue/` | `state.py`, `nlu.py`, `orchestrator.py` | Conversation state (`ConversationState`), intent classification & slot extraction, and the orchestrator (`handle_message`) that coordinates retrieval, state, and services. |
| **3** | `src/services/` | `validator.py`, `ticket_service.py` | Field-level validation (email, category, summary, order id) and ticket lookup / create with a `confirmed` gate. |
| **4** | `app.py`, `tests/`, `logs/` | `app.py`, `tests/*`, `logs/transcripts/` | Streamlit/CLI chat entrypoint, the pytest scenario & edge-case suite, and transcript storage. |

```
help-centre-faq-assistant/
├── README.md                     # this file
├── requirements.txt              # pinned core dependencies
├── .env.example                  # placeholder configuration
├── .gitignore
├── app.py                        # [Member 4] chat entrypoint
├── data/
│   ├── help_articles.json        # [Member 1] sample FAQ articles
│   └── mock_tickets.json         # [Member 3] sample tickets
├── logs/
│   └── transcripts/.gitkeep      # [Member 4] transcript storage
├── src/
│   ├── __init__.py
│   ├── retrieval/                # [Member 1]
│   │   ├── __init__.py
│   │   ├── indexer.py
│   │   └── retriever.py
│   ├── dialogue/                 # [Member 2]
│   │   ├── __init__.py
│   │   ├── state.py
│   │   ├── nlu.py
│   │   └── orchestrator.py
│   └── services/                 # [Member 3]
│       ├── __init__.py
│       ├── validator.py
│       └── ticket_service.py
└── tests/                        # [Member 4]
    ├── __init__.py
    ├── test_scenarios.py
    └── test_edge_cases.py
```

## Configuration

Copy `.env.example` to `.env` and adjust. Key variables:

| Variable | Default | Description |
| -------- | ------- | ----------- |
| `LLM_API_KEY` | *(empty)* | LLM API key; empty runs in deterministic stub mode. |
| `LLM_MODEL` | `gpt-4o-mini` | Model identifier for the dialogue LLM. |
| `MIN_RETRIEVAL_SCORE` | `0.10` | Minimum similarity score for a result to surface. |
| `RETRIEVAL_TOP_K` | `3` | Candidate count returned before ranking. |
| `MAX_HISTORY_TURNS` | `10` | Rolling conversation history length. |
| `LOG_DIR` | `logs` | Transcript output directory. |

## Notes for contributors

- Keep changes inside your module's files to avoid conflicts.
- Do **not** commit `.env` (it is git-ignored) — only `.env.example` is tracked.
- Every stub is marked with a `TODO(<Member>)` comment describing what to implement.
