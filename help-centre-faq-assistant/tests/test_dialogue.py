"""Member 2 orchestrator tests based on the Phase I conversation scenarios."""

from __future__ import annotations

from copy import deepcopy
from pprint import pformat
from typing import Any

import pytest

from src.dialogue.orchestrator import DialogueOrchestrator
from src.services.validator import validate_slot


@pytest.fixture(autouse=True)
def print_dialogue_input_output(monkeypatch: pytest.MonkeyPatch) -> None:
    original = DialogueOrchestrator.handle_message

    def show_turn(self: DialogueOrchestrator, session_id: str, user_message: str):
        print(f"\nINPUT [{session_id}]: {user_message}")
        result = original(self, session_id, user_message)
        print(f"OUTPUT: {pformat(result, sort_dicts=True)}")
        return result

    monkeypatch.setattr(DialogueOrchestrator, "handle_message", show_turn)


def service_result(status: str, data: Any = None, error_code: str | None = None, error_message: str | None = None):
    return {
        "status": status,
        "data": data,
        "error_code": error_code,
        "error_message": error_message,
    }


def make_ticket(ticket_id: str, email: str = "jane.doe@example.com") -> dict[str, Any]:
    return {
        "ticket_id": ticket_id,
        "email": email,
        "category": "shipping",
        "summary": "The parcel has not arrived yet.",
        "order_id": None,
        "status": "open",
        "created_at": "2026-12-06T09:30:00Z",
    }


class FakeTicketService:
    """Scriptable service fake that records writes and lookup calls."""

    def __init__(self) -> None:
        self.create_calls: list[tuple[dict[str, Any], bool]] = []
        self.get_calls: list[str] = []
        self.email_calls: list[str] = []
        self.fail_next_confirmed_create = False
        self.tickets = {
            "TKT-1002": make_ticket("TKT-1002"),
            "TKT-1003": make_ticket("TKT-1003"),
        }

    def create_ticket(self, payload: dict[str, Any], confirmed: bool = False):
        copied_payload = deepcopy(payload)
        self.create_calls.append((copied_payload, confirmed))
        if not confirmed:
            return service_result("pending_confirmation", copied_payload)
        if self.fail_next_confirmed_create:
            self.fail_next_confirmed_create = False
            return service_result(
                "error",
                error_code="service_unavailable",
                error_message="The ticket system is not responding right now. Nothing was changed.",
            )
        ticket = {
            "ticket_id": "TKT-9001",
            **copied_payload,
            "status": "open",
            "created_at": "2026-12-07T09:30:00Z",
        }
        self.tickets[ticket["ticket_id"]] = ticket
        return service_result("success", ticket)

    def get_ticket(self, ticket_id: str):
        self.get_calls.append(ticket_id)
        if ticket_id not in self.tickets:
            return service_result("error", error_code="not_found", error_message=f"I couldn't find ticket {ticket_id}.")
        return service_result("success", deepcopy(self.tickets[ticket_id]))

    def find_tickets_by_email(self, email: str):
        self.email_calls.append(email)
        if email.lower() == "jane.doe@example.com":
            return service_result("ambiguous", [deepcopy(self.tickets["TKT-1002"]), deepcopy(self.tickets["TKT-1003"])])
        matches = [ticket for ticket in self.tickets.values() if ticket["email"].lower() == email.lower()]
        if len(matches) == 1:
            return service_result("success", deepcopy(matches[0]))
        return service_result("error", error_code="not_found", error_message="I couldn't find any tickets for that email address.")


def make_orchestrator(found: bool = False, service: FakeTicketService | None = None) -> tuple[DialogueOrchestrator, FakeTicketService, list[str]]:
    ticket_service = service or FakeTicketService()
    retrieved_queries: list[str] = []

    def retrieve(query: str):
        retrieved_queries.append(query)
        if found:
            return {
                "found": True,
                "top_score": 0.84,
                "threshold": 0.10,
                "results": [
                    {
                        "article_id": "ART-04",
                        "title": "Return window",
                        "category": "returns",
                        "section": "Eligibility",
                        "content": "You can return eligible items within 30 days of delivery.",
                        "score": 0.84,
                    }
                ],
            }
        return {"found": False, "top_score": 0.01, "threshold": 0.10, "results": []}

    return DialogueOrchestrator(retrieve, ticket_service=ticket_service, validate_fn=validate_slot), ticket_service, retrieved_queries


