"""Validation helpers and the file-backed mock ticket service."""

from src.services.ticket_service import (
    TicketService,
    create_ticket,
    find_tickets_by_email,
    get_ticket,
    reset_store,
    set_failure_mode,
)
from src.services.validator import (
    is_valid_category,
    is_valid_email,
    is_valid_order_id,
    is_valid_summary,
    is_valid_ticket_id,
    validate_slot,
    validate_ticket,
)

__all__ = [
    "TicketService",
    "create_ticket",
    "find_tickets_by_email",
    "get_ticket",
    "is_valid_category",
    "is_valid_email",
    "is_valid_order_id",
    "is_valid_summary",
    "is_valid_ticket_id",
    "reset_store",
    "set_failure_mode",
    "validate_slot",
    "validate_ticket",
]
