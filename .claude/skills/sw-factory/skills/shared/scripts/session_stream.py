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
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import redact

AGENT_TOOLS = frozenset({"Agent", "Task"})


def _delta_blocks(events: dict[int, Any]) -> Iterator[list[tuple[int, dict[str, Any]]]]:
    """Collect fragments of a single content block, including interleaved subagents."""
    pending: dict[tuple[str, str], list[tuple[int, dict[str, Any]]]] = {}
    for row, record in events.items():
        if not isinstance(record, dict):
            continue
        event = record.get("event", record)
        if not isinstance(event, dict):
            continue
        block = str(record.get("parent_tool_use_id")), str(event.get("index"))
        if event.get("type") in ("content_block_start", "content_block_stop"):
            if block in pending:
                yield pending.pop(block)
        elif isinstance(delta := event.get("delta"), dict):
            pending.setdefault(block, []).append((row, delta))
    yield from pending.values()


def _mask_deltas(events: dict[int, Any], secrets: set[str]) -> set[int]:
    """Sanitize each field as a whole, including JSON escapes spanning multiple deltas."""
    changed: set[int] = set()
    for block in _delta_blocks(events):
        for field in ("text", "partial_json", "thinking"):
            chunks = [(row, delta) for row, delta in block if isinstance(delta.get(field), str)]
            if len(chunks) < 2:
                continue
            joined = "".join(delta[field] for _, delta in chunks)
            clean = redact.data(joined, secrets)
            if clean == joined:
                continue
            # Keep the events and their metadata. Store the cleaned field once to avoid splitting a mask.
            for i, (row, delta) in enumerate(chunks):
                delta[field] = clean if i == 0 else ""
                changed.add(row)
    return changed


def redact_stream(stream: str) -> str:
    """Scrub a session before writing its JSON lines, keeping untouched lines verbatim."""
    secrets = redact.known_values()
    lines = stream.split("\n")
    events: dict[int, Any] = {}
    for row, line in enumerate(lines):
        try:
            events[row] = json.loads(line)
        except json.JSONDecodeError:
            lines[row] = redact.text(line, secrets)
    changed = _mask_deltas(events, secrets)
    for row, event in events.items():
        clean = redact.data(event, secrets)
        if row in changed or clean != event:
            lines[row] = json.dumps(clean) + ("\r" if lines[row].endswith("\r") else "")
    return "\n".join(lines)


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
    if not isinstance(message, dict):
        return event
    content = message.get("content")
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
