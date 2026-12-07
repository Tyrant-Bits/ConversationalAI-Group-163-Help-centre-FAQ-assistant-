"""Deterministic intent and slot extraction for one user message."""

from __future__ import annotations

import re
from typing import Any

from src.contracts import CATEGORIES, Intent, NLUResult

_EMAIL_RE = re.compile(r"\S*@\S*")
_ORDER_RE = re.compile(r"\bORD-?(\d+)\b", re.IGNORECASE)
_TICKET_RE = re.compile(r"\bTKT-?(\d+)\b", re.IGNORECASE)
_TICKET_WORD_RE = re.compile(r"\b(?:ticket|case|complaint|request)s?\b", re.IGNORECASE)
_STATUS_WORD_RE = re.compile(r"\b(?:status|track|check|progress|update)\b", re.IGNORECASE)
_CORRECTION_RE = re.compile(r"\b(?:actually|change|update|correct|instead|sorry)\b|\bi meant\b", re.IGNORECASE)
_NO_WORD_RE = re.compile(r"^\s*no\b", re.IGNORECASE)
_YES_RE = re.compile(r"^\s*(?:yes|yeah|yep|ok|okay|sure|go ahead|please do|confirm)\b", re.IGNORECASE)
_CANCEL_RE = re.compile(r"\b(?:cancel|never mind|stop|forget it)\b", re.IGNORECASE)
_GOODBYE_RE = re.compile(r"\b(?:bye|goodbye|that(?:'| i)s all|nothing else)\b", re.IGNORECASE)
_QUESTION_START_RE = re.compile(
    r"^\s*(?:how|what|when|where|why|which|who|can|could|do|does|is|are|will)\b",
    re.IGNORECASE,
)
_OUT_OF_SCOPE_RE = re.compile(
    r"\b(?:weather|joke|news|flight|hotel|cricket score|stock price|recipe|movie|politics|"
    r"medical advice|legal advice)\b",
    re.IGNORECASE,
)
_PROBLEM_RE = re.compile(
    r"\b(?:damaged|broken|faulty|defective|not working|missing|wrong item|late|"
    r"never arrived|overcharged|charged twice)\b",
    re.IGNORECASE,
)

_CATEGORY_KEYWORDS: tuple[tuple[str, str], ...] = (
    ("late delivery", "shipping"),
    ("money back", "refunds"),
    ("send back", "returns"),
    ("parcel", "shipping"),
    ("courier", "shipping"),
    ("charged", "billing"),
    ("invoice", "billing"),
    ("payment", "billing"),
    ("exchange", "returns"),
    ("repair", "warranty"),
    ("faulty", "warranty"),
)


def _extract_category(text: str) -> str | None:
    lowered = text.lower()
    for category in CATEGORIES:
        # A category typed by itself is an answer to the category prompt.
        # Mentioning a product or policy category in an FAQ is not a slot.
        if lowered.strip(" \t\r\n.,!?;:") == category:
            return category
        if re.search(rf"\bcategory\s*(?:is\s+|:\s*){re.escape(category)}\b", lowered):
            return category
    for keyword, category in _CATEGORY_KEYWORDS:
        if re.search(rf"\b{re.escape(keyword)}\b", lowered):
            return category
    return None


def _extract_summary(text: str) -> str | None:
    """Return the problem clause without contact details or leading filler."""
    problem = _PROBLEM_RE.search(text)
    if not problem:
        return None

    start = max(text.rfind(mark, 0, problem.start()) for mark in (".", "!", "?", ";")) + 1
    clause = text[start:]
    # A conjunction often separates an email/contact clause from the problem.
    conjunction = list(re.finditer(r"\b(?:and|but)\b", clause[: problem.start() - start], re.IGNORECASE))
    if conjunction:
        clause = clause[conjunction[-1].end():]
    clause = _EMAIL_RE.sub("", clause)
    clause = _ORDER_RE.sub("", clause)
    clause = re.sub(r"\border\s*#?\s*", " ", clause, flags=re.IGNORECASE)
    clause = re.sub(r"\b(?:my email is|email is|my email)\b", "", clause, flags=re.IGNORECASE)
    clause = re.sub(r"\b(?:and|but)\b", " ", clause, flags=re.IGNORECASE)
    clause = re.sub(r"\s+", " ", clause).strip(" \t\r\n,;:.!?-#")
    return clause or None


