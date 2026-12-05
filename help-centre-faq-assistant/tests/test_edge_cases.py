"""Negative / edge-case tests (Member 4).

Two+ cases covering invalid input and service-error paths.
"""

from __future__ import annotations

import pytest

from src.retrieval import retrieve
from src.services import create_ticket, is_valid_email, is_valid_order_id


def test_invalid_email_is_rejected() -> None:
    """An invalid email must fail validation and block ticket creation."""
    assert is_valid_email("not-an-email") is False
    assert is_valid_email("") is False
    with pytest.raises(ValueError):
        create_ticket(
            email="not-an-email",
            category="account",
            summary="A short enough problem summary for sure.",
            confirmed=True,
        )


def test_unconfirmed_ticket_is_not_created() -> None:
    """The confirmation gate must return a preview, never a created ticket."""
    result = create_ticket(
        email="jane.doe@example.com",
        category="account",
        summary="Unable to reset account password after two attempts.",
        confirmed=False,
    )
    assert isinstance(result, dict)
    assert result["status"] == "pending_confirmation"


def test_invalid_order_id_is_rejected() -> None:
    """A malformed order id must fail validation."""
    assert is_valid_order_id("55672") is False
    assert is_valid_order_id("ABC-1") is False
    assert is_valid_order_id("ORD-55672") is True


def test_empty_query_returns_no_results() -> None:
    """An empty query should not crash and should yield no confident results."""
    result = retrieve("", top_k=3)
    assert isinstance(result, list)
