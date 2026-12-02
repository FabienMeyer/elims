"""Tests for the ELIMS status line, pipeline, format, and gate-notification hooks."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

HOOKS = Path(__file__).resolve().parents[1] / "hooks"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, HOOKS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


factory = load("elims_factory")
notify = load("notify_gate")
formatter = load("format_python")


@pytest.mark.parametrize(
    ("branch", "issue"),
    [
        ("feat/142-frontend-item-validation", 142),
        ("fix/157-backend-duplicate-instrument-id", 157),
        ("main", None),
        ("feature/12-not-a-type", None),
        (None, None),
    ],
)
def test_issue_from_branch(branch: str | None, issue: int | None) -> None:
    assert factory.issue_from_branch(branch) == issue


def test_skill_chapters_read_from_folders() -> None:
    chapters = factory.skill_chapters()
    assert chapters["idea-shaper"] == 1
    assert chapters["tdd-engineer"] == 5
    assert chapters["human-acceptance-orchestrator"] == 8


@pytest.mark.parametrize(
    ("status", "number"),
    [("Ready to implement", 4), ("Implementation", 5), ("Agent system validation", 6), ("Ready to merge", 8)],
)
def test_chapter_for_status(status: str, number: int) -> None:
    chapter = factory.chapter_for_status(status)
    assert chapter is not None and chapter.number == number


def write_transcript(path: Path, entries: list[dict[str, object]]) -> str:
    path.write_text("\n".join(json.dumps(entry) for entry in entries), encoding="utf-8")
    return str(path)


def test_last_skill_finds_latest_tool_use_and_command(tmp_path: Path) -> None:
    transcript = write_transcript(
        tmp_path / "t.jsonl",
        [
            {"type": "user", "message": {"content": "<command-name>/idea-shaper</command-name>"}},
            {
                "type": "assistant",
                "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "tdd-engineer"}}]},
            },
        ],
    )
    assert factory.last_skill(transcript) == "tdd-engineer"


def test_skill_wins_over_project_status() -> None:
    chapter = factory.current_chapter("code-reviewer", {"status": "Backlog"})
    assert chapter is not None and chapter.number == 5


def test_statusline_without_github(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(factory, "current_branch", lambda: "feat/42-frontend-sample")
    monkeypatch.setattr(factory, "issue_state", lambda issue, wait=False: {"status": "Implementation", "ready": True})
    line = factory.statusline({"model": {"display_name": "Opus"}})
    assert "Ch.05 Implementation" in line
    assert "#42 Implementation" in line
    assert "rdy-to-implement" in line
    assert "Opus" in line


def test_gate_uses_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    assert factory.gate("gh pr merge 3").startswith("deny")
    assert factory.gate("ls").startswith("allow")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("PRD written.\nNext gate: human PRD approval.", True),
        ("The issue needs the rdy-to-implement label from you.", True),
        ("All checks pass.", False),
    ],
)
def test_gate_line(text: str, expected: bool) -> None:
    assert (notify.gate_line(text) is not None) is expected


def test_last_assistant_text(tmp_path: Path) -> None:
    transcript = write_transcript(
        tmp_path / "t.jsonl",
        [
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "old"}]}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "new"}]}},
            {"type": "user", "message": {"content": "thanks"}},
        ],
    )
    assert notify.last_assistant_text(transcript) == "new"


def test_format_targets_only_repository_python(tmp_path: Path) -> None:
    source = tmp_path / "module.py"
    source.write_text("x = 1\n", encoding="utf-8")
    other = tmp_path / "notes.md"
    other.write_text("# x\n", encoding="utf-8")
    assert formatter.target_file({"tool_input": {"file_path": str(source)}}, tmp_path) == source.resolve()
    assert formatter.target_file({"tool_input": {"file_path": str(other)}}, tmp_path) is None
    assert formatter.target_file({"tool_input": {"file_path": str(source)}}, tmp_path / "sub") is None
