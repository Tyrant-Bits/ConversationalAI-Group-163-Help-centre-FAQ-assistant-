"""Natural-language understanding stubs (Member 2).

Responsibilities:
    * ``IntentExtractor`` -> classify the intent of a user utterance.
    * ``SlotExtractor``   -> extract slots (email, category, summary, order_id).

Both are deterministic stubs in Phase I; a classifier/LLM implementation can
drop in behind the same signatures without touching the orchestrator.
"""

from __future__ import annotations

from typing import Any

from src.dialogue.state import Intent


class IntentExtractor:
    """Classifies the intent of a user utterance.

    TODO(Member 2): Replace the deterministic stub with a classifier or LLM
    call (e.g. a prompt to ``LLM_API_KEY``) while keeping the same interface.
    """

    def __init__(self) -> None:
        pass

    def predict(self, text: str) -> Intent:
        """Return the most likely :class:`Intent` for ``text``.

        TODO(Member 2): Implement intent classification. For now returns a
        placeholder so the pipeline runs end-to-end.
        """
        _ = text
        return "unknown"


class SlotExtractor:
    """Extracts structured slots from a user utterance.

    Slots of interest: ``email``, ``category``, ``summary``, ``order_id``.
    """

    # Recognised slot names.
    SLOTS = ("email", "category", "summary", "order_id")

    def __init__(self) -> None:
        pass

    def extract(self, text: str, known_slots: dict[str, Any] | None = None) -> dict[str, Any]:
        """Extract slots mentioned in ``text``.

        Args:
            text: The user's utterance.
            known_slots: Slots already filled in the session, used to avoid
                overwriting confirmed values.

        Returns:
            A mapping of the newly-extracted slots (only filled ones).

        TODO(Member 2): Implement extraction (regex/NER/LLM) for email,
        category, summary and order_id, and reconcile with ``known_slots``.
        """
        _ = (text, known_slots)
        return {}