def test_s1_confident_faq_answer_returns_article_unchanged_with_citation() -> None:
    assistant, _, queries = make_orchestrator(found=True)

    result = assistant.handle_message("s1", "How long do I have to return a product?")

    assert result["action_taken"] == "answered"
    assert result["reply"] == "You can return eligible items within 30 days of delivery.\n[Ref: ART-04, Return window]"
    assert result["citations"] == [
        {"article_id": "ART-04", "title": "Return window", "section": "Eligibility", "score": 0.84}
    ]
    assert result["tool_calls"][0]["name"] == "retrieve"
    assert queries == ["How long do I have to return a product?"]


def test_s2_unanswered_faq_offers_ticket_then_collects_confirms_and_reports_id() -> None:
    assistant, service, _ = make_orchestrator()

    actions = [assistant.handle_message("s2", "Do you ship to Nepal?")["action_taken"]]
    actions.append(assistant.handle_message("s2", "Yes please. My email is priya@example.com")["action_taken"])
    category = assistant.handle_message("s2", "shipping")
    actions.append(category["action_taken"])
    assert category["state_snapshot"]["step"] == "confirm"
    assert category["state_snapshot"]["pending_confirmation"] is True
    assert service.create_calls == [
        ({"email": "priya@example.com", "category": "shipping", "summary": "Do you ship to Nepal?", "order_id": None}, False)
    ]

    created = assistant.handle_message("s2", "yes")
    actions.append(created["action_taken"])
    assert actions == ["offered_ticket", "asked_slot", "asked_confirmation", "ticket_created"]
    assert "TKT-9001" in created["reply"]
    assert service.create_calls[-1][1] is True


def test_s3_correction_before_confirmation_updates_preview_and_saved_ticket() -> None:
    assistant, service, _ = make_orchestrator()

    first = assistant.handle_message("s3", "My parcel never arrived")
    assert first["action_taken"] == "asked_slot"
    assert first["state_snapshot"]["awaiting"] == "email"
    preview = assistant.handle_message("s3", "priya@example.com")
    assert preview["action_taken"] == "asked_confirmation"

    changed = assistant.handle_message("s3", "Actually, change the email to priya.work@example.com")
    assert changed["action_taken"] == "slot_updated"
    assert "priya.work@example.com" in changed["reply"]
    assert changed["state_snapshot"]["pending_confirmation"] is True

    created = assistant.handle_message("s3", "yes")
    assert created["action_taken"] == "ticket_created"
    assert service.create_calls[-1][0]["email"] == "priya.work@example.com"
    assert service.create_calls[-1][1] is True


def test_s4_lookup_ticket_by_id_reports_service_status() -> None:
    assistant, service, _ = make_orchestrator()

    result = assistant.handle_message("s4", "What is the status of ticket TKT-1002?")

    assert result["action_taken"] == "ticket_found"
    assert "TKT-1002" in result["reply"]
    assert "open" in result["reply"]
    assert service.get_calls == ["TKT-1002"]


def test_new_email_lookup_takes_precedence_over_ticket_id_saved_from_prior_turn() -> None:
    assistant, service, _ = make_orchestrator()

    assistant.handle_message("lookup-priority", "What is the status of ticket TKT-1002?")
    result = assistant.handle_message(
        "lookup-priority", "Check my tickets, my email is jane.doe@example.com"
    )

    assert result["action_taken"] == "asked_disambiguation"
    assert service.get_calls == ["TKT-1002"]
    assert service.email_calls == ["jane.doe@example.com"]


@pytest.mark.parametrize(
    "question",
    [
        "Can I cancel an order before it is dispatched?",
        "My order already shipped, can I still cancel it?",
        "I ordered the wrong colour by mistake, can I stop it before it leaves?",
        "Ok, what is the return window?",
    ],
)
def test_question_shaped_cancel_or_confirm_messages_go_to_faq_retrieval(question: str) -> None:
    assistant, service, queries = make_orchestrator(found=True)

    result = assistant.handle_message("question-retrieval", question)

    assert result["intent"] == "faq_query"
    assert result["action_taken"] == "answered"
    assert queries == [question]
    assert service.create_calls == []


def test_cancel_statement_still_cancels_instead_of_searching_faqs() -> None:
    assistant, service, queries = make_orchestrator(found=True)

    result = assistant.handle_message("cancel-statement", "I want to cancel my order")

    assert result["intent"] == "cancel"
    assert result["action_taken"] == "clarified"
    assert "no pending ticket to cancel" in result["reply"]
    assert queries == []
    assert service.create_calls == []


def test_s4b_ambiguous_email_lookup_accepts_numbered_choice() -> None:
    assistant, service, _ = make_orchestrator()

    ambiguous = assistant.handle_message("s4b", "Check my tickets, my email is jane.doe@example.com")
    assert ambiguous["action_taken"] == "asked_disambiguation"
    assert ambiguous["state_snapshot"]["candidates"] == ["TKT-1002", "TKT-1003"]

    selected = assistant.handle_message("s4b", "2")
    assert selected["action_taken"] == "ticket_found"
    assert selected["intent"] == "check_ticket"
    assert "TKT-1003" in selected["reply"]
    assert service.get_calls == ["TKT-1003"]


