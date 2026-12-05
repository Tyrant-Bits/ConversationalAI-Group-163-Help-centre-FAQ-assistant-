"""Help-Centre FAQ Assistant — Group 163.

Task-oriented conversational AI that answers help-centre questions by
retrieving FAQ articles and (when needed) escalating to ticket creation.

Top-level package layout (Phase I scaffold):
    src.retrieval  -> FAQ article indexing & retrieval      (Member 1)
    src.dialogue   -> conversation state, NLU, orchestration (Member 2)
    src.services   -> validation & ticket services          (Member 3)
    app.py         -> Streamlit / CLI chat entrypoint       (Member 4)
    tests/         -> conversational scenario & edge cases  (Member 4)
"""

__version__ = "0.1.0"
