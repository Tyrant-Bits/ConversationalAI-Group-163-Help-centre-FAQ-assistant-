"""JSONL transcript logging and Markdown export."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from src.contracts import SHOP_NAME, TurnResult, format_citation

PROJECT_DIR = Path(__file__).resolve().parents[1]


def _under_project(path: Path | str) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_DIR / candidate


def _log_root(log_dir: Path | str | None = None) -> Path:
    return _under_project(log_dir if log_dir is not None else os.environ.get("LOG_DIR") or "logs")


def _transcript_path(session_id: str, log_dir: Path | str | None = None) -> Path:
    return _log_root(log_dir) / "transcripts" / f"{session_id}.jsonl"


def log_turn(session_id: str, user_message: str, result: TurnResult, log_dir: Path | str | None = None) -> Path:
    """Append one turn to the session's JSONL transcript and return its path."""
    path = _transcript_path(session_id, log_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    snapshot = result["state_snapshot"]
    row = {
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "session_id": session_id,
        "turn": snapshot["turn"],
        "user": user_message,
        "intent": result["intent"],
        "action_taken": result["action_taken"],
        "step": snapshot["step"],
        "citations": result["citations"],
        "tool_calls": result["tool_calls"],
        "reply": result["reply"],
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
    return path


def _quote(text: str) -> str:
    return "\n".join(f"> {line}" for line in text.splitlines()) or ">"


def export_markdown(session_id: str, out_dir: Path | str = "docs/transcripts") -> Path:
    """Export one logged session as a readable Markdown transcript."""
    source = _transcript_path(session_id)
    if not source.exists():
        raise FileNotFoundError(source)
    rows = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line]
    target_dir = _under_project(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{session_id}.md"

    parts = [f"# {SHOP_NAME} conversation transcript: {session_id}", ""]
    for row in rows:
        parts.extend([
            f"## Turn {row['turn']} — {row['ts']}",
            "",
            "**User:**",
            "",
            row["user"],
            "",
            "**Assistant:**",
            "",
            _quote(row["reply"]),
            "",
            f"- Intent: `{row['intent']}`",
            f"- Action: `{row['action_taken']}`",
            f"- Step: `{row['step']}`",
            "- Sources:",
        ])
        if row["citations"]:
            for citation in row["citations"]:
                parts.append(
                    f"  - {format_citation(citation['article_id'], citation['title'])} — score {citation['score']:.2f}"
                )
        else:
            parts.append("  - none")
        parts.append("- Tool calls:")
        if row["tool_calls"]:
            for call in row["tool_calls"]:
                parts.append(f"  - `{call['name']}`: `{call['status']}`")
        else:
            parts.append("  - none")
        parts.append("")
    target.write_text("\n".join(parts), encoding="utf-8")
    return target
