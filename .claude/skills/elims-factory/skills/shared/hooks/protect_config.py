"""PreToolUse hook that stops Claude from weakening lint, type, and coverage settings.

Agents sometimes change a checker's configuration to make a failing check pass
instead of fixing the code. This hook blocks an Edit, MultiEdit, or Write that
changes such a configuration in an existing file:

- dedicated configuration files, such as ``biome.json`` or ``ruff.toml``;
- the ``[tool.ruff]``, ``[tool.mypy]``, and ``[tool.coverage.report]`` tables
  of a ``pyproject.toml``. Other edits to ``pyproject.toml``, such as
  dependency changes, new test paths, or new coverage sources, stay allowed.

Creating a new file is allowed. A human who wants Claude to change one of these
settings starts the session with ``ELIMS_ALLOW_CONFIG_EDITS=1``.

Adapted from the ``config-protection`` hook of everything-claude-code (MIT).
"""

from __future__ import annotations

import json
import os
import sys
import tomllib
from pathlib import Path
from typing import Any

PROTECTED_NAMES = frozenset(
    {
        "biome.json",
        "biome.jsonc",
        ".biome.json",
        ".biome.jsonc",
        "ruff.toml",
        ".ruff.toml",
        "mypy.ini",
        ".mypy.ini",
        ".coveragerc",
    }
)
PROTECTED_TOOL_TABLES = (("ruff",), ("mypy",), ("coverage", "report"))
OVERRIDE = "ELIMS_ALLOW_CONFIG_EDITS"


def apply_edit(text: str, old: str, new: str, replace_all: bool) -> str | None:
    if not old or old not in text:
        return None
    return text.replace(old, new) if replace_all else text.replace(old, new, 1)


def resulting_text(tool_name: str, tool_input: dict[str, Any], current: str) -> str | None:
    """Return the file text after the tool runs, or None when it cannot be computed."""
    if tool_name == "Write":
        content = tool_input.get("content")
        return content if isinstance(content, str) else None
    if tool_name == "Edit":
        edits: list[Any] = [tool_input]
    elif tool_name == "MultiEdit":
        raw = tool_input.get("edits")
        edits = raw if isinstance(raw, list) else []
    else:
        return None
    text: str | None = current
    for edit in edits:
        if text is None or not isinstance(edit, dict):
            return None
        old, new = edit.get("old_string"), edit.get("new_string")
        if not isinstance(old, str) or not isinstance(new, str):
            return None
        text = apply_edit(text, old, new, bool(edit.get("replace_all")))
    return text


def table(data: Any, keys: tuple[str, ...]) -> Any:
    for key in keys:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def tool_tables(text: str) -> dict[str, Any] | None:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None
    return {".".join(("tool", *keys)): table(data, ("tool", *keys)) for keys in PROTECTED_TOOL_TABLES}


def violation(path: Path, tool_name: str, tool_input: dict[str, Any]) -> str | None:
    """Return the reason to block the call, or None to allow it."""
    if not path.is_file():
        return None
    if path.name in PROTECTED_NAMES:
        return f"{path.name} configures a checker"
    if path.name != "pyproject.toml":
        return None
    current = path.read_text(encoding="utf-8")
    after = resulting_text(tool_name, tool_input, current)
    if after is None:
        return None
    before_tables, after_tables = tool_tables(current), tool_tables(after)
    if before_tables is None or after_tables is None:
        return None
    changed = [f"[{name}]" for name in before_tables if before_tables[name] != after_tables[name]]
    return f"the change edits {', '.join(changed)} in pyproject.toml" if changed else None


def main() -> int:
    if os.environ.get(OVERRIDE) == "1":
        return 0
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    if not isinstance(payload, dict):
        return 0
    tool_name = payload.get("tool_name")
    tool_input = payload.get("tool_input")
    if not isinstance(tool_name, str) or not isinstance(tool_input, dict):
        return 0
    raw = tool_input.get("file_path")
    if not isinstance(raw, str):
        return 0
    reason = violation(Path(raw), tool_name, tool_input)
    if reason is None:
        return 0
    print(
        f"Blocked: {reason}. Fix the code so the check passes instead of changing the check. "
        f"If the setting itself is wrong, stop and ask the human; they can allow the edit by "
        f"starting the session with {OVERRIDE}=1.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
