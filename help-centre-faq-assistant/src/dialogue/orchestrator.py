"""Rule-based dialogue orchestration for FAQ and ticket conversations."""

from __future__ import annotations

import re
from typing import Any, Callable

from src.contracts import (
    ACTIONS,
    Action,
    Citation,
    Intent,
    NLUResult,
    ServiceResult,
    ToolCall,
    TurnResult,
    format_citation,
)
from src.dialogue.nlu import parse as parse_message
from src.dialogue.state import ConversationState

ParseFunction = Callable[[str, dict[str, str] | None], NLUResult]
RetrieveFunction = Callable[[str], dict[str, Any]]
ValidateFunction = Callable[[str, str | None], str | None]

_SLOT_PROMPTS = {
    "email": "What email address should I use for the ticket?",
    "summary": "Please describe the problem in at least 10 characters.",
    "category": "Which category fits best: product, shipping, returns, refunds, warranty, billing, or other?",
    "order_id": "What is the order id? Order ids look like ORD-1024.",
    "ticket_id": "Please provide a ticket id or email address. Ticket ids look like TKT-1001.",
}
_TICKET_FIELD_ORDER = ("email", "summary", "category")
_QUESTION_WORDS = (
    "how", "what", "when", "where", "why", "which", "who", "can", "could",
    "do", "does", "is", "are", "will",
)


def _looks_like_question(text: str) -> bool:
    """Recognize question-shaped messages misclassified by yes/no or cancel cues."""
    stripped = text.strip().lower()
    words = re.findall(r"[a-z']+", stripped)
    return stripped.endswith("?") or any(word in _QUESTION_WORDS for word in words[:3])


