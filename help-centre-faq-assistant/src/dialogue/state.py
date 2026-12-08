"""Per-session dialogue state for the Phase I assistant."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from src.contracts import Intent, Step, Task


class Message(BaseModel):
    """A message recorded in one conversation."""

    role: Literal["user", "assistant", "system"]
    content: str


class ConversationState(BaseModel):
    """Conversation progress and the details collected so far."""

    session_id: str
    history: list[Message] = Field(default_factory=list)
    turn: int = 0
    active_task: Task = "none"
    step: Step = "idle"
    awaiting: str | None = None
    slots: dict[str, str] = Field(default_factory=dict)
    slot_errors: dict[str, str] = Field(default_factory=dict)
    pending_confirmation: bool = False
    last_intent: Intent = "unknown"
    last_question: str | None = None
    last_citations: list[dict[str, Any]] = Field(default_factory=list)
    candidates: list[str] = Field(default_factory=list)
    outcomes: list[dict[str, Any]] = Field(default_factory=list)

    def add_message(self, role: Literal["user", "assistant", "system"], content: str) -> None:
        """Append a message and count each user message as one turn."""
        self.history.append(Message(role=role, content=content))
        if role == "user":
            self.turn += 1

    def clear_pending(self) -> None:
        """Clear the confirmation gate."""
        self.pending_confirmation = False

    def snapshot(self) -> dict[str, Any]:
        """Return a JSON-safe snapshot containing the contract state fields."""
        return self.model_dump(mode="json")
