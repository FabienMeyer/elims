"""Measure what one Claude Code session used, from its ``stream-json`` log.

The AFK runners call ``session_usage`` after each headless session. The weekly
factory report and the benchmark harness read the same fields, so all three
agree on one definition of tokens, cost, and AI calls.

Definitions
-----------
* ``uncached_input_tokens``: input tokens that were neither written to nor read
  from the prompt cache.
* ``cache_creation_tokens`` and ``cache_read_tokens``: prompt-cache writes and
  reads.
* ``api_equivalent_cost_usd``: the cost that Claude Code reports
  (``total_cost_usd``). It is what the same tokens would cost on the API. On a
  Claude subscription nobody is billed this amount; it is a comparable measure
  of plan consumption, not an invoice. ``None`` means that the session did not
  report a cost, which is different from a cost of zero.
* ``billing``: ``api`` when the session authenticates with an API key,
  ``subscription`` when it uses a Claude Code OAuth token, else ``unknown``.
  Claude Code does not expose the share of the subscription limit that a
  session used, so no field claims it.
* ``weighted_tokens``: a cost proxy for records without a reported cost. Each
  token kind counts with its relative API price (input 1, cache write 1.25,
  cache read 0.1, output 5). It ranks chapters; it is not a price.
* ``ai_calls``: the skills and subagents that the session started, counted from
  the ``Skill``, ``Agent``, and ``Task`` tool calls in the log.

Historical records (schema 1) carry only ``input_tokens`` (uncached input plus
cache writes), ``cached_tokens``, ``output_tokens``, and sometimes ``cost_usd``.
``normalized`` maps them to the same fields, so old and new records aggregate
together.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

SCHEMA = 2
WEIGHTS = {"uncached_input_tokens": 1.0, "cache_creation_tokens": 1.25, "cache_read_tokens": 0.1, "output_tokens": 5.0}
AGENT_TOOLS = frozenset({"Agent", "Task"})
FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---", re.DOTALL)


def _int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _events(stream: str) -> list[dict[str, Any]]:
    events = []
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def billing_mode(env: Mapping[str, str] | None = None) -> str:
    """Return how the session is billed, from the credentials in its environment."""
    env = os.environ if env is None else env
    if env.get("ANTHROPIC_API_KEY"):
        return "api"
    if env.get("CLAUDE_CODE_OAUTH_TOKEN"):
        return "subscription"
    return "unknown"


def skill_calls(stream: str) -> Counter[str]:
    """Count the skills and subagents that a session started."""
    calls: Counter[str] = Counter()
    for event in _events(stream):
        message = event.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if event.get("type") != "assistant" or not isinstance(content, list):
            continue
        for item in content:
            if not isinstance(item, dict) or item.get("type") != "tool_use":
                continue
            raw = item.get("input")
            data: dict[str, Any] = raw if isinstance(raw, dict) else {}
            if item.get("name") == "Skill":
                name = str(data.get("skill") or data.get("command") or "unknown").lstrip("/")
                # Runner sessions load the factory with --plugin-dir, so skills arrive as ``sw-factory:<name>``.
                calls[f"skill:{(name.split() or ['unknown'])[0].split(':')[-1]}"] += 1
            elif item.get("name") in AGENT_TOOLS:
                calls[f"agent:{data.get('subagent_type') or 'general-purpose'}"] += 1
    return calls


def _label(value: Any, fallback: str = "unknown") -> str:
    return value if isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_.:/-]{1,128}", value) else fallback


def _stamp(event: dict[str, Any], index: int) -> Any:
    stamp = event.get("timestamp")
    if type(stamp) in (int, float) or (isinstance(stamp, str) and re.fullmatch(r"[0-9T:.+Z-]{1,40}", stamp)):
        return stamp
    return f"event:{index}"


def _digest(block: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(block, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _agents(events: list[dict[str, Any]], command: str) -> list[dict[str, Any]]:
    """Join Agent/Task tool calls to their nested assistant messages and results."""
    root = {
        "id": "root",
        "parent": None,
        "skill": _label(command.lstrip("/"), "session"),
        "model": "unknown",
        "start": _stamp(events[0], 1),
        "end": None,
        "status": "incomplete",
        "evidence_hashes": [],
    }
    agents = {"root": root}
    for index, event in enumerate(events, 1):
        kind = event.get("type")
        stamp = _stamp(event, index)
        if kind == "result":
            failed = event.get("is_error") or str(event.get("subtype", "")).startswith("error")
            root.update(end=stamp, status="failed" if failed else "completed", evidence_hashes=[_digest(event)])
            continue
        message = event.get("message")
        if not isinstance(message, dict):
            continue
        parent = _label(event.get("parent_tool_use_id"), "root")
        if kind == "assistant" and parent in agents and message.get("model"):
            agents[parent]["model"] = _label(message["model"])
        content = message.get("content")
        if not isinstance(content, list):
            continue
        for offset, item in enumerate(content):
            if not isinstance(item, dict):
                continue
            if kind == "assistant" and item.get("type") == "tool_use" and str(item.get("name")) in AGENT_TOOLS:
                key = _label(item.get("id"), f"call:{index}:{offset}")
                data = item.get("input")
                if not isinstance(data, dict):
                    data = {}
                agents.setdefault(
                    key,
                    {
                        "id": key,
                        "parent": parent,
                        "skill": _label(data.get("subagent_type"), "general-purpose"),
                        "model": _label(data.get("model")),
                        "start": stamp,
                        "end": None,
                        "status": "incomplete",
                        "evidence_hashes": [_digest(item)],
                    },
                )
            elif kind == "user" and item.get("type") == "tool_result":
                key = _label(item.get("tool_use_id"), "")
                if key in agents and key != "root":
                    agent = agents[key]
                    agent.update(end=stamp, status="failed" if item.get("is_error") else "completed")
                    agent["evidence_hashes"].append(_digest(item))
    return list(agents.values())


def session_usage(stream: str, *, command: str = "") -> dict[str, Any]:
    """Return the usage fields of the session's ``result`` event, or an empty dict without one."""
    events = _events(stream)
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    if result is None:
        return {}
    usage = result.get("usage") or {}
    metrics: dict[str, Any] = {
        "duration_s": round(float(result.get("duration_ms") or 0) / 1000),
        "api_duration_s": round(float(result.get("duration_api_ms") or 0) / 1000),
        "turns": _int(result.get("num_turns")),
        "uncached_input_tokens": _int(usage.get("input_tokens")),
        "cache_creation_tokens": _int(usage.get("cache_creation_input_tokens")),
        "cache_read_tokens": _int(usage.get("cache_read_input_tokens")),
        "output_tokens": _int(usage.get("output_tokens")),
    }
    # Schema 1 names, kept so that older readers keep working.
    metrics["input_tokens"] = metrics["uncached_input_tokens"] + metrics["cache_creation_tokens"]
    metrics["cached_tokens"] = metrics["cache_read_tokens"]
    cost = result.get("total_cost_usd")
    metrics["api_equivalent_cost_usd"] = None if cost is None else round(float(cost), 4)
    models = result.get("modelUsage")
    if isinstance(models, dict) and models:
        metrics["models"] = {
            str(name): {
                "uncached_input_tokens": _int(entry.get("inputTokens")),
                "cache_creation_tokens": _int(entry.get("cacheCreationInputTokens")),
                "cache_read_tokens": _int(entry.get("cacheReadInputTokens")),
                "output_tokens": _int(entry.get("outputTokens")),
                "api_equivalent_cost_usd": None if entry.get("costUSD") is None else round(float(entry["costUSD"]), 4),
            }
            for name, entry in sorted(models.items())
            if isinstance(entry, dict)
        }
    denials = result.get("permission_denials")
    metrics["permission_denials"] = len(denials) if isinstance(denials, list) else _int(denials)
    metrics["api_retries"] = sum(e.get("type") == "system" and e.get("subtype") == "api_retry" for e in events)
    metrics["agents"] = _agents(events, command)
    calls = skill_calls(stream)
    if calls:
        metrics["ai_calls"] = dict(sorted(calls.items()))
    return metrics


