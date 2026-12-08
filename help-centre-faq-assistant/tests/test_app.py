"""Tests for the console and web chat entrypoints."""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import ModuleType

import pytest
from streamlit.testing.v1 import AppTest

from src.services import find_tickets_by_email, get_ticket


@pytest.fixture
def app_module(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ModuleType:
    """Import the app with deterministic environment settings."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "chat-logs"))
    monkeypatch.setenv("MIN_RETRIEVAL_SCORE", "0.10")
    monkeypatch.setenv("RETRIEVAL_TOP_K", "3")
    import app

    return app


def input_lines(monkeypatch: pytest.MonkeyPatch, lines: list[str]) -> None:
    """Feed input() from a fixed list."""
    values = iter(lines)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(values))


def transcript_lines(log_root: Path) -> list[dict]:
    """Read all JSONL rows below a temporary log root."""
    files = list((log_root / "transcripts").glob("*.jsonl"))
    assert len(files) == 1
    return [json.loads(line) for line in files[0].read_text(encoding="utf-8").splitlines()]


def test_console_faq_prints_answer_source_and_logs(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], app_module: ModuleType, tmp_path: Path) -> None:
    """An FAQ turn prints the answer, its source, and writes one JSONL row."""
    input_lines(monkeypatch, ["How long do I have to return earbuds?", "quit"])

    app_module.run_cli()
    out = capsys.readouterr().out

    assert re.search(r"^Assistant: .+$", out, re.MULTILINE)
    assert re.search(r"^\s+\[Ref: ART-04, Return window\]  score \d+\.\d{2}$", out, re.MULTILINE)
    rows = transcript_lines(tmp_path / "chat-logs")
    assert len(rows) == 1
    assert rows[0]["action_taken"] == "answered"


def test_console_state_before_and_after_turn(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], app_module: ModuleType) -> None:
    """The /state command reports no turn, then the latest snapshot as JSON."""
    input_lines(monkeypatch, ["/state", "How long do I have to return earbuds?", "/state", "quit"])

    app_module.run_cli()
    out = capsys.readouterr().out

    assert "No conversation yet." in out
    assert '"step"' in out
    assert '"turn"' in out


def test_console_new_session_changes_id_and_forgets_result(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], app_module: ModuleType) -> None:
    """The /new command resets the conversation and prints a fresh id."""
    input_lines(monkeypatch, ["/new", "/state", "quit"])

    app_module.run_cli()
    out = capsys.readouterr().out
    ids = re.findall(r"^Session: ([0-9a-f]{32})$", out, re.MULTILINE)

    assert len(ids) == 2
    assert ids[0] != ids[1]
    assert "Started a new session." in out
    assert "No conversation yet." in out


def test_console_eof_ends_cleanly(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], app_module: ModuleType) -> None:
    """EOF exits the loop without an exception."""
    def eof(prompt: str = "") -> str:
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    app_module.run_cli()

    assert "Commands:" in capsys.readouterr().out


def test_run_turn_twice_logs_two_lines(app_module: ModuleType, tmp_path: Path) -> None:
    """Every run_turn call appends one transcript row."""
    question = "How long do I have to return earbuds?"
    app_module.run_turn("console-session", question)
    app_module.run_turn("console-session", question)

    rows = transcript_lines(tmp_path / "chat-logs")
    assert len(rows) == 2
    assert [row["turn"] for row in rows] == [1, 2]


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"
S2_TURNS = ["Do you ship to Nepal?", "Yes please. My email is priya@example.com", "shipping"]


def web_app(app_module: ModuleType) -> AppTest:
    """Start the real app under AppTest with the fixture environment."""
    return AppTest.from_file(str(APP_PATH), default_timeout=30).run()


def send_web_turns(at: AppTest, turns: list[str]) -> None:
    """Send chat input turns to a running AppTest app."""
    for turn in turns:
        at.chat_input[0].set_value(turn).run()


def assistant_messages(at: AppTest) -> list[dict]:
    """Return assistant messages held in session state."""
    return [message for message in at.session_state["messages"] if message["role"] == "assistant"]


def test_web_faq_answer_has_source_and_action(app_module: ModuleType) -> None:
    """An FAQ answer renders its citation, source caption, and action."""
    at = web_app(app_module)

    send_web_turns(at, ["How long do I have to return earbuds?"])

    assert not at.exception
    assert any("[Ref: ART-04" in item.value for message in at.chat_message for item in message.markdown)
    assert any(re.search(r"\[Ref: ART-04, Return window\]  score \d+\.\d{2}", caption.value) for caption in at.caption)
    assert any(caption.value == "action: answered" for caption in at.caption)


def test_web_confirm_yes_creates_ticket_and_closes_card(app_module: ModuleType) -> None:
    """The Yes button confirms the draft and creates TKT-1004."""
    at = web_app(app_module)

    send_web_turns(at, S2_TURNS)

    assert not at.exception
    assert at.button(key="confirm_yes").label == "Yes, create it"
    assert at.button(key="confirm_no").label == "No, cancel"
    main_items = list(at.main.children.items())
    chat_indexes = [index for index, node in main_items if node.type == "chat_message"]
    card_index = next(
        index
        for index, node in main_items
        if any(getattr(child, "key", None) == "confirm_yes" for child in getattr(node, "children", {}).values())
    )
    assert card_index > max(chat_indexes)

    at.button(key="confirm_yes").click().run()

    assert not at.exception
    assert "TKT-1004" in at.session_state["messages"][-1]["content"]
    assert not any(button.key in {"confirm_yes", "confirm_no"} for button in at.button)
    assert get_ticket("TKT-1004")["status"] == "success"


def test_web_confirm_no_cancels_ticket(app_module: ModuleType) -> None:
    """The No button cancels the draft without writing a ticket."""
    at = web_app(app_module)

    send_web_turns(at, S2_TURNS)
    at.button(key="confirm_no").click().run()

    assert not at.exception
    assert assistant_messages(at)[-1]["action"] == "ticket_cancelled"
    result = find_tickets_by_email("priya@example.com")
    assert result["status"] == "error"
    assert result["error_code"] == "not_found"


def test_web_outage_toggle_blocks_then_allows_creation(app_module: ModuleType) -> None:
    """The outage toggle causes a service error and recovery allows retry."""
    at = web_app(app_module)

    send_web_turns(at, S2_TURNS)
    at.toggle(key="outage").set_value(True).run()
    at.button(key="confirm_yes").click().run()

    assert assistant_messages(at)[-1]["action"] == "service_error"
    assert "TKT-" not in assistant_messages(at)[-1]["content"]

    at.toggle(key="outage").set_value(False).run()
    at.button(key="confirm_yes").click().run()

    assert assistant_messages(at)[-1]["action"] == "ticket_created"
    ticket_id = at.session_state["last_result"]["state_snapshot"]["outcomes"][-1]["ticket_id"]
    assert get_ticket(ticket_id)["status"] == "success"


def test_web_new_session_clears_chat_and_changes_id(app_module: ModuleType) -> None:
    """The sidebar New session button resets both state and rendered chat."""
    at = web_app(app_module)
    send_web_turns(at, ["How long do I have to return earbuds?"])
    old_id = at.session_state["session_id"]

    at.button(key="new_session").click().run()

    assert not at.exception
    assert at.session_state["session_id"] != old_id
    assert at.session_state["messages"] == []
    assert len(at.chat_message) == 0


def test_two_web_instances_get_different_session_ids(app_module: ModuleType) -> None:
    """Each Streamlit session receives its own uuid-backed session id."""
    first = web_app(app_module)
    second = web_app(app_module)

    assert first.session_state["session_id"] != second.session_state["session_id"]
