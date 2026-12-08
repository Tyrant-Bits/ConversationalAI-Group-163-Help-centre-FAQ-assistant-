"""End-to-end scenarios S1 to S5 from the work plan.

Every test talks to the assistant through ``handle_message`` with the real
retrieval, rules and ticket service. A test compares the ``action_taken`` of
each turn with the expected one, then checks the facts listed for that
scenario. Reply wording is not compared, apart from the few markers the plan
names.
"""

from __future__ import annotations

import re

import pytest

from src.contracts import TICKET_ID_PATTERN
from src.dialogue import handle_message
from src.services import get_ticket

pytestmark = pytest.mark.scenario


def actions(results) -> list[str]:
    return [result["action_taken"] for result in results]


def test_s1_faq_answer_with_citation(session_id, eval_questions, record) -> None:
    question = next(q for q in eval_questions if q["kind"] == "direct")
    turns = [question["question"]]
    expected = ["answered"]

    results = [handle_message(session_id, turn) for turn in turns]

    record("S1", "FAQ answer with its source", turns, expected, actions(results),
           also="The cited article is the labelled one. The reply carries a [Ref: ...] line.")
    assert actions(results) == expected
    assert results[0]["citations"][0]["article_id"] == question["expected_article_id"]
    assert "[Ref: " in results[0]["reply"]


def test_s2_no_answer_then_ticket(session_id, drive_to_confirm, record) -> None:
    turns, results = drive_to_confirm(session_id)
    turns.append("yes")
    results.append(handle_message(session_id, "yes"))
    # one offer, then a question for each missing detail, then the draft, then the ticket
    asked = len(results) - 3
    expected = ["offered_ticket"] + ["asked_slot"] * asked + ["asked_confirmation", "ticket_created"]

    ticket_id = results[-1]["state_snapshot"]["outcomes"][-1]["ticket_id"]
    record("S2", "No answer, then a ticket over several turns", turns, expected, actions(results),
           also="The id in the reply is the one the service returned, and the ticket is in the store.")
    assert actions(results) == expected
    assert re.fullmatch(TICKET_ID_PATTERN, ticket_id)
    assert ticket_id in results[-1]["reply"]
    assert get_ticket(ticket_id)["status"] == "success"


def test_s3_correction_before_confirmation(session_id, drive_to_confirm, record) -> None:
    drive_to_confirm(session_id)
    turns = ["Actually, change the email to priya.work@example.com", "yes"]
    expected = ["slot_updated", "ticket_created"]

    results = [handle_message(session_id, turn) for turn in turns]

    record("S3", "A correction before the confirmation", turns, expected, actions(results),
           setup="Reach the confirmation as in S2.",
           also="After the correction the draft still waits for a yes. The saved ticket has the new email.")
    assert actions(results) == expected
    after_correction = results[0]["state_snapshot"]
    assert after_correction["step"] == "confirm"
    assert after_correction["pending_confirmation"] is True
    ticket_id = results[1]["state_snapshot"]["outcomes"][-1]["ticket_id"]
    assert get_ticket(ticket_id)["data"]["email"] == "priya.work@example.com"


def test_s4_ticket_lookup_by_id(session_id, record) -> None:
    turns = ["What is the status of ticket TKT-1002?"]
    expected = ["ticket_found"]

    results = [handle_message(session_id, turn) for turn in turns]

    record("S4", "Ticket lookup by id", turns, expected, actions(results),
           also="The reply gives the stored status, resolved.")
    assert actions(results) == expected
    assert "resolved" in results[0]["reply"]


def test_s4b_ambiguous_lookup_by_email(session_id, record) -> None:
    turns = ["Check my tickets, my email is jane.doe@example.com", "TKT-1003"]
    expected = ["asked_disambiguation", "ticket_found"]

    results = [handle_message(session_id, turn) for turn in turns]

    record("S4b", "Two tickets for one email", turns, expected, actions(results),
           also="Both ticket ids are offered as candidates before one is chosen.")
    assert actions(results) == expected
    assert sorted(results[0]["state_snapshot"]["candidates"]) == ["TKT-1001", "TKT-1003"]


def test_s5_out_of_scope(session_id, record) -> None:
    turns = ["What's the weather in Delhi today?"]
    expected = ["out_of_scope"]

    results = [handle_message(session_id, turn) for turn in turns]

    record("S5", "A question outside the help centre", turns, expected, actions(results),
           also="No tool is called and the conversation stays idle.")
    assert actions(results) == expected
    assert results[0]["tool_calls"] == []
    assert results[0]["state_snapshot"]["step"] == "idle"
