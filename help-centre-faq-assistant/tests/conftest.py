"""Shared pytest fixtures."""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any

import pytest


def _clear_failure_mode() -> None:
    """Reset the service failure override when the services PR is present."""
    try:
        from src.services import set_failure_mode
    except ImportError:
        return
    set_failure_mode(None)


@pytest.fixture(autouse=True)
def isolated_ticket_store(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Give every test an empty ticket store and no settings from the shell."""
    monkeypatch.setenv("TICKETS_PATH", str(tmp_path / "tickets.json"))
    monkeypatch.delenv("SERVICE_FAILURE_MODE", raising=False)
    monkeypatch.delenv("MIN_RETRIEVAL_SCORE", raising=False)
    monkeypatch.delenv("RETRIEVAL_TOP_K", raising=False)
    _clear_failure_mode()
    yield
    _clear_failure_mode()


@pytest.fixture
def session_id() -> str:
    """Return a fresh conversation session id."""
    return uuid.uuid4().hex


@pytest.fixture
def eval_questions() -> list[dict[str, Any]]:
    """Load the labelled retrieval questions when the retrieval PR is present."""
    path = Path(__file__).resolve().parents[1] / "data" / "eval_questions.json"
    return json.loads(path.read_text(encoding="utf-8"))


# What the helper answers when the assistant asks for a ticket detail.
TICKET_ANSWERS = {
    "email": "priya@example.com",
    "summary": "The parcel has not arrived yet",
    "category": "shipping",
}


@pytest.fixture
def drive_to_confirm(eval_questions):
    """Return a function that talks a session up to the ticket confirmation.

    It asks a question the articles cannot answer, accepts the offered ticket,
    then answers whatever the assistant asks for until the draft is ready.
    The function returns the messages it sent and the result of each one.
    """
    from src.dialogue import handle_message

    missing = next(q for q in eval_questions if q["kind"] == "missing")["question"]

    def _drive(session_id: str) -> tuple[list[str], list[dict[str, Any]]]:
        turns = [missing, "Yes please. My email is priya@example.com"]
        results = [handle_message(session_id, turn) for turn in turns]
        for _ in range(6):
            snapshot = results[-1]["state_snapshot"]
            if snapshot["step"] == "confirm":
                return turns, results
            turns.append(TICKET_ANSWERS[snapshot["awaiting"]])
            results.append(handle_message(session_id, turns[-1]))
        raise AssertionError("the conversation did not reach the confirmation step")

    return _drive


@pytest.fixture
def record(request: pytest.FixtureRequest):
    """Return a function that notes one scenario's expected and actual actions.

    It writes only when SCENARIO_REPORT names a file, which is how
    scripts/scenario_report.py builds docs/test_table.md from a test run.
    """

    def _record(scenario: str, shows: str, turns: list[str], expected: list[str],
                actual: list[str], also: str = "", setup: str = "") -> None:
        path = os.environ.get("SCENARIO_REPORT")
        if not path:
            return
        row = {"test": request.node.name, "id": scenario, "shows": shows, "setup": setup,
               "turns": turns, "expected": expected, "actual": actual, "also": also}
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")

    return _record
