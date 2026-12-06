"""Shared names and data shapes for the Help-Centre FAQ Assistant (Group 163).

This file is the contract between the four modules. It holds names and
shapes only, no behaviour. Every module imports from here, so that the same
word means the same thing everywhere.

Change it only when all four members agree, in a pull request of its own.
"""

from __future__ import annotations

from typing import Any, Literal, get_args

try:  # pydantic needs this variant of TypedDict on Python < 3.12
    from typing_extensions import TypedDict
except ImportError:  # pragma: no cover
    from typing import TypedDict

CONTRACT_VERSION = "1.0"

# The made-up shop the assistant works for. Synthetic, not a real company.
SHOP_NAME = "Aurora Store"

# --------------------------------------------------------------------------
# Vocabulary
# --------------------------------------------------------------------------

# What the user wants in one message. Produced by src/dialogue/nlu.py.
Intent = Literal[
    "faq_query",      # a question to answer from the help articles
    "create_ticket",  # wants a support ticket, or reports a problem
    "check_ticket",   # asks about an existing ticket
    "modify_slot",    # corrects a detail given earlier
    "confirm",        # yes
    "cancel",         # no / stop
    "greeting",
    "goodbye",
    "out_of_scope",   # nothing to do with the shop's help centre
    "unknown",
]
INTENTS: tuple[str, ...] = get_args(Intent)

# Details the assistant collects. The same names are used in the state,
# in the NLU output and in ticket payloads.
SLOT_NAMES: tuple[str, ...] = ("email", "category", "summary", "order_id", "ticket_id")
REQUIRED_TICKET_SLOTS: tuple[str, ...] = ("email", "category", "summary")

# One category list for articles and tickets.
ARTICLE_CATEGORIES: tuple[str, ...] = (
    "product", "shipping", "returns", "refunds", "warranty",
)
CATEGORIES: tuple[str, ...] = ARTICLE_CATEGORIES + ("billing", "other")

TICKET_STATUSES: tuple[str, ...] = ("open", "in_progress", "resolved")

# Identifier formats (regular expressions, anchored).
ARTICLE_ID_PATTERN = r"^ART-\d{2}$"   # ART-01 ... ART-15
ORDER_ID_PATTERN = r"^ORD-\d+$"       # ORD-1024
TICKET_ID_PATTERN = r"^TKT-\d{4}$"    # TKT-1004

MIN_SUMMARY_LEN = 10
MAX_SUMMARY_LEN = 500

# Environment variables (all optional; defaults live in the owning module).
ENV_MIN_SCORE = "MIN_RETRIEVAL_SCORE"      # float 0..1, retrieval threshold
ENV_TOP_K = "RETRIEVAL_TOP_K"              # int, default 3
ENV_TICKETS_PATH = "TICKETS_PATH"          # runtime ticket store file
ENV_FAILURE_MODE = "SERVICE_FAILURE_MODE"  # "" or "unavailable"
ENV_LOG_DIR = "LOG_DIR"                    # default "logs"

# --------------------------------------------------------------------------
# Retrieval  (src/retrieval, Member 1)
# --------------------------------------------------------------------------


class RetrievalHit(TypedDict):
    article_id: str
    title: str
    category: str
    section: str
    content: str
    score: float          # 0.0 .. 1.0, higher is better


class RetrievalOutcome(TypedDict):
    found: bool           # True only when the best score >= threshold
    top_score: float      # best score seen, even when found is False
    threshold: float      # the threshold that was applied
    results: list[RetrievalHit]   # best first; EMPTY when found is False


# --------------------------------------------------------------------------
# Understanding  (src/dialogue/nlu.py, Member 2)
# --------------------------------------------------------------------------


class NLUResult(TypedDict):
    intent: Intent
    slots: dict[str, str]   # only what THIS message contained, normalised


# --------------------------------------------------------------------------
# Mock services  (src/services, Member 3)
# --------------------------------------------------------------------------

ServiceStatus = Literal["success", "error", "ambiguous", "pending_confirmation"]
ErrorCode = Literal["invalid_input", "not_found", "service_unavailable"]
FailureMode = Literal["", "unavailable"]


class Ticket(TypedDict):
    ticket_id: str
    email: str
    category: str
    summary: str
    order_id: str | None
    status: str           # one of TICKET_STATUSES
    created_at: str       # ISO 8601 in UTC, e.g. "2026-12-06T09:30:00Z"


class ServiceResult(TypedDict):
    status: ServiceStatus
    data: Any             # see the table in the plan for each call
    error_code: ErrorCode | None
    error_message: str | None   # short, safe to show to the user


# --------------------------------------------------------------------------
# Dialogue  (src/dialogue/state.py and orchestrator.py, Member 2)
# --------------------------------------------------------------------------

Task = Literal["none", "create_ticket", "check_ticket"]
Step = Literal["idle", "offer_ticket", "collect", "confirm", "disambiguate"]

# What the assistant did on this turn. Tests assert on this, never on wording.
Action = Literal[
    "greeted",
    "answered",              # answered from an article, with a citation
    "offered_ticket",        # no article covers it; offered to raise a ticket
    "asked_slot",            # asked for a missing or invalid detail
    "slot_updated",          # applied a correction to an earlier detail
    "asked_confirmation",    # showed the ticket preview, asked yes or no
    "ticket_created",
    "ticket_cancelled",
    "ticket_found",
    "ticket_not_found",
    "asked_disambiguation",  # several tickets match; asked which one
    "service_error",         # a mock service failed; said so honestly
    "out_of_scope",
    "clarified",             # did not understand; asked the user to rephrase
    "closed",                # goodbye with a summary of the conversation
]
ACTIONS: tuple[str, ...] = get_args(Action)


class Citation(TypedDict):
    article_id: str
    title: str
    section: str
    score: float


class ToolCall(TypedDict):
    name: str             # "retrieve", "get_ticket", "find_tickets_by_email",
                          # "create_ticket"
    args: dict[str, Any]
    status: str           # "found" / "not_found" for retrieve,
                          # otherwise the ServiceResult status


class StateSnapshot(TypedDict):
    """Keys every state snapshot must have. It may carry more (e.g. history)."""

    session_id: str
    turn: int
    active_task: Task
    step: Step
    awaiting: str | None            # slot being asked for, when step is collect
    slots: dict[str, str]
    pending_confirmation: bool
    last_intent: Intent
    last_question: str | None
    last_citations: list[Citation]
    candidates: list[str]           # ticket ids, when step is disambiguate
    outcomes: list[dict[str, Any]]  # finished things, for the closing summary


class TurnResult(TypedDict):
    reply: str
    intent: Intent
    action_taken: Action
    citations: list[Citation]
    tool_calls: list[ToolCall]
    state_snapshot: dict[str, Any]   # shaped like StateSnapshot, JSON-safe


def format_citation(article_id: str, title: str) -> str:
    """The one way a source is written in a reply: [Ref: ART-04, Return window]."""
    return f"[Ref: {article_id}, {title}]"
