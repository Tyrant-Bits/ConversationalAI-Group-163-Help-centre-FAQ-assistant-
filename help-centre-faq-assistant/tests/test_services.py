"""Unit tests for Member 3's validation and ticket services."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

import pytest

from src.contracts import CATEGORIES, MAX_SUMMARY_LEN
from src.services import create_ticket, find_tickets_by_email, get_ticket, reset_store, set_failure_mode
from src.services.ticket_service import SEED_PATH, TicketService
from src.services.validator import (
    is_valid_category,
    is_valid_email,
    is_valid_order_id,
    is_valid_summary,
    is_valid_ticket_id,
    validate_slot,
    validate_ticket,
)


@pytest.fixture(autouse=True)
def isolated_ticket_store(tmp_path, monkeypatch):
    monkeypatch.setenv("TICKETS_PATH", str(tmp_path / "runtime" / "tickets.json"))
    monkeypatch.delenv("SERVICE_FAILURE_MODE", raising=False)
    set_failure_mode(None)
    yield
    set_failure_mode(None)
    monkeypatch.delenv("SERVICE_FAILURE_MODE", raising=False)


def valid_payload() -> dict:
    return {
        "email": "new.customer@example.com",
        "category": "shipping",
        "summary": "The replacement cable never arrived.",
        "order_id": "ord-77881",
    }


def runtime_path(tmp_path) -> Path:
    return tmp_path / "runtime" / "tickets.json"


def assert_result_shape(result: dict) -> None:
    assert set(result) == {"status", "data", "error_code", "error_message"}


def assert_error(result: dict, error_code: str) -> None:
    assert_result_shape(result)
    assert result["status"] == "error"
    assert result["error_code"] == error_code
    assert isinstance(result["error_message"], str)
    assert len(result["error_message"]) > 10
    assert result["error_message"].endswith(".")


# Validators

def test_is_valid_email_accepts_and_rejects_expected_shapes() -> None:
    valid = [
        "priya@example.com",
        "priya.work@example.com",
        "a@b.co",
        "a@sub.example.co.in",
        "  priya@example.com  ",
    ]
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
        "a@.example.com",
        "a@-b.com",
        "a@b-.com",
        "a@x..com",
        "a@b.c",
        "a@b@c.com",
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
    assert validate_ticket(base) == {}
    for value in (None, "", "   "):
        payload = dict(base, order_id=value)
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


# ServiceResult contract rows

def test_get_ticket_found_returns_ticket() -> None:
    result = get_ticket("TKT-1002")
    assert_result_shape(result)
    assert result["status"] == "success"
    assert result["error_code"] is None
    assert result["data"]["ticket_id"] == "TKT-1002"
    assert result["data"]["status"] == "resolved"
    assert result["data"]["order_id"] == "ORD-55672"


@pytest.mark.parametrize("ticket_id", ["1002", "TKT-12", "banana"])
def test_get_ticket_wrong_format_is_invalid_input(ticket_id: str) -> None:
    result = get_ticket(ticket_id)
    assert_error(result, "invalid_input")
    assert result["data"] is None


def test_get_ticket_missing_is_not_found() -> None:
    result = get_ticket("TKT-9999")
    assert_error(result, "not_found")
    assert result["data"] is None


def test_find_tickets_by_email_exactly_one_match_returns_ticket_dict() -> None:
    result = find_tickets_by_email("john.smith@example.com")
    assert_result_shape(result)
    assert result["status"] == "success"
    assert isinstance(result["data"], dict)
    assert result["data"]["ticket_id"] == "TKT-1002"


def test_find_tickets_by_email_several_matches_is_ambiguous() -> None:
    result = find_tickets_by_email("jane.doe@example.com")
    assert_result_shape(result)
    assert result["status"] == "ambiguous"
    assert isinstance(result["data"], list)
    assert [ticket["ticket_id"] for ticket in result["data"]] == ["TKT-1001", "TKT-1003"]


def test_find_tickets_by_email_no_match_is_not_found() -> None:
    result = find_tickets_by_email("nobody@example.com")
    assert_error(result, "not_found")
    assert result["data"] is None


def test_find_tickets_by_invalid_email_is_invalid_input() -> None:
    result = find_tickets_by_email("priya@")
    assert_error(result, "invalid_input")
    assert result["data"] is None


def test_create_ticket_with_bad_email_and_missing_summary_reports_fields() -> None:
    result = create_ticket({"email": "priya@", "category": "shipping"}, confirmed=True)
    assert_error(result, "invalid_input")
    assert set(result["data"]["fields"]) == {"email", "summary"}


def test_create_ticket_valid_unconfirmed_returns_exact_preview_keys() -> None:
    result = create_ticket(valid_payload(), confirmed=False)
    assert_result_shape(result)
    assert result["status"] == "pending_confirmation"
    assert set(result["data"]) == {"email", "category", "summary", "order_id"}
    assert result["data"]["order_id"] == "ORD-77881"


def test_create_ticket_valid_confirmed_returns_saved_ticket() -> None:
    payload = valid_payload()
    del payload["order_id"]
    result = create_ticket(payload, confirmed=True)
    assert_result_shape(result)
    assert result["status"] == "success"
    ticket = result["data"]
    assert ticket["ticket_id"] == "TKT-1004"
    assert ticket["status"] == "open"
    assert ticket["order_id"] is None
    assert re.fullmatch(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", ticket["created_at"])


# Store behaviour through the public service API

def test_first_store_use_creates_runtime_file_and_parent_folders(tmp_path) -> None:
    path = runtime_path(tmp_path)
    assert not path.exists()

    result = TicketService().get_ticket("TKT-1001")

    assert result["status"] == "success"
    assert path.exists()
    assert json.loads(path.read_text(encoding="utf-8")) == json.loads(SEED_PATH.read_text(encoding="utf-8"))


def test_unconfirmed_and_invalid_create_leave_runtime_file_bytes_unchanged(tmp_path) -> None:
    get_ticket("TKT-1001")
    before = runtime_path(tmp_path).read_bytes()

    pending = create_ticket(valid_payload(), confirmed=False)
    invalid = create_ticket({"email": "bad", "category": "shipping"}, confirmed=True)

    assert pending["status"] == "pending_confirmation"
    assert invalid["status"] == "error"
    assert runtime_path(tmp_path).read_bytes() == before


def test_confirmed_ticket_is_visible_to_new_object_and_module_functions(tmp_path) -> None:
    created = create_ticket(valid_payload(), confirmed=True)
    ticket_id = created["data"]["ticket_id"]

    direct = TicketService(runtime_path(tmp_path)).get_ticket(ticket_id)
    module_lookup = get_ticket(ticket_id)
    by_email = find_tickets_by_email("new.customer@example.com")

    assert direct["data"] == created["data"]
    assert module_lookup["data"] == created["data"]
    assert by_email["data"] == created["data"]


def test_ticket_ids_continue_in_order() -> None:
    first = create_ticket(valid_payload(), confirmed=True)
    second = create_ticket(valid_payload(), confirmed=True)
    assert first["data"]["ticket_id"] == "TKT-1004"
    assert second["data"]["ticket_id"] == "TKT-1005"


def test_next_ticket_id_uses_highest_existing_number(tmp_path) -> None:
    path = runtime_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps([{"ticket_id": "TKT-0002"}, "not a ticket", {"ticket_id": "other"}]), encoding="utf-8")

    result = create_ticket(valid_payload(), confirmed=True)

    assert result["data"]["ticket_id"] == "TKT-0003"


def test_reset_store_restores_seed_and_next_id(tmp_path) -> None:
    created = create_ticket(valid_payload(), confirmed=True)
    assert created["data"]["ticket_id"] == "TKT-1004"

    reset_store()

    assert json.loads(runtime_path(tmp_path).read_text(encoding="utf-8")) == json.loads(
        SEED_PATH.read_text(encoding="utf-8")
    )
    recreated = create_ticket(valid_payload(), confirmed=True)
    assert recreated["data"]["ticket_id"] == "TKT-1004"


def test_env_tickets_path_is_read_at_call_time(tmp_path, monkeypatch) -> None:
    first_path = tmp_path / "one" / "tickets.json"
    second_path = tmp_path / "two" / "tickets.json"
    monkeypatch.setenv("TICKETS_PATH", str(first_path))
    service = TicketService()
    service.create_ticket(valid_payload(), confirmed=True)
    assert first_path.exists()

    monkeypatch.setenv("TICKETS_PATH", str(second_path))
    assert service.get_ticket("TKT-1004")["error_code"] == "not_found"
    assert second_path.exists()


def test_email_matching_ignores_case_and_lower_case_ticket_lookup_works() -> None:
    by_email = find_tickets_by_email("  JOHN.SMITH@EXAMPLE.COM  ")
    by_id = get_ticket(" tkt-1002 ")
    assert by_email["status"] == "success"
    assert by_id["status"] == "success"


def test_payload_is_not_mutated_extra_keys_ignored_and_values_normalised() -> None:
    payload = {
        "email": "  NEW.CUSTOMER@EXAMPLE.COM ",
        "category": " Shipping ",
        "summary": "  The replacement cable never arrived.  ",
        "order_id": " ord-77881 ",
        "extra": "ignored",
    }
    original = copy.deepcopy(payload)

    result = create_ticket(payload, confirmed=True)

    assert payload == original
    assert result["status"] == "success"
    assert result["data"]["email"] == "new.customer@example.com"
    assert result["data"]["category"] == "shipping"
    assert result["data"]["summary"] == "The replacement cable never arrived."
    assert result["data"]["order_id"] == "ORD-77881"
    assert "extra" not in result["data"]


@pytest.mark.parametrize("payload", [None, "text", []])
def test_non_dict_payload_is_invalid_input(payload) -> None:
    result = create_ticket(payload, confirmed=True)
    assert_error(result, "invalid_input")
    assert set(result["data"]["fields"]) == {"email", "category", "summary"}


def test_truthy_string_confirmation_does_not_write(tmp_path) -> None:
    get_ticket("TKT-1001")
    before = runtime_path(tmp_path).read_bytes()

    result = create_ticket(valid_payload(), confirmed="yes")

    assert result["status"] == "pending_confirmation"
    assert runtime_path(tmp_path).read_bytes() == before


# Seed data facts

def test_seed_file_has_exact_contract_facts() -> None:
    tickets = json.loads(SEED_PATH.read_text(encoding="utf-8"))

    assert tickets == [
        {
            "ticket_id": "TKT-1001",
            "email": "jane.doe@example.com",
            "category": "other",
            "summary": "Unable to reset account password after two attempts.",
            "order_id": None,
            "status": "open",
            "created_at": "2026-11-20T09:14:00Z",
        },
        {
            "ticket_id": "TKT-1002",
            "email": "john.smith@example.com",
            "category": "shipping",
            "summary": "Order has not arrived within the estimated delivery window.",
            "order_id": "ORD-55672",
            "status": "resolved",
            "created_at": "2026-11-22T13:47:00Z",
        },
        {
            "ticket_id": "TKT-1003",
            "email": "jane.doe@example.com",
            "category": "warranty",
            "summary": "Replacement earbuds arrived with a faulty charging case.",
            "order_id": None,
            "status": "in_progress",
            "created_at": "2026-11-25T10:05:00Z",
        },
    ]
    assert all(ticket["category"] in CATEGORIES for ticket in tickets)
    assert all(len(ticket["summary"]) >= 10 for ticket in tickets)
    assert all(ticket["email"].endswith("@example.com") for ticket in tickets)
    created_times = [ticket["created_at"] for ticket in tickets]
    assert all(re.fullmatch(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", value) for value in created_times)
    assert created_times[0] < created_times[1] < created_times[2]
    assert "nobody@example.com" not in {ticket["email"] for ticket in tickets}
    assert "TKT-9999" not in {ticket["ticket_id"] for ticket in tickets}


def test_seed_file_hash_is_unchanged_by_create_and_reset_workflow() -> None:
    before = hashlib.sha256(SEED_PATH.read_bytes()).hexdigest()

    create_ticket(valid_payload(), confirmed=True)
    reset_store()
    assert get_ticket("TKT-1002")["status"] == "success"

    after = hashlib.sha256(SEED_PATH.read_bytes()).hexdigest()
    assert after == before


def test_tickets_path_pointing_at_seed_is_programmer_error(monkeypatch) -> None:
    monkeypatch.setenv("TICKETS_PATH", str(SEED_PATH))

    with pytest.raises(ValueError):
        get_ticket("TKT-1001")


def test_two_service_objects_agree_when_one_creates_and_other_finds(tmp_path) -> None:
    creator = TicketService(runtime_path(tmp_path))
    reader = TicketService(runtime_path(tmp_path))

    created = creator.create_ticket(valid_payload(), confirmed=True)
    found = reader.get_ticket(created["data"]["ticket_id"])
    by_email = reader.find_tickets_by_email("new.customer@example.com")

    assert found["data"] == created["data"]
    assert by_email["data"] == created["data"]


def test_returned_ticket_is_a_fresh_dict_that_cannot_change_the_store() -> None:
    first = get_ticket("TKT-1002")
    first["data"]["status"] = "changed by caller"

    second = get_ticket("TKT-1002")

    assert second["data"]["status"] == "resolved"


def test_ticket_service_reset_store_method_restores_seed(tmp_path) -> None:
    service = TicketService(runtime_path(tmp_path))
    service.create_ticket(valid_payload(), confirmed=True)

    service.reset_store()

    assert json.loads(runtime_path(tmp_path).read_text(encoding="utf-8")) == json.loads(
        SEED_PATH.read_text(encoding="utf-8")
    )


# Simulated failure mode

def test_failure_mode_makes_all_three_calls_unavailable_without_writing(tmp_path) -> None:
    get_ticket("TKT-1001")
    before = runtime_path(tmp_path).read_bytes()
    set_failure_mode("unavailable")

    results = [
        get_ticket("TKT-1002"),
        find_tickets_by_email("john.smith@example.com"),
        create_ticket(valid_payload(), confirmed=True),
    ]

    assert all(result["status"] == "error" for result in results)
    assert all(result["error_code"] == "service_unavailable" for result in results)
    assert all(result["data"] is None for result in results)
    assert all(isinstance(result["error_message"], str) and result["error_message"] for result in results)
    assert runtime_path(tmp_path).read_bytes() == before


def test_failure_mode_wins_over_invalid_input_and_does_not_create_store(tmp_path) -> None:
    set_failure_mode("unavailable")

    result = get_ticket("banana")

    assert result["error_code"] == "service_unavailable"
    assert not runtime_path(tmp_path).exists()


def test_failure_mode_off_again_allows_calls() -> None:
    set_failure_mode("unavailable")
    assert get_ticket("TKT-1002")["error_code"] == "service_unavailable"

    set_failure_mode(None)

    assert get_ticket("TKT-1002")["status"] == "success"


def test_environment_failure_mode_is_used_when_not_overridden(monkeypatch) -> None:
    monkeypatch.setenv("SERVICE_FAILURE_MODE", "unavailable")

    assert get_ticket("TKT-1002")["error_code"] == "service_unavailable"
    assert find_tickets_by_email("john.smith@example.com")["error_code"] == "service_unavailable"
    assert create_ticket(valid_payload(), confirmed=True)["error_code"] == "service_unavailable"


def test_empty_failure_mode_override_beats_environment(monkeypatch) -> None:
    monkeypatch.setenv("SERVICE_FAILURE_MODE", "unavailable")
    set_failure_mode("")

    assert get_ticket("TKT-1002")["status"] == "success"


def test_unrecognised_environment_failure_mode_is_off(monkeypatch) -> None:
    monkeypatch.setenv("SERVICE_FAILURE_MODE", "sometimes")

    assert get_ticket("TKT-1002")["status"] == "success"


def test_invalid_failure_mode_string_is_programmer_error() -> None:
    with pytest.raises(ValueError):
        set_failure_mode("broken")
