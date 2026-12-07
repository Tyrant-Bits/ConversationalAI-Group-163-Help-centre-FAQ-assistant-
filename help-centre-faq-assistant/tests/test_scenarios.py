"""Core conversational scenarios (Member 4).

These are interim contract-level checks, marked xfail until the module PRs
merge. They will be replaced by end-to-end tests through ``handle_message`` in
the later release step (Member 4's step 5).
"""

from __future__ import annotations

import re

import pytest

from src.contracts import TICKET_ID_PATTERN
from src.dialogue import handle_message
from src.retrieval import retrieve
from src.services import create_ticket

SESSION = "scen-session"

WAITING = pytest.mark.xfail(strict=False, reason="waiting for module merges")


@WAITING
@pytest.mark.scenario
def test_scenario_1_faq_answer_has_source(eval_questions) -> None:
    """A direct FAQ question retrieves its expected source article."""
    question = next(q for q in eval_questions if q["kind"] == "direct")
    outcome = retrieve(question["question"])
    assert outcome["found"] is True
    assert outcome["results"][0]["article_id"] == question["expected_article_id"]


@WAITING
@pytest.mark.scenario
def test_scenario_2_unanswerable_question_is_not_found(eval_questions) -> None:
    """Questions outside the knowledge base produce no confident result."""
    for question in eval_questions:
        if question["kind"] in ("missing", "out_of_domain"):
            outcome = retrieve(question["question"])
            assert outcome["found"] is False
            assert outcome["results"] == []


@WAITING
@pytest.mark.scenario
def test_scenario_3_ticket_creation_confirmed() -> None:
    """A confirmed ticket is created and can be retrieved by id."""
    payload = {
        "email": "priya@example.com",
        "category": "shipping",
        "summary": "The parcel has not arrived yet.",
    }
    assert create_ticket(payload)["status"] == "pending_confirmation"
    created = create_ticket(payload, confirmed=True)
    assert created["status"] == "success"
    ticket_id = created["data"]["ticket_id"]
    assert re.fullmatch(TICKET_ID_PATTERN, ticket_id)

    from src.services import get_ticket

    found = get_ticket(ticket_id)
    assert found["status"] == "success"
    assert found["data"]["email"] == "priya@example.com"


@pytest.mark.scenario
def test_scenario_4_lookup_tickets_by_email() -> None:
    """User asks to find their tickets by email -> matching list returned."""
    from src.services import TicketService

    service = TicketService()
    found = service.find_tickets_by_email("jane.doe@example.com")
    assert len(found) >= 1
    pytest.skip("Pending Member 3 lookup assertions.")


@pytest.mark.scenario
def test_scenario_5_full_dialogue_turn() -> None:
    """A full orchestrator turn returns a well-formed response envelope."""
    response = handle_message(SESSION, "I need help with my order delivery.")
    assert "reply" in response
    assert "intent" in response
    assert "citations" in response
    pytest.skip("Pending Member 2 orchestrator dispatch.")
