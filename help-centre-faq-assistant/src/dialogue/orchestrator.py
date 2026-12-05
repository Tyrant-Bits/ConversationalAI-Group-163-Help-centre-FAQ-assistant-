"""Dialogue orchestration (Member 2).

The orchestrator coordinates retrieval, conversation state and the ticket
services to turn a user message into an assistant response.
"""

from __future__ import annotations

from typing import Any

from src.dialogue.nlu import IntentExtractor, SlotExtractor
from src.dialogue.state import ConversationState, Intent


class DialogueOrchestrator:
    """Coordinates NLU, retrieval and services for one conversation.

    A single orchestrator is long-lived; state is tracked per ``session_id``
    via a map of :class:`ConversationState`.
    """

    def __init__(
        self,
        intent_extractor: IntentExtractor | None = None,
        slot_extractor: SlotExtractor | None = None,
    ) -> None:
        self.intent_extractor = intent_extractor or IntentExtractor()
        self.slot_extractor = slot_extractor or SlotExtractor()
        self._sessions: dict[str, ConversationState] = {}

    def get_state(self, session_id: str) -> ConversationState:
        """Return (creating if needed) the state for ``session_id``."""
        if session_id not in self._sessions:
            self._sessions[session_id] = ConversationState(session_id=session_id)
        return self._sessions[session_id]

    def handle_message(self, session_id: str, user_message: str) -> dict[str, Any]:
        """Process one user turn and return an assistant response envelope.

        Args:
            session_id: Identifier of the conversation session.
            user_message: The raw user message.

        Returns:
            A response dict, e.g. ``{"reply": str, "intent": Intent,
            "slots": dict, "citations": list, "pending_confirmation": ...}``.

        TODO(Member 2): Implement the main dialogue loop:
          1. update ConversationState.history,
          2. run IntentExtractor + SlotExtractor,
          3. dispatch on intent (faq_query -> retrieval; create_ticket ->
             services with confirmation gate; lookup_ticket -> services),
          4. build the reply with citation metadata and return it.
        """
        state = self.get_state(session_id)
        state.add_message("user", user_message)

        intent: Intent = self.intent_extractor.predict(user_message)
        state.intent = intent
        state.slots = self.slot_extractor.extract(user_message, state.slots)

        # TODO(Member 2): branch on ``intent`` and call retrieval / services.
        reply = "I'm sorry, I couldn't handle that yet (Phase I stub)."
        state.add_message("assistant", reply)

        return {
            "reply": reply,
            "intent": intent,
            "slots": dict(state.slots),
            "citations": [],
            "pending_confirmation": state.pending_confirmation,
        }


# Module-level default orchestrator so callers can ``from src.dialogue
# import handle_message`` without constructing an orchestrator themselves.
_DEFAULT_ORCHESTRATOR = DialogueOrchestrator()


def handle_message(session_id: str, user_message: str) -> dict[str, Any]:
    """Convenience wrapper that delegates to the default orchestrator."""
    return _DEFAULT_ORCHESTRATOR.handle_message(session_id, user_message)
