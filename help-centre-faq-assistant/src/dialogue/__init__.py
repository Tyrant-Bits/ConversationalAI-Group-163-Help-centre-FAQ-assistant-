"""Dialogue package (Member 2).

Holds conversation state, natural-language understanding (intent + slot
extraction), and the orchestrator that coordinates retrieval, state, and
services to produce a response to a user message.

Public API:
    from src.dialogue import ConversationState, handle_message
"""

from src.dialogue.nlu import IntentExtractor, SlotExtractor, parse
from src.dialogue.orchestrator import DialogueOrchestrator, handle_message, reset_session
from src.dialogue.state import ConversationState

__all__ = [
    "ConversationState",
    "DialogueOrchestrator",
    "IntentExtractor",
    "SlotExtractor",
    "parse",
    "handle_message",
    "reset_session",
]
