"""Streamlit / CLI chat entrypoint (Member 4).

Run with either:
    streamlit run app.py         # interactive web UI
    python app.py                # minimal CLI fallback loop

The Streamlit path is used when the module is launched under Streamlit;
otherwise a tiny console loop keeps the scaffold runnable without a browser.
"""

from __future__ import annotations

import os
import sys

from dotenv import load_dotenv

# Load config from a local .env (if present). Safe no-op when absent.
load_dotenv()

from src.dialogue import ConversationState, handle_message
from src.retrieval import retrieve
from src.services import create_ticket

SESSION_ID = "default"


def render_response(response: dict) -> None:
    """Print a single assistant response envelope to the console."""
    print(response.get("reply", ""))
    if response.get("citations"):
        print("Citations:", ", ".join(response["citations"]))


def run_cli() -> None:
    """Run a minimal console chat loop (used when not under Streamlit)."""
    print("Help-Centre FAQ Assistant (CLI stub). Type 'quit' to exit.")
    while True:
        try:
            user_message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if user_message.lower() in {"quit", "exit"}:
            break
        response = handle_message(SESSION_ID, user_message)
        print("Assistant:", end=" ")
        render_response(response)


def run_streamlit() -> None:
    """Run the Streamlit chat UI.

    TODO(Member 4): Build the full UI — chat history rendering, transcript
    saving to ``logs/transcripts/`` (per LOG_DIR), confidence/citation
    display, and the ticket-confirmation confirmation screen.
    """
    try:
        import streamlit as st
    except ImportError:  # pragma: no cover - streamlit is a declared dep
        print("Streamlit is not installed. Falling back to the CLI loop.")
        run_cli()
        return

    st.title("Help-Centre FAQ Assistant")
    st.caption("Group 163 — Phase I scaffold")

    if "history" not in st.session_state:
        st.session_state.history = []

    if message := st.chat_input():
        st.session_state.history.append(("user", message))
        response = handle_message(SESSION_ID, message)
        st.session_state.history.append(("assistant", response.get("reply", "")))
        if response.get("citations"):
            st.info("Citations: " + ", ".join(response["citations"]))

    for role, text in st.session_state.history:
        st.chat_message(role).write(text)


def main() -> None:
    """Dispatch to the Streamlit UI when launched via Streamlit, else CLI."""
    if "streamlit" in sys.modules and _running_under_streamlit():
        run_streamlit()
    else:
        run_cli()


def _running_under_streamlit() -> bool:
    """Best-effort detection of the Streamlit runtime."""
    return os.environ.get("STREAMLIT_RUNNING") == "1" or os.environ.get(
        "ST_RUN_MODE", ""
    ).lower() == "streamlit"


if __name__ == "__main__":
    main()
