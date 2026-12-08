"""End-to-end negative scenarios N1 to N4 from the work plan.

Same approach as ``test_scenarios.py``: real modules behind ``handle_message``,
one ``action_taken`` per turn compared with the expected one, then the facts
listed for the scenario.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from src.dialogue import handle_message
from src.services import get_ticket, set_failure_mode

pytestmark = pytest.mark.scenario


def actions(results) -> list[str]:
    return [result["action_taken"] for result in results]


def store_text() -> str:
    """The ticket file as it is now, or an empty string if nothing wrote it yet."""
    path = Path(os.environ["TICKETS_PATH"])
    return path.read_text(encoding="utf-8") if path.exists() else ""


def test_n1_invalid_email_is_not_stored(session_id, record) -> None:
    turns = ["I want to raise a ticket", "my email is priya@"]
    expected = ["asked_slot", "asked_slot"]

    results = [handle_message(session_id, turn) for turn in turns]

    record("N1", "An invalid email", turns, expected, actions(results),
           also="The assistant still waits for the email, and the bad value is not kept.")
    assert actions(results) == expected
    snapshot = results[1]["state_snapshot"]
    assert snapshot["awaiting"] == "email"
    assert "email" not in snapshot["slots"]


def test_n2_outage_then_retry(session_id, drive_to_confirm, record) -> None:
    drive_to_confirm(session_id)
    before = store_text()
    expected = ["service_error", "ticket_created"]

    set_failure_mode("unavailable")
    failed = handle_message(session_id, "yes")
    after_failure = store_text()
    set_failure_mode(None)
    retried = handle_message(session_id, "yes")

    record("N2", "The ticket system is down, then back", ["yes", "yes"], expected, actions([failed, retried]),
           setup="Reach the confirmation as in S2. The ticket system is switched off for the first yes and on again for the second.",
           also="The failed turn shows no ticket id and writes nothing. The retry creates the ticket.")
    assert actions([failed, retried]) == expected
    assert "TKT-" not in failed["reply"]
    assert after_failure == before
    ticket_id = retried["state_snapshot"]["outcomes"][-1]["ticket_id"]
    assert get_ticket(ticket_id)["status"] == "success"


def test_n3_unknown_ticket_id(session_id, record) -> None:
    turns = ["What is the status of TKT-9999?"]
    expected = ["ticket_not_found"]

    results = [handle_message(session_id, turn) for turn in turns]

    record("N3", "A ticket id that does not exist", turns, expected, actions(results))
    assert actions(results) == expected


def test_n4_yes_with_nothing_pending(session_id, record) -> None:
    before = store_text()
    turns = ["yes"]
    expected = ["clarified"]

    results = [handle_message(session_id, turn) for turn in turns]

    record("N4", "A yes with nothing to confirm", turns, expected, actions(results),
           also="Nothing is written to the ticket store.")
    assert actions(results) == expected
    assert store_text() == before
