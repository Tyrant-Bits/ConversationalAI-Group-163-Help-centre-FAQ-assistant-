"""Unit tests for Member 3's validation and ticket services."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest


import copy


@pytest.fixture(autouse=True)
def isolated_ticket_store(tmp_path, monkeypatch):
    monkeypatch.setenv("TICKETS_PATH", str(tmp_path / "runtime" / "tickets.json"))
    monkeypatch.delenv("SERVICE_FAILURE_MODE", raising=False)
    yield
    monkeypatch.delenv("SERVICE_FAILURE_MODE", raising=False)

from src.contracts import CATEGORIES, MAX_SUMMARY_LEN
from src.services.ticket_service import SEED_PATH, TicketService, reset_store
from src.services.validator import (
    is_valid_category,
    is_valid_email,
    is_valid_order_id,
    is_valid_summary,
    is_valid_ticket_id,
    validate_slot,
    validate_ticket,
)


def test_is_valid_email_accepts_and_rejects_expected_shapes() -> None:
    valid = ["priya@example.com", "priya.work@example.com", "a@b.co", "  priya@example.com  "]
    invalid = [
        None,
        "",
        "   ",
        "priya@",
        "priya@example",
        "not-an-email",
        "a b@x.com",
        ".priya@example.com",
        "priya.@example.com",
        "pri..ya@example.com",
        "x" * 250 + "@example.com",
    ]
    assert all(is_valid_email(value) for value in valid)
    assert all(not is_valid_email(value) for value in invalid)


def test_is_valid_category_is_case_insensitive_and_strips_space() -> None:
    assert is_valid_category("Shipping") is True
    assert is_valid_category(" billing ") is True
    assert is_valid_category("orders") is False
    assert is_valid_category(None) is False
    assert is_valid_category("") is False


def test_is_valid_summary_uses_stripped_contract_lengths() -> None:
    assert is_valid_summary("  1234567890  ") is True
    assert is_valid_summary("123456789") is False
    assert is_valid_summary("x" * MAX_SUMMARY_LEN) is True
    assert is_valid_summary("x" * (MAX_SUMMARY_LEN + 1)) is False
    assert is_valid_summary("   ") is False
    assert is_valid_summary(None) is False


def test_is_valid_order_and_ticket_ids_are_case_insensitive() -> None:
    assert is_valid_order_id("ord-1024") is True
    assert is_valid_order_id(" ORD-1024 ") is True
    assert is_valid_order_id("ORD-") is False
    assert is_valid_order_id("1024") is False
    assert is_valid_ticket_id("tkt-1002") is True
    assert is_valid_ticket_id(" TKT-1002 ") is True
    assert is_valid_ticket_id("TKT-12") is False
    assert is_valid_ticket_id("1002") is False
    assert is_valid_ticket_id("banana") is False


def test_validate_slot_accepts_good_values_for_all_five_slots() -> None:
    good_values = {
        "email": "priya@example.com",
        "category": "shipping",
        "summary": "The order has not arrived.",
        "order_id": "ORD-1024",
        "ticket_id": "TKT-1001",
    }
    for name, value in good_values.items():
        assert validate_slot(name, value) is None


def test_validate_slot_rejects_bad_values_with_sentences_for_all_slots() -> None:
    bad_values = {
        "email": "priya@",
        "category": "orders",
        "summary": "short",
        "order_id": "1024",
        "ticket_id": "banana",
    }
    for name, value in bad_values.items():
        reason = validate_slot(name, value)
        assert isinstance(reason, str)
        assert len(reason) > 10
        assert reason.endswith(".")


def test_validate_slot_missing_empty_and_whitespace_are_invalid() -> None:
    for name in ("email", "category", "summary", "order_id", "ticket_id"):
        for value in (None, "", "   "):
            assert validate_slot(name, value) is not None


def test_validate_slot_summary_too_long_has_own_limit_message() -> None:
    reason = validate_slot("summary", "x" * (MAX_SUMMARY_LEN + 1))
    assert reason == f"Please keep the problem description to {MAX_SUMMARY_LEN} characters or fewer."


def test_validate_slot_unknown_slot_is_programmer_error() -> None:
    with pytest.raises(ValueError):
        validate_slot("postcode", "anything")


def test_validate_ticket_reports_two_bad_fields_at_once() -> None:
    problems = validate_ticket(
        {
            "email": "priya@",
            "category": "shipping",
            "summary": "short",
        }
    )
    assert set(problems) == {"email", "summary"}
    assert all(isinstance(reason, str) and reason.endswith(".") for reason in problems.values())


def test_validate_ticket_optional_order_id_rules() -> None:
    base = {
        "email": "priya@example.com",
        "category": "shipping",
        "summary": "The order has not arrived.",
    }
    for value in (None, "", "   "):
        payload = dict(base)
        if value is not None:
            payload["order_id"] = value
        assert validate_ticket(payload) == {}
    payload = dict(base, order_id="not-an-order")
    assert set(validate_ticket(payload)) == {"order_id"}


def test_validate_ticket_ignores_extra_keys() -> None:
    payload = {
        "email": "priya@example.com",
        "category": "shipping",
        "summary": "The order has not arrived.",
        "unexpected": "ignored",
    }
    assert validate_ticket(payload) == {}


def test_validate_ticket_non_dict_reports_all_required_fields() -> None:
    problems = validate_ticket(None)
    assert set(problems) == {"email", "category", "summary"}


def test_validate_slot_category_reason_uses_contract_category_list() -> None:
    reason = validate_slot("category", "wrong")
    assert reason is not None
    for category in CATEGORIES:
        assert category in reason


def test_seed_file_has_exact_contract_facts() -> None:
    seed_path = Path(__file__).resolve().parents[1] / "data" / "mock_tickets.json"
    tickets = json.loads(seed_path.read_text(encoding="utf-8"))

    assert [ticket["ticket_id"] for ticket in tickets] == ["TKT-1001", "TKT-1002", "TKT-1003"]
    assert [ticket["email"] for ticket in tickets] == [
        "jane.doe@example.com",
        "john.smith@example.com",
        "jane.doe@example.com",
    ]
    assert [ticket["status"] for ticket in tickets] == ["open", "resolved", "in_progress"]
    assert [ticket["order_id"] for ticket in tickets] == [None, "ORD-55672", None]
    assert all(ticket["category"] in CATEGORIES for ticket in tickets)
    assert all(len(ticket["summary"]) >= 10 for ticket in tickets)
    assert all(ticket["email"].endswith("@example.com") for ticket in tickets)
    created_times = [ticket["created_at"] for ticket in tickets]
    assert all(re.fullmatch(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", value) for value in created_times)
    assert created_times == sorted(created_times)
    assert "nobody@example.com" not in {ticket["email"] for ticket in tickets}
    assert "TKT-9999" not in {ticket["ticket_id"] for ticket in tickets}


def valid_payload() -> dict:
    return {
        "email": "new.customer@example.com",
        "category": "shipping",
        "summary": "The replacement cable never arrived.",
        "order_id": "ord-77881",
    }


def runtime_path(tmp_path) -> Path:
    return tmp_path / "runtime" / "tickets.json"


def test_first_store_use_creates_runtime_file_and_parent_folders(tmp_path) -> None:
    path = runtime_path(tmp_path)
    assert not path.exists()

    service = TicketService()
    ticket = service.get_ticket("TKT-1001")

    assert ticket is not None
    assert path.exists()
    assert json.loads(path.read_text(encoding="utf-8")) == json.loads(SEED_PATH.read_text(encoding="utf-8"))


def test_confirmed_create_writes_and_two_service_objects_agree(tmp_path) -> None:
    first = TicketService()
    created = first.create_ticket(**valid_payload(), confirmed=True)

    second = TicketService()
    assert second.get_ticket(created["ticket_id"]) == created
    assert created in second.find_tickets_by_email("new.customer@example.com")
    assert runtime_path(tmp_path).exists()


def test_reset_store_restores_seed_and_next_id(tmp_path) -> None:
    service = TicketService()
    created = service.create_ticket(**valid_payload(), confirmed=True)
    assert created["ticket_id"] == "TKT-1004"

    reset_store()

    assert json.loads(runtime_path(tmp_path).read_text(encoding="utf-8")) == json.loads(
        SEED_PATH.read_text(encoding="utf-8")
    )
    recreated = service.create_ticket(**valid_payload(), confirmed=True)
    assert recreated["ticket_id"] == "TKT-1004"


def test_env_tickets_path_is_read_at_call_time(tmp_path, monkeypatch) -> None:
    first_path = tmp_path / "one" / "tickets.json"
    second_path = tmp_path / "two" / "tickets.json"
    monkeypatch.setenv("TICKETS_PATH", str(first_path))
    service = TicketService()
    service.create_ticket(**valid_payload(), confirmed=True)
    assert first_path.exists()

    monkeypatch.setenv("TICKETS_PATH", str(second_path))
    assert service.get_ticket("TKT-1004") is None
    assert second_path.exists()