def test_s5_out_of_scope_message_does_not_call_retrieval_or_services() -> None:
    assistant, service, queries = make_orchestrator(found=True)

    result = assistant.handle_message("s5", "What's the weather in Delhi today?")

    assert result["action_taken"] == "out_of_scope"
    assert result["tool_calls"] == []
    assert queries == []
    assert service.create_calls == []
    assert service.get_calls == []
    assert service.email_calls == []


def test_n1_invalid_email_is_rejected_and_not_saved() -> None:
    assistant, service, _ = make_orchestrator()

    asked = assistant.handle_message("n1", "Please create a support ticket for me")
    assert asked["action_taken"] == "asked_slot"
    result = assistant.handle_message("n1", "my email is priya@")

    assert result["action_taken"] == "asked_slot"
    assert "incomplete" in result["reply"]
    assert "email" not in result["state_snapshot"]["slots"]
    assert result["state_snapshot"]["awaiting"] == "email"
    assert service.create_calls == []


def test_n2_service_outage_does_not_report_ticket_id_and_confirmation_can_retry() -> None:
    service = FakeTicketService()
    service.fail_next_confirmed_create = True
    assistant, service, _ = make_orchestrator(service=service)

    assistant.handle_message("n2", "Do you ship to Nepal?")
    assistant.handle_message("n2", "Yes please. My email is priya@example.com")
    assistant.handle_message("n2", "shipping")
    failed = assistant.handle_message("n2", "yes")

    assert failed["action_taken"] == "service_error"
    assert "TKT-" not in failed["reply"]
    assert failed["state_snapshot"]["step"] == "confirm"
    assert failed["state_snapshot"]["pending_confirmation"] is True

    recovered = assistant.handle_message("n2", "yes")
    assert recovered["action_taken"] == "ticket_created"
    assert "TKT-9001" in recovered["reply"]


@pytest.mark.parametrize("retry", ["yes", "please try again now"])
def test_outage_at_the_preview_does_not_take_the_next_message_as_the_summary(retry: str) -> None:
    class PreviewDownOnce(FakeTicketService):
        """The preview call fails once with an outage, then works."""

        preview_down = True

        def create_ticket(self, payload: dict[str, Any], confirmed: bool = False):
            if not confirmed and self.preview_down:
                self.preview_down = False
                self.create_calls.append((deepcopy(payload), confirmed))
                return service_result(
                    "error",
                    error_code="service_unavailable",
                    error_message="The ticket system is not responding right now. Nothing was changed.",
                )
            return super().create_ticket(payload, confirmed)

    assistant, service, _ = make_orchestrator(service=PreviewDownOnce())
    summary = "The parcel has not arrived yet"

    assistant.handle_message("preview", "Please create a support ticket for me")
    assistant.handle_message("preview", "priya@example.com")
    failed = assistant.handle_message("preview", summary)

    assert failed["action_taken"] == "service_error"
    assert failed["state_snapshot"]["awaiting"] is None
    assert failed["state_snapshot"]["slots"]["summary"] == summary

    retried = assistant.handle_message("preview", retry)

    assert retried["action_taken"] == "asked_confirmation"
    assert retried["state_snapshot"]["pending_confirmation"] is True
    assert retried["state_snapshot"]["slots"]["summary"] == summary
    assert [confirmed for _, confirmed in service.create_calls] == [False, False]


def test_n3_nonexistent_ticket_id_reports_not_found() -> None:
    assistant, _, _ = make_orchestrator()

    result = assistant.handle_message("n3", "What is the status of ticket TKT-9999?")

    assert result["action_taken"] == "ticket_not_found"
    assert "couldn't find" in result["reply"]


def test_n4_bare_yes_without_pending_offer_or_confirmation_does_nothing() -> None:
    assistant, service, queries = make_orchestrator()

    result = assistant.handle_message("n4", "yes")

    assert result["action_taken"] == "clarified"
    assert result["tool_calls"] == []
    assert service.create_calls == []
    assert queries == []


def test_sessions_are_isolated_and_reset_clears_only_one_session() -> None:
    assistant, _, _ = make_orchestrator()

    assistant.handle_message("session-a", "Do you ship to Nepal?")
    assistant.handle_message("session-b", "hi")
    assert assistant.get_state("session-a").step == "offer_ticket"
    assert assistant.get_state("session-b").step == "idle"

    assistant.reset_session("session-a")
    assert assistant.get_state("session-a").step == "idle"
    assert assistant.get_state("session-b").turn == 1
