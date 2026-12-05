"""Core conversational scenarios (Member 4).

Five end-to-end scenarios that exercise the intended Phase I behaviour. These
are intentionally written as pytest stubs (``TODO`` + ``pytest.skip`` /
``xfail``-style markers) so the suite *collects and passes* while the
business logic is still stubbed.
"""

from __future__ import annotations

import pytest

from src.dialogue import handle_message
from src.retrieval import retrieve
from src.services import create_ticket

SESSION = "scen-session"


@pytest.mark.scenario
def test_scenario_1_faq_password_reset() -> None:
    """User asks how to reset their password -> a confident FAQ match."""
    # TODO(Member 4): assert retrieve() surfaces the account FAQ above
    # MIN_RETRIEVAL_SCORE and that handle_message returns a citation.
    result = retrieve("how do I reset my password", top_k=1)
    assert isinstance(result, list)
    pytest.skip("Pending Member 1 retrieval implementation.")


@pytest.mark.scenario
def test_scenario_2_order_delivery_query() -> None:
    """User asks about delivery time -> order/shipping FAQ match."""
    # TODO(Member 4): assert the delivery FAQ is retrieved with a citation.
    result = retrieve("how long does delivery take", top_k=1)
    assert isinstance(result, list)
    pytest.skip("Pending Member 1 retrieval implementation.")


@pytest.mark.scenario
def test_scenario_3_ticket_creation_confirmed() -> None:
    """User confirms a ticket -> create_ticket(confirmed=True) creates it."""
    # TODO(Member 4): assert a ticket dict with an id is returned.
    preview = create_ticket(
        email="jane.doe@example.com",
        category="account",
        summary="Unable to reset account password after two attempts.",
        confirmed=False,
    )
    assert preview["status"] == "pending_confirmation"
    pytest.skip("Pending Member 3 confirmed-creation implementation.")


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