class DialogueOrchestrator:
    """Coordinate parsing, state, FAQ retrieval, and the mock ticket service."""

    def __init__(
        self,
        retrieve_fn: RetrieveFunction | None = None,
        parse_fn: ParseFunction | None = None,
        ticket_service: Any | None = None,
        validate_fn: ValidateFunction | None = None,
    ) -> None:
        # Import defaults here so this module remains usable with test doubles
        # before the retrieval or service modules are available.
        if retrieve_fn is None:
            from src.retrieval import retrieve

            retrieve_fn = retrieve
        if ticket_service is None:
            from src.services.ticket_service import TicketService

            ticket_service = TicketService()
        if validate_fn is None:
            from src.services.validator import validate_slot

            validate_fn = validate_slot

        self.retrieve_fn = retrieve_fn
        self.parse_fn = parse_fn or parse_message
        self.ticket_service = ticket_service
        self.validate_fn = validate_fn
        self._sessions: dict[str, ConversationState] = {}

    def get_state(self, session_id: str) -> ConversationState:
        """Return a session's state, creating it when needed."""
        if session_id not in self._sessions:
            self._sessions[session_id] = ConversationState(session_id=session_id)
        return self._sessions[session_id]

    def reset_session(self, session_id: str) -> None:
        """Forget one session without disturbing other conversations."""
        self._sessions.pop(session_id, None)

    def _result(
        self,
        state: ConversationState,
        intent: Intent,
        action: Action,
        reply: str,
        citations: list[Citation] | None = None,
        tool_calls: list[ToolCall] | None = None,
    ) -> TurnResult:
        if action not in ACTIONS:
            raise ValueError(f"Action {action!r} is not in the shared contract")
        final_citations = citations or []
        state.last_citations = [dict(citation) for citation in final_citations]
        state.add_message("assistant", reply)
        return {
            "reply": reply,
            "intent": intent,
            "action_taken": action,
            "citations": final_citations,
            "tool_calls": tool_calls or [],
            "state_snapshot": state.snapshot(),
        }

    @staticmethod
    def _tool_call(name: str, args: dict[str, Any], status: str) -> ToolCall:
        return {"name": name, "args": args, "status": status}

    def _validate_and_merge(
        self,
        state: ConversationState,
        extracted: dict[str, str],
    ) -> tuple[dict[str, str], list[str]]:
        invalid: dict[str, str] = {}
        changed: list[str] = []
        summary_changed = False
        for name, raw_value in extracted.items():
            reason = self.validate_fn(name, raw_value)
            if reason:
                invalid[name] = reason
                state.slot_errors[name] = reason
                continue
            state.slot_errors.pop(name, None)
            value = raw_value.strip()
            if name == "email":
                value = value.lower()
            elif name in ("order_id", "ticket_id"):
                value = value.upper()
            elif name == "category":
                value = value.lower()
            if state.slots.get(name) != value:
                if name in state.slots:
                    changed.append(name)
                state.slots[name] = value
                if name == "summary":
                    summary_changed = True

        if summary_changed and "summary" in state.slots:
            inferred = self.parse_fn(state.slots["summary"], state.slots).get("slots", {}).get("category")
            if inferred:
                reason = self.validate_fn("category", inferred)
                if not reason:
                    state.slot_errors.pop("category", None)
                    if state.slots.get("category") != inferred:
                        if "category" in state.slots:
                            changed.append("category")
                        state.slots["category"] = inferred

        return invalid, changed

    @staticmethod
    def _clear_task(state: ConversationState) -> None:
        state.active_task = "none"
        state.step = "idle"
        state.awaiting = None
        state.pending_confirmation = False
        state.candidates = []
        state.slot_errors.clear()

    def _ask_for_slot(
        self,
        state: ConversationState,
        intent: Intent,
        slot: str,
        reason: str | None = None,
        tool_calls: list[ToolCall] | None = None,
    ) -> TurnResult:
        state.step = "collect"
        state.awaiting = slot
        if reason:
            state.slot_errors[slot] = reason
        prefix = f"{reason} " if reason else ""
        return self._result(
            state,
            intent,
            "asked_slot",
            f"{prefix}{_SLOT_PROMPTS.get(slot, 'Please provide that detail.')}",
            tool_calls=tool_calls,
        )

    def _next_missing_ticket_slot(self, state: ConversationState) -> str | None:
        for slot in _TICKET_FIELD_ORDER:
            if not state.slots.get(slot):
                return slot
        return None

    def _ticket_payload(self, state: ConversationState) -> dict[str, str | None]:
        return {
            "email": state.slots.get("email", ""),
            "category": state.slots.get("category", ""),
            "summary": state.slots.get("summary", ""),
            "order_id": state.slots.get("order_id"),
        }

    @staticmethod
    def _format_preview(payload: dict[str, Any]) -> str:
        order = f"\nOrder id: {payload['order_id']}" if payload.get("order_id") else ""
        return (
            "Here is the ticket draft:\n"
            f"Email: {payload.get('email', '')}\n"
            f"Category: {payload.get('category', '')}\n"
            f"Summary: {payload.get('summary', '')}{order}\n"
            "Create this ticket? (yes / no)"
        )

    def _preview_ticket(
        self,
        state: ConversationState,
        intent: Intent,
        calls: list[ToolCall],
        changed_during_confirmation: bool = False,
    ) -> TurnResult:
        payload = self._ticket_payload(state)
        result: ServiceResult = self.ticket_service.create_ticket(payload, confirmed=False)
        calls.append(self._tool_call("create_ticket", {"payload": payload, "confirmed": False}, result["status"]))
        if result["status"] == "pending_confirmation":
            state.step = "confirm"
            state.awaiting = None
            state.pending_confirmation = True
            action: Action = "slot_updated" if changed_during_confirmation else "asked_confirmation"
            return self._result(state, intent, action, self._format_preview(result["data"]), tool_calls=calls)

        if result["status"] == "error":
            fields = result.get("data") or {}
            problems = fields.get("fields", {}) if isinstance(fields, dict) else {}
            if problems:
                slot = next(iter(problems))
                return self._ask_for_slot(state, intent, slot, problems[slot], calls)
            state.step = "collect"
            # Nothing is being asked for now, so the next message is not taken as the awaited detail.
            state.awaiting = None
            state.pending_confirmation = False
            return self._result(
                state,
                intent,
                "service_error",
                result.get("error_message") or "The ticket system is unavailable right now. Nothing was changed.",
                tool_calls=calls,
            )

        state.step = "collect"
        return self._result(
            state,
            intent,
            "service_error",
            result.get("error_message") or "I couldn't prepare the ticket draft. Nothing was changed.",
            tool_calls=calls,
        )

    def _create_ticket(
        self,
        state: ConversationState,
        intent: Intent,
        invalid: dict[str, str],
        changed: list[str],
        calls: list[ToolCall],
        was_confirm_step: bool,
    ) -> TurnResult:
        if intent == "cancel":
            email = state.slots.get("email")
            state.slots = {"email": email} if email else {}
            self._clear_task(state)
            return self._result(state, intent, "ticket_cancelled", "I cancelled the ticket draft. No ticket was created.")

        if invalid:
            slot = next(iter(invalid))
            state.pending_confirmation = False
            return self._ask_for_slot(state, intent, slot, invalid[slot])

        if state.slot_errors:
            slot = next(iter(state.slot_errors))
            state.pending_confirmation = False
            return self._ask_for_slot(state, intent, slot, state.slot_errors[slot])

        if was_confirm_step and changed:
            return self._preview_ticket(state, intent, calls, changed_during_confirmation=True)

        if was_confirm_step and state.pending_confirmation and intent == "confirm":
            payload = self._ticket_payload(state)
            result: ServiceResult = self.ticket_service.create_ticket(payload, confirmed=True)
            calls.append(self._tool_call("create_ticket", {"payload": payload, "confirmed": True}, result["status"]))
            if result["status"] == "success":
                ticket = result["data"]
                state.slots["ticket_id"] = ticket["ticket_id"]
                state.outcomes.append({"type": "ticket_created", **dict(ticket)})
                self._clear_task(state)
                return self._result(
                    state,
                    intent,
                    "ticket_created",
                    f"Your ticket {ticket['ticket_id']} was created with status {ticket['status']}. "
                    "You can use that id to check it later.",
                    tool_calls=calls,
                )
            if result["error_code"] == "invalid_input":
                fields = result.get("data") or {}
                problems = fields.get("fields", {}) if isinstance(fields, dict) else {}
                if problems:
                    slot = next(iter(problems))
                    state.pending_confirmation = False
                    return self._ask_for_slot(state, intent, slot, problems[slot], calls)
            # Retain the preview and require another explicit confirmation after
            # an outage or service error.
            state.step = "confirm"
            state.awaiting = None
            state.pending_confirmation = True
            return self._result(
                state,
                intent,
                "service_error",
                result.get("error_message") or "The ticket system is unavailable. No ticket was created; please try again.",
                tool_calls=calls,
            )

        missing = self._next_missing_ticket_slot(state)
        if missing:
            return self._ask_for_slot(state, intent, missing)

        # A yes when no preview is pending can only prepare a draft, never save.
        return self._preview_ticket(state, intent, calls)

    def _lookup_ticket(
        self,
        state: ConversationState,
        intent: Intent,
        ticket_id: str | None,
        email: str | None,
        calls: list[ToolCall],
    ) -> TurnResult:
        state.active_task = "check_ticket"
        state.pending_confirmation = False
        if ticket_id:
            result: ServiceResult = self.ticket_service.get_ticket(ticket_id)
            calls.append(self._tool_call("get_ticket", {"ticket_id": ticket_id}, result["status"]))
        elif email:
            result = self.ticket_service.find_tickets_by_email(email)
            calls.append(self._tool_call("find_tickets_by_email", {"email": email}, result["status"]))
        else:
            state.step = "collect"
            state.awaiting = "ticket_id"
            return self._ask_for_slot(state, intent, "ticket_id")

        if result["status"] == "success":
            ticket = result["data"]
            state.slots["ticket_id"] = ticket["ticket_id"]
            state.outcomes.append({"type": "ticket_found", **dict(ticket)})
            self._clear_task(state)
            return self._result(
                state,
                intent,
                "ticket_found",
                f"Ticket {ticket['ticket_id']} is {ticket['status']} ({ticket['category']}): {ticket['summary']}",
                tool_calls=calls,
            )

        if result["status"] == "ambiguous":
            tickets = result["data"]
            state.candidates = [ticket["ticket_id"] for ticket in tickets]
            state.step = "disambiguate"
            state.awaiting = None
            rows = [
                f"{index}. {ticket['ticket_id']} — {ticket['status']}: {ticket['summary']}"
                for index, ticket in enumerate(tickets, start=1)
            ]
            reply = "I found several tickets for that email:\n" + "\n".join(rows) + "\nWhich one did you mean?"
            return self._result(state, intent, "asked_disambiguation", reply, tool_calls=calls)

        if result["error_code"] == "service_unavailable":
            self._clear_task(state)
            return self._result(
                state,
                intent,
                "service_error",
                result.get("error_message") or "The ticket system is unavailable right now.",
                tool_calls=calls,
            )

        if result["error_code"] == "invalid_input":
            slot = "ticket_id" if ticket_id else "email"
            state.step = "collect"
            state.awaiting = slot
            return self._ask_for_slot(state, intent, slot, result.get("error_message"), calls)

        self._clear_task(state)
        return self._result(
            state,
            intent,
            "ticket_not_found",
            result.get("error_message") or "I couldn't find a matching ticket.",
            tool_calls=calls,
        )

    def _close_reply(self, state: ConversationState) -> str:
        if not state.outcomes:
            return "Goodbye. There are no completed answers or tickets to summarize."
        lines = ["Goodbye. Here is what we completed:"]
        for outcome in state.outcomes:
            kind = outcome.get("type")
            if kind == "faq_answered":
                lines.append(f"Answered: {outcome.get('question', '')} {outcome.get('citation', '')}")
            elif kind == "ticket_created":
                lines.append(f"Created ticket {outcome.get('ticket_id')} ({outcome.get('status')}).")
            elif kind == "ticket_found":
                lines.append(f"Looked up ticket {outcome.get('ticket_id')} ({outcome.get('status')}).")
        return "\n".join(lines)

    @staticmethod
    def _lookup_keys(
        state: ConversationState, extracted: dict[str, str]
    ) -> tuple[str | None, str | None]:
        """Choose lookup keys by message-first, then saved-slot priority."""
        if extracted.get("ticket_id"):
            return extracted["ticket_id"], None
        if extracted.get("email"):
            return None, extracted["email"]
        if state.slots.get("ticket_id"):
            return state.slots["ticket_id"], None
        return None, state.slots.get("email")

    def handle_message(self, session_id: str, user_message: str) -> TurnResult:
        """Process one message and return the shared ``TurnResult`` shape."""
        state = self.get_state(session_id)
        state.add_message("user", user_message)
        parsed = self.parse_fn(user_message, state.slots)
        intent: Intent = parsed["intent"]
        no_ticket_action_pending = state.active_task == "none" and state.step != "offer_ticket"
        if intent in ("confirm", "cancel") and no_ticket_action_pending and _looks_like_question(user_message):
            intent = "faq_query"
        state.last_intent = intent
        extracted = dict(parsed.get("slots", {}))

        if state.active_task == "create_ticket" and state.step == "collect" and state.awaiting == "summary" and "summary" not in extracted and intent not in ("cancel", "goodbye"):
            extracted["summary"] = user_message.strip()

        starts_ticket = intent == "create_ticket" and state.active_task != "create_ticket"
        accepts_offer = state.step == "offer_ticket" and intent == "confirm"
        if starts_ticket or accepts_offer:
            email = state.slots.get("email")
            state.slots = {"email": email} if email else {}
            state.slot_errors.clear()
            if accepts_offer and state.last_question:
                summary_error = self.validate_fn("summary", state.last_question)
                if not summary_error:
                    state.slots["summary"] = state.last_question.strip()
            state.active_task = "create_ticket"
            state.step = "collect"
            state.awaiting = None
            state.pending_confirmation = False

        invalid, changed = self._validate_and_merge(state, extracted)
        calls: list[ToolCall] = []
        was_confirm_step = state.active_task == "create_ticket" and state.step == "confirm"

        if intent == "goodbye":
            reply = self._close_reply(state)
            self._clear_task(state)
            return self._result(state, intent, "closed", reply)

        if intent == "out_of_scope":
            return self._result(
                state,
                intent,
                "out_of_scope",
                "I can help with Aurora Store product, shipping, returns, refunds, warranty, billing, and support tickets.",
            )

        if intent == "greeting" and state.active_task == "none":
            return self._result(
                state,
                intent,
                "greeted",
                "Hello. I can answer Aurora Store questions from the help articles or help create and check a support ticket.",
            )

        if intent == "cancel" and state.active_task == "check_ticket":
            self._clear_task(state)
            return self._result(state, intent, "ticket_cancelled", "Okay, I stopped the ticket lookup.")

        if state.step == "disambiguate" and state.active_task == "check_ticket":
            if invalid:
                slot = next(iter(invalid))
                return self._ask_for_slot(state, intent, slot, invalid[slot])
            selection: str | None = None
            if "ticket_id" in extracted and extracted["ticket_id"] in state.candidates:
                selection = extracted["ticket_id"]
            else:
                number = re.fullmatch(r"\s*(\d{1,2})\s*", user_message)
                if number:
                    index = int(number.group(1)) - 1
                    if 0 <= index < len(state.candidates):
                        selection = state.candidates[index]
            if selection:
                intent = "check_ticket"
                state.last_intent = intent
                return self._lookup_ticket(state, intent, selection, None, calls)
            if "email" in extracted:
                state.candidates = []
                intent = "check_ticket"
                state.last_intent = intent
                return self._lookup_ticket(state, intent, None, state.slots.get("email"), calls)
            if intent == "faq_query":
                state.candidates = []
            else:
                return self._result(state, intent, "asked_disambiguation", "Please reply with a listed ticket id or its number.")

        if state.active_task == "check_ticket" and state.step == "collect":
            if invalid or state.slot_errors:
                errors = invalid or state.slot_errors
                slot = next(iter(errors))
                return self._ask_for_slot(state, intent, slot, errors[slot])
            supplied_ticket_id = extracted.get("ticket_id")
            supplied_email = extracted.get("email")
            if supplied_ticket_id or supplied_email:
                return self._lookup_ticket(state, intent, supplied_ticket_id, supplied_email, calls)
            if intent == "check_ticket":
                return self._lookup_ticket(
                    state, intent, state.slots.get("ticket_id"), state.slots.get("email"), calls
                )

        if state.active_task == "create_ticket":
            if intent == "check_ticket" and (state.slots.get("ticket_id") or state.slots.get("email")):
                ticket_id, email = self._lookup_keys(state, extracted)
                return self._lookup_ticket(state, intent, ticket_id, email, calls)
            return self._create_ticket(state, intent, invalid, changed, calls, was_confirm_step)

        if intent == "cancel":
            if state.step == "offer_ticket":
                self._clear_task(state)
                return self._result(state, intent, "ticket_cancelled", "Okay, I won't start a ticket.")
            return self._result(state, intent, "clarified", "There is no pending ticket to cancel. What would you like help with?")

        if intent == "confirm":
            return self._result(state, intent, "clarified", "There is no pending ticket confirmation. What would you like help with?")

        if intent == "create_ticket":
            state.active_task = "create_ticket"
            state.step = "collect"
            return self._create_ticket(state, intent, invalid, changed, calls, False)

        if intent == "check_ticket":
            if invalid:
                slot = next(iter(invalid))
                state.active_task = "check_ticket"
                state.step = "collect"
                return self._ask_for_slot(state, intent, slot, invalid[slot])
            ticket_id, email = self._lookup_keys(state, extracted)
            return self._lookup_ticket(state, intent, ticket_id, email, calls)

        if intent == "faq_query":
            raw_question = user_message.strip()
            prior_question = state.last_question
            is_follow_up = prior_question and (
                re.match(r"^(?:and|what about|how about)\b", raw_question, re.IGNORECASE)
                or len(raw_question.split()) < 4
            )
            question = f"{prior_question} {raw_question}" if is_follow_up else raw_question
            state.last_question = question
            state.candidates = []
            retrieval = self.retrieve_fn(question)
            status = "found" if retrieval.get("found") and retrieval.get("results") else "not_found"
            calls.append(self._tool_call("retrieve", {"query": question}, status))
            if retrieval.get("found") and retrieval.get("results"):
                article = retrieval["results"][0]
                citation: Citation = {
                    "article_id": article["article_id"],
                    "title": article["title"],
                    "section": article["section"],
                    "score": article["score"],
                }
                citation_text = format_citation(article["article_id"], article["title"])
                state.outcomes.append({
                    "type": "faq_answered",
                    "question": question,
                    "article_id": article["article_id"],
                    "citation": citation_text,
                })
                state.active_task = "none"
                state.step = "idle"
                state.awaiting = None
                return self._result(
                    state,
                    intent,
                    "answered",
                    f"{article['content']}\n{citation_text}",
                    citations=[citation],
                    tool_calls=calls,
                )

            state.active_task = "none"
            state.step = "offer_ticket"
            state.awaiting = None
            return self._result(
                state,
                intent,
                "offered_ticket",
                "I couldn't find an article that answers that. Would you like me to create a support ticket?",
                tool_calls=calls,
            )

        if invalid:
            slot = next(iter(invalid))
            state.active_task = "create_ticket"
            return self._ask_for_slot(state, intent, slot, invalid[slot])

        if state.step == "offer_ticket":
            return self._result(state, intent, "offered_ticket", "Would you like me to create a support ticket?")

        return self._result(state, intent, "clarified", "I didn't understand that. Could you rephrase or ask about an Aurora Store order?")


_DEFAULT_ORCHESTRATOR: DialogueOrchestrator | None = None


def handle_message(session_id: str, user_message: str) -> TurnResult:
    """Process a message through the lazily created default orchestrator."""
    global _DEFAULT_ORCHESTRATOR
    if _DEFAULT_ORCHESTRATOR is None:
        _DEFAULT_ORCHESTRATOR = DialogueOrchestrator()
    return _DEFAULT_ORCHESTRATOR.handle_message(session_id, user_message)


def reset_session(session_id: str) -> None:
    """Reset one session held by the default orchestrator."""
    if _DEFAULT_ORCHESTRATOR is not None:
        _DEFAULT_ORCHESTRATOR.reset_session(session_id)
