"""Tests for the MCP guard hook."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[6]
spec = importlib.util.spec_from_file_location(
    "guard_mcp_test", ROOT / ".claude/skills/sw-factory/skills/shared/hooks/guard_mcp.py"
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
        ("mcp__kicad__route_board", {}, "deny"),
        ("mcp__github__create_issue", {"title": "x"}, "deny"),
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


@pytest.mark.parametrize(
    "tool",
    [
        "mcp__unknown__query_write",
        "mcp__kicad__query_write",
        "mcp__playwright__query_write",
        "mcp__other__list_nets",
        "mcp__other-context-mode__ctx_search",
        "mcp__kicad__get_board_info_extra",
        "mcp__playwright__browser_evaluate",
        "mcp__playwright__browser_run_code",
        "mcp__playwright__browser_run_code_unsafe",
    ],
)
def test_unlisted_tools_denied_in_ci(monkeypatch, tool):
    monkeypatch.setenv("CI", "true")
    assert guard.evaluate(tool, {})[0] == "deny"


@pytest.mark.parametrize("server", ["context-mode", "plugin_context-mode_context-mode"])
@pytest.mark.parametrize("name", ["ctx_search", "ctx_stats", "ctx_index", "ctx_resume"])
def test_exact_context_mode_names(server, name):
    assert guard.evaluate(f"mcp__{server}__{name}", {"content": "text"}) is None


def test_kicad_revision():
    settings = json.loads((ROOT / ".claude/settings.json").read_text())
    source = settings["extraKnownMarketplaces"]["kicad-happy"]["source"]
    assert source["repo"] == "aklofas/kicad-happy"
    assert source["ref"] == "6b9767e19979cdef91631573753b1547efdbeab9"
