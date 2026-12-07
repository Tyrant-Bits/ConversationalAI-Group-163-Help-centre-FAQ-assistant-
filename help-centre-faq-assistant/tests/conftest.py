"""Shared pytest fixtures."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import pytest


def _clear_failure_mode() -> None:
    """Reset the service failure override when the services PR is present."""
    try:
        from src.services import set_failure_mode
    except ImportError:
        return
    set_failure_mode(None)


@pytest.fixture(autouse=True)
def isolated_ticket_store(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Give every test an empty ticket store and no forced service failure."""
    monkeypatch.setenv("TICKETS_PATH", str(tmp_path / "tickets.json"))
    monkeypatch.delenv("SERVICE_FAILURE_MODE", raising=False)
    _clear_failure_mode()
    yield
    _clear_failure_mode()


@pytest.fixture
def session_id() -> str:
    """Return a fresh conversation session id."""
    return uuid.uuid4().hex


@pytest.fixture
def eval_questions() -> list[dict[str, Any]]:
    """Load the labelled retrieval questions when the retrieval PR is present."""
    path = Path(__file__).resolve().parents[1] / "data" / "eval_questions.json"
    return json.loads(path.read_text(encoding="utf-8"))
