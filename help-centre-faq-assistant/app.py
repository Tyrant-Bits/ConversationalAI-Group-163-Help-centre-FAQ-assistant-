"""Streamlit and console chat entrypoint for the help-centre assistant."""

from __future__ import annotations

import json
import sys
import uuid

from dotenv import load_dotenv

load_dotenv()

from src.contracts import SHOP_NAME, TurnResult, format_citation
from src.dialogue import handle_message, reset_session
from src.services import set_failure_mode
from src.transcript import log_turn


def run_turn(session_id: str, text: str) -> TurnResult:
    """Run one conversation turn and append it to the transcript log."""
    result = handle_message(session_id, text)
    log_turn(session_id, text, result)
    return result


def format_sources(result: TurnResult) -> list[str]:
    """Format citation lines for display."""
    return [
        f"{format_citation(citation['article_id'], citation['title'])}  score {citation['score']:.2f}"
        for citation in result["citations"]
    ]


def run_cli() -> None:
    """Run the console chat loop."""
    session_id = uuid.uuid4().hex
    last_result: TurnResult | None = None
    print(f"{SHOP_NAME} Help-Centre FAQ Assistant")
    print("Commands: /new starts over, /state shows conversation state, quit exits.")
    print(f"Session: {session_id}")
    while True:
        try:
            user_message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_message:
            continue
        command = user_message.lower()
        if command in {"quit", "exit"}:
            break
        if command == "/new":
            reset_session(session_id)
            session_id = uuid.uuid4().hex
            last_result = None
            print("Started a new session.")
            print(f"Session: {session_id}")
            continue
        if command == "/state":
            if last_result is None:
                print("No conversation yet.")
            else:
                print(json.dumps(last_result["state_snapshot"], indent=2))
            continue
        last_result = run_turn(session_id, user_message)
        print(f"Assistant: {last_result['reply']}")
        for source in format_sources(last_result):
            print(f"  {source}")


def run_streamlit() -> None:
    """Run the Streamlit chat UI."""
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
        response = handle_message("default", message)
        st.session_state.history.append(("assistant", response.get("reply", "")))
        for source in format_sources(response):
            st.info(source)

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
    try:
        from streamlit.runtime import exists
    except ImportError:
        return False
    return exists()


if __name__ == "__main__":
    main()
