"""Tests for reading agent-written text from a session log."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"ss_{name}", SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ss = load("session_stream")


def tool_use(tool_id: str, name: str) -> dict[str, object]:
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": tool_id, "name": name}]}}


def tool_result(tool_id: str | None, text: str) -> dict[str, object]:
    block: dict[str, object] = {"type": "tool_result", "content": text}
    if tool_id is not None:
        block["tool_use_id"] = tool_id
    return {"type": "user", "message": {"content": [block]}, "tool_use_result": {"stdout": text}}


def stream(*events: object) -> str:
    return "\n".join(json.dumps(event) for event in events)


def test_skips_the_output_of_tools_that_are_not_agents() -> None:
    log = stream(
        tool_use("t1", "Bash"), tool_result("t1", "TEMPLATE"), tool_use("t2", "Read"), tool_result("t2", "TEMPLATE")
    )
    assert "TEMPLATE" not in list(ss.authored_strings(log))


def test_keeps_agent_reports_unknown_tool_results_and_agent_text() -> None:
    log = stream(
        tool_use("t1", "Agent"),
        tool_result("t1", "SUBAGENT"),
        tool_result(None, "UNKNOWN"),
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "ORCHESTRATOR"}]}},
        {"type": "system", "subtype": "task_notification", "summary": "NOTIFICATION"},
        {"type": "result", "result": "FINAL"},
    )
    found = set(ss.authored_strings(log))
    assert {"SUBAGENT", "UNKNOWN", "ORCHESTRATOR", "NOTIFICATION", "FINAL"} <= found


def test_yields_lines_that_are_not_json() -> None:
    assert list(ss.authored_strings("plain line")) == ["plain line"]
