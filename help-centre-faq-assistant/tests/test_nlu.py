"""Member 2 rule-based understanding tests from the Phase I work plan."""

from __future__ import annotations

from pprint import pformat

import pytest

from src.dialogue.nlu import parse


def show_io(user_input: str, output: object) -> None:
    print(f"\nINPUT: {user_input}\nOUTPUT: {pformat(output, sort_dicts=True)}")


@pytest.mark.parametrize(
    ("text", "intent", "expected_slots"),
    [
        ("How long do I have to return a product?", "faq_query", {}),
        ("Do you ship on Sundays?", "faq_query", {}),
        ("I want to raise a ticket", "create_ticket", {}),
        ("Please create a support ticket for me", "create_ticket", {}),
        (
            "My email is priya@example.com and order #ORD-1024 arrived damaged",
            "create_ticket",
            {"email": "priya@example.com", "order_id": "ORD-1024", "summary": "arrived damaged"},
        ),
        (
            "What is the status of ticket TKT-1002?",
            "check_ticket",
            {"ticket_id": "TKT-1002"},
        ),
        (
            "Check my tickets, my email is jane.doe@example.com",
            "check_ticket",
            {"email": "jane.doe@example.com"},
        ),
        (
            "Actually, change the email to priya.work@example.com",
            "modify_slot",
            {"email": "priya.work@example.com"},
        ),
        ("Sorry, the order id is ord-2048", "modify_slot", {"order_id": "ORD-2048"}),
        ("No, the email is priya.work@example.com", "modify_slot", {"email": "priya.work@example.com"}),
        ("TKT1003", "check_ticket", {"ticket_id": "TKT-1003"}),
        ("yes", "confirm", {}),
        ("ok go ahead", "confirm", {}),
        ("Yes please. My email is priya@example.com", "confirm", {"email": "priya@example.com"}),
        ("no", "cancel", {}),
        ("never mind, cancel that", "cancel", {}),
        ("hi", "greeting", {}),
        ("thanks, that's all", "goodbye", {}),
        ("What's the weather in Delhi today?", "out_of_scope", {}),
        ("Tell me a joke", "out_of_scope", {}),
        ("priya@example.com", "unknown", {"email": "priya@example.com"}),
        ("my email is priya@", "unknown", {"email": "priya@"}),
        ("shipping", "unknown", {"category": "shipping"}),
        ("asdf qwer", "unknown", {}),
    ],
)
def test_parse_matches_plan_examples(text: str, intent: str, expected_slots: dict[str, str]) -> None:
    result = parse(text)
    show_io(text, result)
    assert result["intent"] == intent
    assert result["slots"] == expected_slots
    if "damaged" in text:
        assert "damaged" in result["slots"]["summary"].lower()
        assert "@" not in result["slots"]["summary"]


def test_ticket_id_takes_precedence_over_correction_words() -> None:
    text = "Actually, any update on ticket TKT-1002?"
    result = parse(text)
    show_io(text, result)
    assert result["intent"] == "check_ticket"
    assert result["slots"]["ticket_id"] == "TKT-1002"


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("parcel", "shipping"),
        ("courier delay", "shipping"),
        ("late delivery", "shipping"),
        ("charged twice", "billing"),
        ("invoice issue", "billing"),
        ("payment failed", "billing"),
        ("money back", "refunds"),
        ("send back", "returns"),
        ("exchange", "returns"),
        ("repair", "warranty"),
        ("faulty", "warranty"),
        ("other", "other"),
    ],
)
def test_category_keywords_follow_plan_mapping(text: str, category: str) -> None:
    result = parse(text)
    show_io(text, result)
    assert result["slots"]["category"] == category


def test_parser_does_not_mutate_or_copy_unmentioned_known_slots() -> None:
    known = {"email": "existing@example.com"}
    text = "shipping"
    result = parse(text, known)
    show_io(text, result)
    assert result == {"intent": "unknown", "slots": {"category": "shipping"}}
    assert known == {"email": "existing@example.com"}
