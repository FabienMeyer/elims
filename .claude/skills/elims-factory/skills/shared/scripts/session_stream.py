"""Read the text that agents wrote in a Claude Code ``stream-json`` session log.

Reviewers report follow-ups and learning observations in fenced blocks. The
runner collects these blocks from the whole session log, so that a subagent
report counts even when the orchestrator does not copy it. The log also holds
the output of every tool that the agents ran, such as a rule file that an agent
printed with ``Bash`` or opened with ``Read``. That output is not a report: a
template example in a rule file must not become a GitHub issue or a lesson.

``authored_strings`` therefore skips the result of each tool that is known and
is not an agent tool. The result of an agent tool is a subagent report, and it
stays. A tool result whose tool is not in the log also stays, so that no report
is lost.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from typing import Any

AGENT_TOOLS = frozenset({"Agent", "Task"})


def strings(value: Any) -> Iterable[str]:
    """Yield every string in a decoded JSON value."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def _without_tool_output(event: dict[str, Any], tools: dict[str, str]) -> dict[str, Any]:
    message = event.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, list):
        return event
    kept = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "tool_result":
            tool = tools.get(str(block.get("tool_use_id")))
            if tool is not None and tool not in AGENT_TOOLS:
                continue
        kept.append(block)
    has_tool_result = any(isinstance(block, dict) and block.get("type") == "tool_result" for block in content)
    # ``tool_use_result`` repeats the raw tool output; the kept blocks already carry an agent report.
    trimmed = {key: value for key, value in event.items() if not (has_tool_result and key == "tool_use_result")}
    trimmed["message"] = {**message, "content": kept}
    return trimmed


def authored_strings(stream: str) -> Iterator[str]:
    """Yield the strings of a session log, without the output of tools that are not agents."""
    tools: dict[str, str] = {}
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            yield line
            continue
        if not isinstance(event, dict):
            yield from strings(event)
            continue
        if event.get("type") == "assistant":
            message = event.get("message")
            for block in (message.get("content") or []) if isinstance(message, dict) else []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    tools[str(block.get("id"))] = str(block.get("name"))
        elif event.get("type") == "user":
            event = _without_tool_output(event, tools)
        yield from strings(event)
