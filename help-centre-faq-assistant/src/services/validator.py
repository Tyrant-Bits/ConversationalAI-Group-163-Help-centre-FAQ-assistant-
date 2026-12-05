"""Field-level validators (Member 3).

Pure, dependency-free validation helpers used by the ticket service and by
the dialogue layer before it attempts to create a ticket.
"""

from __future__ import annotations

import re

# Recognised ticket categories. TODO(Member 3): source this from config /
# the taxonomy rather than a hard-coded list.
VALID_CATEGORIES = {"account", "orders", "billing", "technical", "other"}

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_ORDER_ID_RE = re.compile(r"^ORD-\d+$")

# Reasonable bounds. TODO(Member 3): centralise with other config.
MIN_SUMMARY_LEN = 10
MAX_SUMMARY_LEN = 500


def is_valid_email(value: str | None) -> bool:
    """Return whether ``value`` is a syntactically valid email address.

    TODO(Member 3): Decide whether to validate the domain (DNS/MX) or keep the
    lightweight syntactic check for the scaffold.
    """
    if not value:
        return False
    return bool(_EMAIL_RE.match(value.strip()))


def is_valid_category(value: str | None) -> bool:
    """Return whether ``value`` is a recognised ticket category."""
    return value in VALID_CATEGORIES if value else False


def is_valid_summary(value: str | None) -> bool:
    """Return whether ``value`` is a non-trivial, length-bounded summary."""
    if not value:
        return False
    text = value.strip()
    return MIN_SUMMARY_LEN <= len(text) <= MAX_SUMMARY_LEN


def is_valid_order_id(value: str | None) -> bool:
    """Return whether ``value`` matches the expected order-id format.

    Convention: ``ORD-`` followed by digits (e.g. ``ORD-55672``).
    """
    if not value:
        return False
    return bool(_ORDER_ID_RE.match(value.strip()))
