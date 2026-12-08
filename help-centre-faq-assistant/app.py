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

    if "session_id" not in st.session_state:
        st.session_state.session_id = uuid.uuid4().hex
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "last_result" not in st.session_state:
        st.session_state.last_result = None

    def send(text: str) -> None:
        result = run_turn(st.session_state.session_id, text)
        st.session_state.messages.append({"role": "user", "content": text})
        st.session_state.messages.append({
            "role": "assistant",
            "content": result["reply"],
            "citations": result["citations"],
            "action": result["action_taken"],
            "sources": format_sources(result),
        })
        st.session_state.last_result = result

    st.title("Help-Centre FAQ Assistant")
    st.caption(f"{SHOP_NAME} — Group 163")

    outage = st.sidebar.toggle("Simulate ticket-system outage", key="outage")
    set_failure_mode("unavailable" if outage else None)

    if message := st.chat_input("Ask a question or type a ticket request"):
        send(message)

    last_result = st.session_state.last_result
    if last_result is not None and last_result["state_snapshot"]["step"] == "confirm":
        slots = last_result["state_snapshot"]["slots"]
        with st.container(border=True):
            st.write("**Ticket draft**")
            st.write(f"Email: {slots.get('email', '')}")
            st.write(f"Category: {slots.get('category', '')}")
            st.write(f"Summary: {slots.get('summary', '')}")
            if slots.get("order_id"):
                st.write(f"Order id: {slots['order_id']}")
            if st.button("Yes, create it", key="confirm_yes"):
                send("yes")
                st.rerun()
            if st.button("No, cancel", key="confirm_no"):
                send("no")
                st.rerun()

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])
            if message["role"] == "assistant":
                for source in message["sources"]:
                    st.caption(source)
                st.caption(f"action: {message['action']}")

    st.sidebar.caption(f"Session: {st.session_state.session_id}")
    if st.sidebar.button("New session", key="new_session"):
        reset_session(st.session_state.session_id)
        st.session_state.session_id = uuid.uuid4().hex
        st.session_state.messages = []
        st.session_state.last_result = None
        st.rerun()
    with st.sidebar.expander("Conversation state"):
        if st.session_state.last_result is None:
            st.write("No conversation yet.")
        else:
            st.json(st.session_state.last_result["state_snapshot"])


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
