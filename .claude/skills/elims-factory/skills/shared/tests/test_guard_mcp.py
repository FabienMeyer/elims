"""Tests for the MCP guard hook."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[6]
spec = importlib.util.spec_from_file_location(
    "guard_mcp_test", ROOT / ".claude/skills/elims-factory/skills/shared/hooks/guard_mcp.py"
)
assert spec is not None and spec.loader is not None
guard = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = guard
spec.loader.exec_module(guard)


@pytest.mark.parametrize(
    ("tool", "tool_input", "expected"),
    [
        ("mcp__playwright__browser_navigate", {"url": "http://127.0.0.1:4173/instruments"}, None),
        ("mcp__playwright__browser_navigate", {"url": "http://localhost:8000/docs"}, None),
        ("mcp__playwright__browser_navigate", {"url": "http://[::1]:5173/"}, None),
        ("mcp__playwright__browser_navigate", {"url": "https://example.com"}, "deny"),
        ("mcp__playwright__browser_navigate", {"url": "http://localhost.evil.com/"}, "deny"),
        ("mcp__playwright__browser_navigate", {"url": "file:///etc/passwd"}, "deny"),
        ("mcp__playwright__browser_navigate", {"url": "http://192.168.1.10/"}, "deny"),
        ("mcp__playwright__browser_tabs", {"action": "new", "url": "https://attacker.test"}, "deny"),
        ("mcp__playwright__browser_click", {"element": "Save", "ref": "e12"}, None),
        ("mcp__kicad__get_board_info", {}, None),
        ("mcp__kicad__list_nets", {}, None),
        ("mcp__kicad__route_board", {}, "ask"),
        ("mcp__github__create_issue", {"title": "x"}, "ask"),
        ("Bash", {"command": "ls"}, None),
    ],
)
def test_mcp_policy(tool: str, tool_input: dict[str, object], expected: str | None) -> None:
    decision = guard.evaluate(tool, tool_input)
    assert (decision[0] if decision else None) == expected


def test_project_settings_and_servers() -> None:
    settings = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
    matchers = [entry["matcher"] for entry in settings["hooks"]["PreToolUse"]]
    assert "mcp__.*" in matchers
    servers = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
    assert set(servers) == {"playwright"}
    args = servers["playwright"]["args"]
    assert "@playwright/mcp@0.0.86" in args and "--headless" in args and "--isolated" in args
