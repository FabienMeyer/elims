"""PreToolUse guard for MCP tools.

The gate guard inspects shell commands only, so MCP tools need their own check:

- Playwright MCP (``mcp__playwright__*``) may only open the local ELIMS app:
  ``localhost``, ``127.0.0.1``, or ``[::1]`` over http or https. Its
  ``--allowed-origins`` option is not a security boundary, so this hook is the
  boundary. A navigation elsewhere is denied: third-party pages can carry
  prompt injection, and an open browser could be pointed at internal services.
- Context Mode (optional, ``ELIMS_CONTEXT_MODE=1``, see ``external_tools.py``):
  only ``ctx_index`` on a local path or text, ``ctx_search``, ``ctx_resume``,
  and ``ctx_stats`` run. A tool that runs code, fetches a URL, upgrades, or
  deletes is denied, under any server name, because it would bypass the shell
  gate guard or send data off the machine.
- Any other MCP server: tools that only read (``get``, ``list``, ``read``,
  ``search``, ``view``, ``find``, ``query``, ``describe``, ``show``, ``check``)
  run normally; any other tool needs explicit human approval. A headless AFK
  run refuses that prompt, so an unreviewed server can never write unattended.

See ``.claude/skills/sw-factory/skills/shared/rules/mcp-servers.md``.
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
READ_ONLY = re.compile(r"^(get|list|read|search|view|find|query|describe|show|check)(_|$)")
PLAYWRIGHT = "mcp__playwright__"
CONTEXT_MODE_TOOL = re.compile(r"^mcp__(?:[^_]|_(?!_))*context-mode(?:[^_]|_(?!_))*__(ctx_[a-z_]+)$")
SECRET_PATH = re.compile(
    r"(^|[\\/])(\.env(\.|$)|secrets([\\/]|$)|\.git([\\/]|$)|settings\.local\.json$)|\.(pem|key|p12|pfx)$",
    re.IGNORECASE,
)
CONTEXT_MODE_ALLOWED = frozenset({"ctx_index", "ctx_search", "ctx_resume", "ctx_stats"})
URL_KEYS = ("url", "href")

Decision = tuple[str, str]


def local_url(value: str) -> bool:
    parts = urlsplit(value.strip())
    return parts.scheme in {"http", "https"} and (parts.hostname or "") in LOCAL_HOSTS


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
    if name != "ctx_index" or not isinstance(tool_input, dict):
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
    if tool.startswith(PLAYWRIGHT):
        outside = [url for url in urls(tool_input) if not local_url(url)]
        if outside:
            return "deny", f"Playwright MCP may only open the local app (localhost); refused {outside[0]!r}."
        return None
    context_mode = CONTEXT_MODE_TOOL.match(tool)
    if context_mode:
        return context_mode_decision(context_mode.group(1), tool_input)
    name = tool.split("__", 2)[-1]
    if READ_ONLY.match(name):
        return None
    return "ask", f"`{tool}` may change state through an MCP server. It needs explicit human approval."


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
