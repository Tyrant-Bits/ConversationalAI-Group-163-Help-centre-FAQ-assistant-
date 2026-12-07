"""Validators for ticket fields, with user-facing reasons."""

from __future__ import annotations

import re
from typing import Any

from src.contracts import (
    CATEGORIES,
    MAX_SUMMARY_LEN,
    MIN_SUMMARY_LEN,
    ORDER_ID_PATTERN,
    REQUIRED_TICKET_SLOTS,
    SLOT_NAMES,
    TICKET_ID_PATTERN,
)

_EMAIL_LOCAL_RE = re.compile(r"^[A-Za-z0-9_%+-]+(\.[A-Za-z0-9_%+-]+)*$")
_EMAIL_DOMAIN_LABEL_RE = re.compile(r"^[A-Za-z0-9-]+$")
_EMAIL_DOMAIN_END_RE = re.compile(r"^[A-Za-z]{2,}$")
_MAX_EMAIL_LEN = 254


def _clean_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text if text else None


def _is_valid_email_domain(domain: str) -> bool:
    """Return True when every domain label has a plain, valid shape."""
    labels = domain.split(".")
    if len(labels) < 2:
        return False
    for label in labels:
        if not label or not _EMAIL_DOMAIN_LABEL_RE.fullmatch(label):
            return False
        if label.startswith("-") or label.endswith("-"):
            return False
    return bool(_EMAIL_DOMAIN_END_RE.fullmatch(labels[-1]))


def is_valid_email(value: str | None) -> bool:
    """Return True when ``value`` has a pragmatic email-address shape."""
    text = _clean_text(value)
    if text is None or len(text) > _MAX_EMAIL_LEN or text.count("@") != 1:
        return False
    local_part, domain = text.split("@")
    return bool(_EMAIL_LOCAL_RE.fullmatch(local_part)) and _is_valid_email_domain(domain)


def is_valid_category(value: str | None) -> bool:
    """Return True when ``value`` names one of the contract categories."""
    text = _clean_text(value)
    return text is not None and text.lower() in CATEGORIES


def is_valid_summary(value: str | None) -> bool:
    """Return True when ``value`` is a useful, length-bounded summary."""
    text = _clean_text(value)
    return text is not None and MIN_SUMMARY_LEN <= len(text) <= MAX_SUMMARY_LEN


def is_valid_order_id(value: str | None) -> bool:
    """Return True when ``value`` matches the contract order-id pattern."""
    text = _clean_text(value)
    return text is not None and bool(re.fullmatch(ORDER_ID_PATTERN, text.upper()))


def is_valid_ticket_id(value: str | None) -> bool:
    """Return True when ``value`` matches the contract ticket-id pattern."""
    text = _clean_text(value)
    return text is not None and bool(re.fullmatch(TICKET_ID_PATTERN, text.upper()))


def validate_slot(name: str, value: str | None) -> str | None:
    """Return a user-facing problem sentence for a slot, or None when valid."""
    if name not in SLOT_NAMES:
        raise ValueError(f"Unknown slot name: {name!r}")

    validators = {
        "email": is_valid_email,
        "category": is_valid_category,
        "summary": is_valid_summary,
        "order_id": is_valid_order_id,
        "ticket_id": is_valid_ticket_id,
    }
    if validators[name](value):
        return None

    if name == "email":
        return "That email address looks incomplete. It should look like name@example.com."
    if name == "category":
        choices = ", ".join(CATEGORIES)
        return f"Please choose one of: {choices}."
    if name == "summary":
        text = value.strip() if isinstance(value, str) else ""
        if len(text) > MAX_SUMMARY_LEN:
            return f"Please keep the problem description to {MAX_SUMMARY_LEN} characters or fewer."
        return f"Please describe the problem in at least {MIN_SUMMARY_LEN} characters."
    if name == "order_id":
        return "Order ids look like ORD-1024."
    return "Ticket ids look like TKT-1001."


def validate_ticket(payload: dict) -> dict[str, str]:
    """Return all validation problems in a ticket payload as ``field: reason``."""
    if not isinstance(payload, dict):
        payload = {}

    problems: dict[str, str] = {}
    for field in REQUIRED_TICKET_SLOTS:
        reason = validate_slot(field, payload.get(field))
        if reason is not None:
            problems[field] = reason

    order_id = payload.get("order_id")
    not_provided = order_id is None or (isinstance(order_id, str) and not order_id.strip())
    if not not_provided:
        reason = validate_slot("order_id", order_id)
        if reason is not None:
            problems["order_id"] = reason

    return problems
