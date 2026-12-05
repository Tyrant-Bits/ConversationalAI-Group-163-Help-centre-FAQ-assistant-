"""Ticket service (Member 3).

Lookup, search-by-email, and confirmation-gated ticket creation, backed by
``data/mock_tickets.json`` in Phase I.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.services.validator import (
    is_valid_category,
    is_valid_email,
    is_valid_order_id,
    is_valid_summary,
)

DATA_DIR: Path = Path(__file__).resolve().parent.parent.parent / "data"
TICKETS_PATH: Path = DATA_DIR / "mock_tickets.json"

Ticket = dict[str, Any]


def _load_tickets(path: Path | str = TICKETS_PATH) -> list[Ticket]:
    """Load the mock ticket store from JSON."""
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


class TicketService:
    """In-memory ticket service backed by ``data/mock_tickets.json``.

    TODO(Member 3): Swap the in-memory list for a persistent store / API while
    keeping the public methods stable.
    """

    def __init__(self, tickets: list[Ticket] | None = None) -> None:
        self.tickets: list[Ticket] = tickets if tickets is not None else _load_tickets()

    def get_ticket(self, ticket_id: str) -> Ticket | None:
        """Return the ticket with ``ticket_id`` or ``None`` if not found."""
        for ticket in self.tickets:
            if ticket.get("ticket_id") == ticket_id:
                return ticket
        return None

    def find_tickets_by_email(self, email: str) -> list[Ticket]:
        """Return all tickets filed by ``email`` (case-insensitive)."""
        needle = email.strip().lower()
        return [t for t in self.tickets if str(t.get("email", "")).lower() == needle]

    def create_ticket(
        self,
        email: str,
        category: str,
        summary: str,
        order_id: str | None = None,
        confirmed: bool = False,
    ) -> Ticket | dict[str, Any]:
        """Create a ticket, gated by an explicit user confirmation.

        Args:
            email: Contact email (must pass :func:`is_valid_email`).
            category: Ticket category (must pass :func:`is_valid_category`).
            summary: Short problem summary (must pass :func:`is_valid_summary`).
            order_id: Optional order id (validated when provided).
            confirmed: **Safety gate.** When ``False`` the ticket is *not*
                created; instead a confirmation prompt/preview is returned so
                the caller can surface it to the user for acknowledgement.

        Returns:
            When ``confirmed`` is True, the created ticket dict. When False, a
            ``{"status": "pending_confirmation", ...}`` preview dict.

        Raises:
            ValueError: If any field fails validation.

        TODO(Member 3): Persist the ticket, assign a generated id, stamp
        ``created_at``, and hook in audit logging.
        """
        if not is_valid_email(email):
            raise ValueError(f"Invalid email: {email!r}")
        if not is_valid_category(category):
            raise ValueError(f"Invalid category: {category!r}")
        if not is_valid_summary(summary):
            raise ValueError(f"Invalid summary: {summary!r}")
        if order_id is not None and not is_valid_order_id(order_id):
            raise ValueError(f"Invalid order id: {order_id!r}")

        # Confirmation gate: never create until the user confirms.
        if not confirmed:
            return {
                "status": "pending_confirmation",
                "preview": {
                    "email": email,
                    "category": category,
                    "summary": summary,
                    "order_id": order_id,
                },
            }

        # TODO(Member 3): generate a ticket id and append to the store.
        ticket: Ticket = {
            "ticket_id": None,
            "email": email,
            "category": category,
            "summary": summary,
            "order_id": order_id,
            "status": "open",
            "created_at": None,
        }
        self.tickets.append(ticket)
        return ticket


def create_ticket(
    email: str,
    category: str,
    summary: str,
    order_id: str | None = None,
    confirmed: bool = False,
) -> Ticket | dict[str, Any]:
    """Module-level convenience wrapper over :meth:`TicketService.create_ticket`."""
    return TicketService().create_ticket(
        email=email,
        category=category,
        summary=summary,
        order_id=order_id,
        confirmed=confirmed,
    )