def skill_settings(skills_dir: Path, name: str) -> dict[str, str]:
    """Return the ``model`` and ``effort`` that a skill's frontmatter declares (``default`` when absent)."""
    for path in sorted(skills_dir.glob("*/SKILL.md")):
        match = FRONTMATTER.match(path.read_text(encoding="utf-8"))
        if not match:
            continue
        fields = dict(
            (key.strip(), value.strip().strip("\"'"))
            for key, _, value in (line.partition(":") for line in match.group(1).splitlines())
            if value
        )
        if fields.get("name") == name.lstrip("/"):
            return {"model": fields.get("model", "default"), "effort": fields.get("effort", "default")}
    return {"model": "default", "effort": "default"}


def effective_effort(declared: str, env: Mapping[str, str] | None = None) -> str:
    """``CLAUDE_CODE_EFFORT_LEVEL`` overrides every skill level (Claude Code model configuration)."""
    env = os.environ if env is None else env
    return env.get("CLAUDE_CODE_EFFORT_LEVEL") or declared


def normalized(chapter: Mapping[str, Any]) -> dict[str, Any]:
    """Map a schema 1 or schema 2 chapter record to the schema 2 usage fields."""
    record = dict(chapter)
    if "uncached_input_tokens" not in record:
        record["uncached_input_tokens"] = _int(record.get("input_tokens"))
        record["cache_creation_tokens"] = 0
        record["cache_read_tokens"] = _int(record.get("cached_tokens"))
    if "api_equivalent_cost_usd" not in record:
        legacy = record.get("cost_usd")
        record["api_equivalent_cost_usd"] = None if legacy is None else float(legacy)
    record.setdefault("output_tokens", 0)
    return record


def weighted_tokens(chapter: Mapping[str, Any]) -> float:
    record = normalized(chapter)
    return sum(_int(record.get(key)) * weight for key, weight in WEIGHTS.items())


def observed_models(stream: str) -> list[str]:
    """Keep observed assistant and usage model IDs separate from requested aliases."""
    names = set()
    for event in _events(stream):
        message = event.get("message")
        if event.get("type") == "assistant" and isinstance(message, dict):
            names.add(message.get("model") if isinstance(message.get("model"), str) else "")
        usage = event.get("modelUsage")
        if event.get("type") == "result" and isinstance(usage, dict):
            names.update(usage)
    return sorted(name for name in names if re.fullmatch(r"[a-zA-Z0-9._:/-]{1,160}", name))
