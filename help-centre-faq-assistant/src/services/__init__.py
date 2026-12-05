"""Services package (Member 3).

Field-level validation (email, category, summary, order id) and the ticket
service (lookup, find-by-email, create) with a ``confirmed`` gate that
prevents accidental ticket creation.

Public API:
    from src.services import TicketService, is_valid_email
"""

from src.services.ticket_service import TicketService, create_ticket
from src.services.validator import (
    is_valid_category,
    is_valid_email,
    is_valid_order_id,
    is_valid_summary,
)

__all__ = [
    "TicketService",
    "create_ticket",
    "is_valid_category",
    "is_valid_email",
    "is_valid_order_id",
    "is_valid_summary",
]
