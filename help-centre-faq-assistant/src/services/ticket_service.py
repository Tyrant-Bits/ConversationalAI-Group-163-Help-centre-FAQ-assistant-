"""File-backed mock ticket service."""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.contracts import ENV_FAILURE_MODE, ENV_TICKETS_PATH, ServiceResult, Ticket
from src.services.validator import (
    is_valid_email,
    is_valid_ticket_id,
    validate_slot,
    validate_ticket,
)

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_DIR / "data"
SEED_PATH = DATA_DIR / "mock_tickets.json"
DEFAULT_STORE_PATH = DATA_DIR / "runtime" / "tickets.json"
_TICKET_NUMBER_RE = re.compile(r"^TKT-(\d+)$")
_failure_mode_override: str | None = None


def _result(status: str, data: Any, error_code: str | None, error_message: str | None) -> ServiceResult:
    return {
        "status": status,
        "data": data,
        "error_code": error_code,
        "error_message": error_message,
    }


def _copy_tickets(tickets: list[dict[str, Any]]) -> list[Ticket]:
    return [dict(ticket) for ticket in tickets]


def set_failure_mode(mode: str | None) -> None:
    """Force the simulated outage on or off, or None to follow the environment."""
    global _failure_mode_override
    if mode is None:
        _failure_mode_override = None
    elif mode in ("", "unavailable"):
        _failure_mode_override = mode
    else:
        raise ValueError(f"Unknown failure mode: {mode!r}")


def _failure_mode() -> str:
    if _failure_mode_override is not None:
        return _failure_mode_override
    env_mode = os.environ.get(ENV_FAILURE_MODE, "")
    return env_mode if env_mode == "unavailable" else ""


def _service_unavailable() -> ServiceResult:
    return _result(
        "error",
        None,
        "service_unavailable",
        "The ticket system is not responding right now. Nothing was changed.",
    )


class TicketService:
    """Ticket service that rereads its JSON file for every operation."""

    def __init__(self, path: Path | str | None = None) -> None:
        """Remember an optional store path; ticket data itself stays on disk."""
        self.path = Path(path) if path is not None else None

    def _store_path(self) -> Path:
        configured = os.environ.get(ENV_TICKETS_PATH)
        if self.path is not None:
            path = self.path
        elif configured:
            path = Path(configured)
        else:
            path = DEFAULT_STORE_PATH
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
        numbers = []
        for ticket in tickets:
            if not isinstance(ticket, dict):
                continue
            match = _TICKET_NUMBER_RE.fullmatch(str(ticket.get("ticket_id", "")))
            if match:
                numbers.append(int(match.group(1)))
        if not numbers:
            return "TKT-1001"
        return f"TKT-{max(numbers) + 1:04d}"

    def get_ticket(self, ticket_id: str) -> ServiceResult:
        """Look up one ticket by id and return the outcome as a ServiceResult."""
        if _failure_mode() == "unavailable":
            return _service_unavailable()

        normalised_id = ticket_id.strip().upper() if isinstance(ticket_id, str) else ""
        if not is_valid_ticket_id(normalised_id):
            reason = validate_slot("ticket_id", ticket_id)
            return _result("error", None, "invalid_input", reason)

        for ticket in self._read_tickets():
            if ticket.get("ticket_id") == normalised_id:
                return _result("success", dict(ticket), None, None)
        return _result("error", None, "not_found", f"I couldn't find ticket {normalised_id}.")

    def find_tickets_by_email(self, email: str) -> ServiceResult:
        """Find tickets for an email address and return a ServiceResult."""
        if _failure_mode() == "unavailable":
            return _service_unavailable()

        if not is_valid_email(email):
            reason = validate_slot("email", email)
            return _result("error", None, "invalid_input", reason)

        wanted = email.strip().lower()
        matches = [
            ticket
            for ticket in self._read_tickets()
            if str(ticket.get("email", "")).strip().lower() == wanted
        ]
        matches.sort(key=lambda ticket: (ticket.get("created_at", ""), ticket.get("ticket_id", "")))

        if not matches:
            return _result("error", None, "not_found", "I couldn't find any tickets for that email address.")
        if len(matches) == 1:
            return _result("success", dict(matches[0]), None, None)
        return _result("ambiguous", [dict(ticket) for ticket in matches], None, None)

    def create_ticket(self, payload: dict, confirmed: bool = False) -> ServiceResult:
        """Validate a ticket payload, preview it, and save it only when confirmed."""
        if _failure_mode() == "unavailable":
            return _service_unavailable()

        if not isinstance(payload, dict):
            fields = validate_ticket({})
            return _result(
                "error",
                {"fields": fields},
                "invalid_input",
                "Some ticket details are missing or invalid.",
            )

        fields = validate_ticket(payload)
        if fields:
            return _result(
                "error",
                {"fields": fields},
                "invalid_input",
                "Some ticket details are missing or invalid.",
            )

        order_id = payload.get("order_id")
        preview = {
            "email": payload["email"].strip().lower(),
            "category": payload["category"].strip().lower(),
            "summary": payload["summary"].strip(),
            "order_id": order_id.strip().upper() if isinstance(order_id, str) and order_id.strip() else None,
        }
        if confirmed is not True:
            return _result("pending_confirmation", dict(preview), None, None)

        tickets = self._read_tickets()
        ticket: Ticket = {
            "ticket_id": self._next_ticket_id(tickets),
            **preview,
            "status": "open",
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        tickets.append(dict(ticket))
        self._write_tickets(tickets, self._store_path())
        return _result("success", dict(ticket), None, None)


_SHARED_SERVICE = TicketService()


def get_ticket(ticket_id: str) -> ServiceResult:
    """Look up one ticket through the shared service instance."""
    return _SHARED_SERVICE.get_ticket(ticket_id)


def find_tickets_by_email(email: str) -> ServiceResult:
    """Find tickets by email through the shared service instance."""
    return _SHARED_SERVICE.find_tickets_by_email(email)


def create_ticket(payload: dict, confirmed: bool = False) -> ServiceResult:
    """Create a ticket through the shared service instance."""
    return _SHARED_SERVICE.create_ticket(payload, confirmed=confirmed)


def reset_store() -> None:
    """Restore the shared runtime store from the seed file."""
    _SHARED_SERVICE.reset_store()
