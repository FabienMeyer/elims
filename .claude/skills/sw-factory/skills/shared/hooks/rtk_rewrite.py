"""Optional PreToolUse hook that compacts reviewed read-only commands with RTK.

Off unless ``ELIMS_RTK=1``. When it is on and the pinned ``rtk`` executable is
installed, the hook prefixes a reviewed read-only command (for example
``git status`` or ``uv run ruff check backend``) with ``rtk``. RTK runs the
same program with the same arguments, passes its exit code through, and prints
a compact form of its output.

The hook never approves or denies a call. It returns only ``updatedInput``, so
the permission rules, the gate guard, and the MCP guard decide as before. The
rewrite inserts one word before the program, so a guard decision on the
original command holds for the new one. Any error, missing executable, other
version, or command outside the list keeps the original command.

See ``external_tools.py`` and ``docs/operations/external-token-tools.md``.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

SHARED = Path(__file__).resolve().parents[1]
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

import external_tools  # noqa: E402


def decide(payload: dict[str, Any], environ: dict[str, str] | None = None) -> dict[str, Any] | None:
    """Return the hook output for one tool call, or None to keep the call unchanged."""
    env = environ if environ is not None else dict(os.environ)
    if not external_tools.enabled(external_tools.RTK_SWITCH, env):
        return None
    if payload.get("tool_name") != "Bash":
        return None
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
        return None
    root = Path(env.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or Path.cwd())
    result = external_tools.rtk_rewrite(tool_input["command"], root, env)
    if result.command is None or result.command == tool_input["command"]:
        return None
    updated = {**tool_input, "command": result.command}
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": updated}}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        output = decide(payload) if isinstance(payload, dict) else None
    except Exception:  # The hook must never break a tool call; the original command runs.
        return 0
    if output is not None:
        print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
