"""Filter exact MCP server/tool pairs before use.

Only reviewed local browser operations, KiCad reads and Context Mode
lookups are available. The trusted job split remains the security boundary.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
PLAYWRIGHT_TOOLS = frozenset(
    {
        "browser_navigate",
        "browser_navigate_back",
        "browser_click",
        "browser_snapshot",
        "browser_tabs",
        "browser_close",
        "browser_console_messages",
        "browser_network_requests",
        "browser_take_screenshot",
        "browser_wait_for",
        "browser_type",
        "browser_press_key",
        "browser_fill_form",
        "browser_select_option",
        "browser_hover",
        "browser_drag",
        "browser_resize",
        "browser_handle_dialog",
    }
)
KICAD_TOOLS = frozenset({"get_board_info", "list_nets"})
CONTEXT_SERVERS = frozenset({"context-mode", "plugin_context-mode_context-mode"})
SECRET_PATH = re.compile(
    r"(^|[\\/])(\.env(\.|$)|secrets([\\/]|$)|\.git([\\/]|$)|settings\.local\.json$)|\.(pem|key|p12|pfx)$",
    re.IGNORECASE,
)
CONTEXT_MODE_ALLOWED = frozenset({"ctx_index", "ctx_search", "ctx_resume", "ctx_stats"})
URL_KEYS = ("url", "href")

Decision = tuple[str, str]


def local_url(value: str) -> bool:
    try:
        parts = urlsplit(value.strip())
        return parts.scheme in {"http", "https"} and parts.username is None and (parts.hostname or "") in LOCAL_HOSTS
    except ValueError:
        return False


def urls(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in URL_KEYS and isinstance(item, str):
                found.append(item)
            else:
                found.extend(urls(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(urls(item))
    return found


def context_mode_decision(name: str, tool_input: Any) -> Decision | None:
    if name not in CONTEXT_MODE_ALLOWED:
        return "deny", f"Context Mode `{name}` runs code, uses the network, or deletes data. Only index and search run."
    if name != "ctx_index":
        return None
    path = str(tool_input.get("path") or "")
    if tool_input.get("url"):
        return "deny", "Context Mode may index only local files and text, not a URL."
    if SECRET_PATH.search(path):
        return "deny", "Context Mode may not index secret files such as `.env`, `secrets/`, `.git/`, or keys."
    if path and (Path(os.environ.get("CLAUDE_PROJECT_DIR") or ".") / path).is_dir():
        return "deny", "Context Mode may index one file at a time, not a folder, so no secret file is swept in."
    return None


def evaluate(tool: str, tool_input: Any) -> Decision | None:
    if not tool.startswith("mcp__"):
        return None
    if not isinstance(tool_input, dict):
        return "deny", "Malformed MCP input."
    server, _, name = tool[5:].partition("__")
    if server in CONTEXT_SERVERS:
        return context_mode_decision(name, tool_input)
    if server == "kicad" and name in KICAD_TOOLS:
        return None
    if server == "playwright" and name in PLAYWRIGHT_TOOLS:
        if not isinstance(tool_input, dict) or (
            name == "browser_navigate" and not isinstance(tool_input.get("url"), str)
        ):
            return "deny", "Invalid Playwright input."
        if any(not local_url(url) for url in urls(tool_input)):
            return "deny", "Playwright MCP may only open the local app."
        return None
    return "deny", "This MCP server and tool pair is outside the reviewed allowlist."


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    decision = evaluate(str(payload.get("tool_name") or ""), payload.get("tool_input") or {})
    if decision is None:
        return 0
    verdict, reason = decision
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": verdict,
                    "permissionDecisionReason": f"ELIMS MCP guard: {reason}",
                }
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
