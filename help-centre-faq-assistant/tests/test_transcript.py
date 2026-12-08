"""Tests for JSONL transcript logging and Markdown export."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from src.dialogue import handle_message
from src.transcript import export_markdown, log_turn


def result(turn: int, step: str = "idle", reply: str | None = None) -> dict[str, Any]:
    """Build a minimal TurnResult-shaped dictionary."""
    return {
        "reply": reply if reply is not None else f"reply {turn}",
        "intent": "faq_query",
        "action_taken": "answered",
        "citations": [],
        "tool_calls": [],
        "state_snapshot": {"turn": turn, "step": step},
    }


def rows(path: Path) -> list[dict[str, Any]]:
    """Read a JSONL transcript."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_two_turns_write_two_json_lines(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Two logged turns append two complete JSON rows."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))
    first = log_turn("s1", "first user", result(1))
    second = log_turn("s1", "second user", result(2, "collect"))

    assert first == second == tmp_path / "logs" / "transcripts" / "s1.jsonl"
    data = rows(first)
    assert len(data) == 2
    assert all(set(row) == {"ts", "session_id", "turn", "user", "intent", "action_taken", "step", "citations", "tool_calls", "reply"} for row in data)
    assert [row["turn"] for row in data] == [1, 2]
    assert [row["step"] for row in data] == ["idle", "collect"]
    assert all(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", row["ts"]) for row in data)


def test_export_contains_every_message_and_reply(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Markdown export is written under the chosen output directory."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))
    log_turn("s1", "first user", result(1, reply="first reply"))
    log_turn("s1", "second user", result(2, reply="second reply"))

    path = export_markdown("s1", tmp_path / "markdown")
    text = path.read_text(encoding="utf-8")

    assert path == tmp_path / "markdown" / "s1.md"
    for expected in ("first user", "second user", "first reply", "second reply"):
        assert expected in text


def test_log_dir_argument_overrides_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """An explicit log directory wins over LOG_DIR."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "env-logs"))
    path = log_turn("s1", "user", result(1), tmp_path / "arg-logs")

    assert path == tmp_path / "arg-logs" / "transcripts" / "s1.jsonl"
    assert path.exists()
    assert not (tmp_path / "env-logs").exists()


def test_two_sessions_write_two_files(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Session ids separate the transcript files."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))
    one = log_turn("one", "user", result(1))
    two = log_turn("two", "user", result(1))

    assert one.name == "one.jsonl"
    assert two.name == "two.jsonl"
    assert one != two
    assert one.exists() and two.exists()


def test_relative_log_root_is_project_relative() -> None:
    """A relative root is anchored at the project folder without writing there."""
    from src import transcript

    project = Path(transcript.__file__).resolve().parents[1]

    assert transcript._under_project("logs") == project / "logs"


def test_export_unknown_session_raises(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Exporting a session with no JSONL file raises FileNotFoundError."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))

    with pytest.raises(FileNotFoundError):
        export_markdown("missing", tmp_path / "markdown")


def test_real_faq_turn_logs_citation_and_tool_call(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, session_id: str) -> None:
    """A real orchestrator result keeps its citation and tool-call shapes."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))
    answer = handle_message(session_id, "How long do I have to return earbuds?")
    path = log_turn(session_id, "How long do I have to return earbuds?", answer)

    row = rows(path)[0]
    assert row["action_taken"] == "answered"
    assert row["citations"][0]["article_id"] == "ART-04"
    assert {"article_id", "title", "section", "score"} <= set(row["citations"][0])
    assert {"name", "args", "status"} <= set(row["tool_calls"][0])

    exported = export_markdown(session_id, tmp_path / "markdown").read_text(encoding="utf-8")
    assert "[Ref: ART-04" in exported
    assert "`retrieve`: `found`" in exported
