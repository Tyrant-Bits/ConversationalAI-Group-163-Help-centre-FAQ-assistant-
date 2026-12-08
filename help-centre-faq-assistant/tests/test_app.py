"""Tests for the console and web chat entrypoints."""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import ModuleType

import pytest


@pytest.fixture
def app_module(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ModuleType:
    """Import the app with deterministic environment settings."""
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "chat-logs"))
    monkeypatch.setenv("MIN_RETRIEVAL_SCORE", "0.10")
    monkeypatch.setenv("RETRIEVAL_TOP_K", "3")
    import app

    return app


def input_lines(monkeypatch: pytest.MonkeyPatch, lines: list[str]) -> None:
    """Feed input() from a fixed list."""
    values = iter(lines)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(values))


def transcript_lines(log_root: Path) -> list[dict]:
    """Read all JSONL rows below a temporary log root."""
    files = list((log_root / "transcripts").glob("*.jsonl"))
    assert len(files) == 1
    return [json.loads(line) for line in files[0].read_text(encoding="utf-8").splitlines()]


def test_console_faq_prints_answer_source_and_logs(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], app_module: ModuleType, tmp_path: Path) -> None:
    """An FAQ turn prints the answer, its source, and writes one JSONL row."""
    input_lines(monkeypatch, ["How long do I have to return earbuds?", "quit"])

    app_module.run_cli()
    out = capsys.readouterr().out

    assert "You can return most items within 30 days" in out
    assert re.search(r"^\s+\[Ref: ART-04, Return window\]  score \d+\.\d{2}$", out, re.MULTILINE)
    rows = transcript_lines(tmp_path / "chat-logs")
    assert len(rows) == 1
    assert rows[0]["action_taken"] == "answered"


def test_console_state_before_and_after_turn(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], app_module: ModuleType) -> None:
    """The /state command reports no turn, then the latest snapshot as JSON."""
    input_lines(monkeypatch, ["/state", "How long do I have to return earbuds?", "/state", "quit"])

    app_module.run_cli()
    out = capsys.readouterr().out

    assert "No conversation yet." in out
    assert '"step"' in out
    assert '"turn"' in out


def test_console_new_session_changes_id_and_forgets_result(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], app_module: ModuleType) -> None:
    """The /new command resets the conversation and prints a fresh id."""
    input_lines(monkeypatch, ["/new", "/state", "quit"])

    app_module.run_cli()
    out = capsys.readouterr().out
    ids = re.findall(r"^Session: ([0-9a-f]{32})$", out, re.MULTILINE)

    assert len(ids) == 2
    assert ids[0] != ids[1]
    assert "Started a new session." in out
    assert "No conversation yet." in out


def test_console_eof_ends_cleanly(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], app_module: ModuleType) -> None:
    """EOF exits the loop without an exception."""
    def eof(prompt: str = "") -> str:
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    app_module.run_cli()

    assert "Commands:" in capsys.readouterr().out


def test_run_turn_twice_logs_two_lines(app_module: ModuleType, tmp_path: Path) -> None:
    """Every run_turn call appends one transcript row."""
    question = "How long do I have to return earbuds?"
    app_module.run_turn("console-session", question)
    app_module.run_turn("console-session", question)

    rows = transcript_lines(tmp_path / "chat-logs")
    assert len(rows) == 2
    assert [row["turn"] for row in rows] == [1, 2]
