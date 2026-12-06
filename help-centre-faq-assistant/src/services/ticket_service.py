"""File-backed mock ticket service."""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.contracts import ENV_TICKETS_PATH, Ticket
from src.services.validator import (
    is_valid_category,
    is_valid_email,
    is_valid_order_id,
    is_valid_summary,
)

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_DIR / "data"
SEED_PATH = DATA_DIR / "mock_tickets.json"
DEFAULT_STORE_PATH = DATA_DIR / "runtime" / "tickets.json"
_TICKET_NUMBER_RE = re.compile(r"^TKT-(\d+)$")


def _copy_tickets(tickets: list[dict[str, Any]]) -> list[Ticket]:
    return [dict(ticket) for ticket in tickets]


class TicketService:
    """Ticket service that rereads its JSON file for every operation."""

    def __init__(self, path: Path | str | None = None) -> None:
        """Remember an optional store path; ticket data itself stays on disk."""
        self.path = Path(path) if path is not None else None

    def _store_path(self) -> Path:
        configured = os.environ.get(ENV_TICKETS_PATH)
        path = self.path if self.path is not None else Path(configured) if configured else DEFAULT_STORE_PATH
        if path.resolve() == SEED_PATH.resolve():
            raise ValueError("The ticket seed file must not be used as the runtime store.")
        return path

    def _write_tickets(self, tickets: list[dict[str, Any]], path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temp_file:
                temp_path = Path(temp_file.name)
                json.dump(tickets, temp_file, indent=2)
                temp_file.write("\n")
                temp_file.flush()
            os.replace(temp_path, path)
        except Exception:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
            raise

    def _read_tickets(self) -> list[Ticket]:
        path = self._store_path()
        if not path.exists():
            with SEED_PATH.open("r", encoding="utf-8") as seed_file:
                seed_tickets = json.load(seed_file)
            self._write_tickets(seed_tickets, path)
            return _copy_tickets(seed_tickets)

        with path.open("r", encoding="utf-8") as store_file:
            tickets = json.load(store_file)
        return _copy_tickets([ticket for ticket in tickets if isinstance(ticket, dict)])

    def reset_store(self) -> None:
        """Replace the runtime store with a fresh copy of the seed file."""
        with SEED_PATH.open("r", encoding="utf-8") as seed_file:
            seed_tickets = json.load(seed_file)
        self._write_tickets(seed_tickets, self._store_path())

    def _next_ticket_id(self, tickets: list[dict[str, Any]]) -> str:
        highest = 1000
        for ticket in tickets:
            if not isinstance(ticket, dict):
                continue
            match = _TICKET_NUMBER_RE.fullmatch(str(ticket.get("ticket_id", "")))
            if match:
                highest = max(highest, int(match.group(1)))
        return f"TKT-{highest + 1:04d}"

    def get_ticket(self, ticket_id: str) -> Ticket | None:
        """Return the ticket with ``ticket_id`` or None when it is absent."""
        wanted = ticket_id.strip().upper()
        for ticket in self._read_tickets():
            if ticket.get("ticket_id") == wanted:
                return ticket
        return None

    def find_tickets_by_email(self, email: str) -> list[Ticket]:
        """Return tickets filed by ``email``, oldest first."""
        wanted = email.strip().lower()
        matches = [
            ticket
            for ticket in self._read_tickets()
            if str(ticket.get("email", "")).strip().lower() == wanted
        ]
        return sorted(matches, key=lambda ticket: (ticket.get("created_at", ""), ticket.get("ticket_id", "")))

    def create_ticket(
        self,
        email: str,
        category: str,
        summary: str,
        order_id: str | None = None,
        confirmed: bool = False,
    ) -> Ticket | dict[str, Any]:
        """Create a ticket after validation and an explicit confirmation."""
        if not is_valid_email(email):
            raise ValueError(f"Invalid email: {email!r}")
        if not is_valid_category(category):
            raise ValueError(f"Invalid category: {category!r}")
        if not is_valid_summary(summary):
            raise ValueError(f"Invalid summary: {summary!r}")
        if order_id is not None and not is_valid_order_id(order_id):
            raise ValueError(f"Invalid order id: {order_id!r}")

        normalised_order_id = order_id.strip().upper() if isinstance(order_id, str) and order_id.strip() else None
        preview = {
            "email": email.strip().lower(),
            "category": category.strip().lower(),
            "summary": summary.strip(),
            "order_id": normalised_order_id,
        }
        if confirmed is not True:
            return {"status": "pending_confirmation", "preview": preview}

        tickets = self._read_tickets()
        ticket: Ticket = {
            "ticket_id": self._next_ticket_id(tickets),
            **preview,
            "status": "open",
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        tickets.append(dict(ticket))
        self._write_tickets(tickets, self._store_path())
        return dict(ticket)


_SHARED_SERVICE = TicketService()


def create_ticket(
    email: str,
    category: str,
    summary: str,
    order_id: str | None = None,
    confirmed: bool = False,
) -> Ticket | dict[str, Any]:
    """Create a ticket through the shared service instance."""
    return _SHARED_SERVICE.create_ticket(
        email=email,
        category=category,
        summary=summary,
        order_id=order_id,
        confirmed=confirmed,
    )


def reset_store() -> None:
    """Restore the shared runtime store from the seed file."""
    _SHARED_SERVICE.reset_store()