def _extract_slots(text: str) -> dict[str, str]:
    slots: dict[str, str] = {}

    email_match = _EMAIL_RE.search(text)
    if email_match:
        email = email_match.group(0).strip("<>()[]{}.,;:!?\"'").lower()
        if email:
            slots["email"] = email

    order_match = _ORDER_RE.search(text)
    if order_match:
        slots["order_id"] = f"ORD-{order_match.group(1)}"

    ticket_match = _TICKET_RE.search(text)
    if ticket_match:
        slots["ticket_id"] = f"TKT-{ticket_match.group(1)}"

    category = _extract_category(text)
    if category:
        slots["category"] = category

    summary = _extract_summary(text)
    if summary:
        slots["summary"] = summary

    return slots


def _is_short(text: str, max_words: int) -> bool:
    return len(text.split()) <= max_words


def _intent(text: str, slots: dict[str, str]) -> Intent:
    stripped = text.strip()
    lowered = stripped.lower()

    # Order matters: for example, a ticket-id question must remain a lookup,
    # even if the message also contains a correction cue.
    if _is_short(stripped, 5) and _GOODBYE_RE.search(stripped):
        return "goodbye"

    correction_cue = bool(_CORRECTION_RE.search(stripped)) or bool(
        _NO_WORD_RE.match(stripped) and ("email" in lowered or "order" in lowered or "category" in lowered)
    )
    if correction_cue and any(name in slots for name in ("email", "order_id", "category")):
        return "modify_slot"

    if _YES_RE.match(stripped):
        return "confirm"

    if _NO_WORD_RE.match(stripped) or _CANCEL_RE.search(stripped):
        return "cancel"

    if "ticket_id" in slots or (_STATUS_WORD_RE.search(stripped) and _TICKET_WORD_RE.search(stripped)):
        return "check_ticket"

    request_action = re.search(r"\b(?:create|raise|open|file|log|submit)\b", stripped, re.IGNORECASE)
    human_request = re.search(r"\b(?:talk to a human|speak to an agent|escalate)\b", stripped, re.IGNORECASE)
    if (request_action and _TICKET_WORD_RE.search(stripped)) or human_request:
        return "create_ticket"

    if _OUT_OF_SCOPE_RE.search(stripped):
        return "out_of_scope"

    if stripped.endswith("?") or _QUESTION_START_RE.match(stripped):
        return "faq_query"

    if _PROBLEM_RE.search(stripped):
        return "create_ticket"

    if _is_short(stripped, 3) and re.search(r"\b(?:hi|hello|hey|good morning)\b", stripped, re.IGNORECASE):
        return "greeting"

    return "unknown"


def parse(text: str, known_slots: dict[str, Any] | None = None) -> NLUResult:
    """Parse one message; ``known_slots`` is accepted for API compatibility.

    The parser does not read conversation state, validate values, or return
    slots that were not present in this message.
    """
    _ = known_slots
    message = text if isinstance(text, str) else ""
    slots = _extract_slots(message)
    return {"intent": _intent(message, slots), "slots": slots}


class IntentExtractor:
    """Compatibility wrapper for callers that only need an intent."""

    def predict(self, text: str) -> Intent:
        return parse(text)["intent"]


class SlotExtractor:
    """Compatibility wrapper for callers that only need extracted slots."""

    SLOTS = ("email", "category", "summary", "order_id", "ticket_id")

    def extract(self, text: str, known_slots: dict[str, Any] | None = None) -> dict[str, str]:
        return parse(text, known_slots)["slots"]
