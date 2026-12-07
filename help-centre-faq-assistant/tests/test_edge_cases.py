"""Negative / edge-case tests (Member 4).

These are interim contract-level checks, marked xfail until the module PRs
merge. They will be replaced by end-to-end tests through ``handle_message`` in
the later release step (Member 4's step 5).
"""

from __future__ import annotations

import pytest

from src.retrieval import retrieve
from src.services import create_ticket, is_valid_email, is_valid_order_id

WAITING = pytest.mark.xfail(strict=False, reason="waiting for module merges")


@WAITING
def test_invalid_email_is_rejected() -> None:
    """An invalid email must fail validation and block ticket creation."""
    assert is_valid_email("not-an-email") is False
    assert is_valid_email("") is False
    result = create_ticket(
        {
            "email": "not-an-email",
            "category": "shipping",
            "summary": "The parcel has not arrived yet.",
        },
        confirmed=True,
    )
    assert result["status"] == "error"
    assert result["error_code"] == "invalid_input"
    assert "email" in result["data"]["fields"]


@WAITING
def test_unconfirmed_ticket_is_not_created() -> None:
    """The confirmation gate must return a preview, never a created ticket."""
    payload = {
        "email": "priya@example.com",
        "category": "shipping",
        "summary": "The parcel has not arrived yet.",
    }
    assert create_ticket(payload)["status"] == "pending_confirmation"
    assert create_ticket(payload, confirmed="yes")["status"] == "pending_confirmation"

    from src.services import find_tickets_by_email

    result = find_tickets_by_email("priya@example.com")
    assert result["status"] == "error"
    assert result["error_code"] == "not_found"


def test_invalid_order_id_is_rejected() -> None:
    """A malformed order id must fail validation."""
    assert is_valid_order_id("55672") is False
    assert is_valid_order_id("ABC-1") is False
    assert is_valid_order_id("ORD-55672") is True


@WAITING
def test_empty_query_returns_no_results() -> None:
    """An empty query should not crash and should yield no confident results."""
    outcome = retrieve("", top_k=3)
    assert outcome["found"] is False
    assert outcome["results"] == []
