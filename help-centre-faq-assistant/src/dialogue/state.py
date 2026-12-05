"""Conversation state model (Member 2).

Defines the Pydantic :class:`ConversationState` that tracks a single
conversation session: message history, the detected intent, extracted slots,
and any pending confirmation awaiting user acknowledgement.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

# Recognised intents for the Phase I task-oriented flow.
# TODO(Member 2): Extend as more intents are added to the dialogue design.
Intent = Literal[
    "faq_query",
    "create_ticket",
    "lookup_ticket",
    "greeting",
    "chit_chat",
    "unknown",
]


class Message(BaseModel):
    """A single turn in the conversation history."""

    role: Literal["user", "assistant", "system"]
    content: str


class ConversationState(BaseModel):
    """Mutable state carried across turns of one conversation session.

    Attributes:
        session_id: Stable identifier for the session.
        history: Rolling list of exchanged messages.
        intent: The intent detected for the most recent user turn.
        slots: Values extracted from the dialogue (e.g. email, category,
            summary, order_id).
        pending_confirmation: A proposed action awaiting user confirmation
            (e.g. a ticket to create). ``None`` when nothing is pending.
        turn: The zero-based turn counter.
    """

    session_id: str
    history: list[Message] = Field(default_factory=list)
    intent: Intent = "unknown"
    slots: dict[str, Any] = Field(default_factory=dict)
    pending_confirmation: dict[str, Any] | None = None
    turn: int = 0

    def add_message(self, role: Literal["user", "assistant", "system"], content: str) -> None:
        """Append a message and advance the turn counter (user turns)."""
        self.history.append(Message(role=role, content=content))
        if role == "user":
            self.turn += 1

    def clear_pending(self) -> None:
        """Clear any pending confirmation."""
        self.pending_confirmation = None
