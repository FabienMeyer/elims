"""Check and guard a Claude Code session that runs on a local Ollama model.

``scripts/claude-local.sh`` and ``scripts/claude-local.ps1`` call this script
before they start Claude Code, and the local session settings call it as a hook.
It uses only the standard library, so it behaves the same on Windows, Linux,
and macOS.

    local_model.py preflight --host http://localhost:11434 --model qwen3-coder [--local-only]
    local_model.py guard      # hook: reads the hook event JSON on stdin

``preflight`` fails (exit 1) when Ollama does not answer within the timeout, the
model is not pulled, the model's maximum context is below ``--min-context``, or
a configured context (``num_ctx`` of the model, or the context of the loaded
model) is below it. When Ollama does not expose the configured context, it
warns and passes. With ``--local-only`` it also fails unless the host is a
loopback address, so no prompt can leave the machine.

``guard`` denies factory skills and commands in a local session: the delivery
chapters, reviews, verifiers, and gate commands must run on the Claude models
that their ``SKILL.md`` names. It handles ``UserPromptSubmit`` (a typed
``/name``) and ``PreToolUse`` for the ``Skill`` tool.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

PLUGIN = Path(__file__).resolve().parents[3]
DEFAULT_HOST = "http://localhost:11434"
DEFAULT_MIN_CONTEXT = 65536
FRONTMATTER_NAME = re.compile(r"^name:\s*(\S+)\s*$", re.MULTILINE)


class PreflightError(RuntimeError):
    """The local model cannot serve a Claude Code session safely."""


def normalized_host(host: str) -> str:
    return (host if re.match(r"^https?://", host) else f"http://{host}").rstrip("/")


def is_loopback(host: str) -> bool:
    name = urlparse(normalized_host(host)).hostname or ""
    if name == "localhost":
        return True
    try:
        return ipaddress.ip_address(name).is_loopback
    except ValueError:
        return False


def request(host: str, path: str, payload: dict[str, Any] | None = None, timeout: float = 5.0) -> dict[str, Any]:
    url = normalized_host(host) + path
    data = None if payload is None else json.dumps(payload).encode()
    headers = {"Content-Type": "application/json"} if data else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=timeout) as reply:  # noqa: S310
            body = json.loads(reply.read().decode("utf-8") or "{}")
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        raise PreflightError(f"Ollama does not answer on {normalized_host(host)}{path}: {error}") from error
    return body if isinstance(body, dict) else {}


def model_names(tags: dict[str, Any]) -> set[str]:
    names: set[str] = set()
    for item in tags.get("models") or []:
        name = str(item.get("name") or item.get("model") or "")
        names.add(name)
        if name.endswith(":latest"):
            names.add(name.removesuffix(":latest"))
    return names


def max_context(show: dict[str, Any]) -> int | None:
    info = show.get("model_info") or {}
    values = [int(v) for k, v in info.items() if k.endswith(".context_length") and str(v).isdigit()]
    return max(values) if values else None


def configured_context(show: dict[str, Any], running: dict[str, Any], model: str) -> int | None:
    match = re.search(r"^\s*num_ctx\s+(\d+)", str(show.get("parameters") or ""), re.MULTILINE)
    if match:
        return int(match.group(1))
    for item in running.get("models") or []:
        name = str(item.get("name") or item.get("model") or "")
        if name in {model, f"{model}:latest"} and item.get("context_length"):
            return int(item["context_length"])
    return None


def preflight(host: str, model: str, *, min_context: int, local_only: bool, timeout: float) -> list[str]:
    """Return warnings; raise ``PreflightError`` when the session must not start."""
    if local_only and not is_loopback(host):
        raise PreflightError(f"local-only mode needs a loopback Ollama host, not {host}")
    tags = request(host, "/api/tags", timeout=timeout)
    if model not in model_names(tags):
        raise PreflightError(f"model {model} is not pulled on {normalized_host(host)}; run 'ollama pull {model}'")
    show = request(host, "/api/show", {"model": model}, timeout=timeout)
    warnings: list[str] = []
    largest = max_context(show)
    if largest is not None and largest < min_context:
        raise PreflightError(f"{model} supports at most {largest} tokens of context; Claude Code needs {min_context}")
    try:
        running = request(host, "/api/ps", timeout=timeout)
    except PreflightError:
        running = {}
    configured = configured_context(show, running, model)
    if configured is not None and configured < min_context:
        raise PreflightError(
            f"{model} is configured for {configured} tokens of context; set OLLAMA_CONTEXT_LENGTH={min_context} "
            "before 'ollama serve' or raise num_ctx"
        )
    if configured is None:
        warnings.append(
            f"cannot read the configured context of {model}; make sure OLLAMA_CONTEXT_LENGTH is at least {min_context}"
        )
    return warnings


def factory_names(plugin: Path = PLUGIN) -> set[str]:
    """Names of every factory skill and command, which must not run on a local model."""
    names = {path.stem for path in (plugin / "commands").glob("*.md")}
    for path in (plugin / "skills").glob("*/SKILL.md"):
        match = FRONTMATTER_NAME.search(path.read_text(encoding="utf-8"))
        names.add(match.group(1) if match else path.parent.name)
    return names


def guard(event: dict[str, Any], names: set[str]) -> dict[str, Any] | None:
    """Return the hook decision that blocks a factory skill, or ``None`` to allow."""
    reason = (
        "This session runs on a local model. Factory skills and gate commands run only on the Claude models "
        "that their SKILL.md names. Start them in a normal claude session."
    )
    if event.get("hook_event_name") == "UserPromptSubmit":
        match = re.match(r"\s*/([\w:.-]+)", str(event.get("prompt") or ""))
        name = match.group(1).split(":")[-1] if match else ""
        if name in names:
            return {"decision": "block", "reason": f"/{name} is blocked. {reason}"}
        return None
    if event.get("hook_event_name") == "PreToolUse" and event.get("tool_name") == "Skill":
        data = event.get("tool_input") or {}
        name = str(data.get("skill") or data.get("command") or "").lstrip("/").split(":")[-1].split(" ")[0]
        if name in names:
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": f"Skill {name} is blocked. {reason}",
                }
            }
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("preflight")
    check.add_argument("--host", default=DEFAULT_HOST)
    check.add_argument("--model", required=True)
    check.add_argument("--min-context", type=int, default=DEFAULT_MIN_CONTEXT)
    check.add_argument("--timeout", type=float, default=5.0)
    check.add_argument("--local-only", action="store_true")
    sub.add_parser("guard")
    args = parser.parse_args(argv)
    if args.command == "guard":
        try:
            event = json.loads(sys.stdin.read() or "{}")
        except json.JSONDecodeError:
            event = {}
        decision = guard(event, factory_names())
        if decision:
            print(json.dumps(decision))
        return 0
    try:
        warnings = preflight(
            args.host, args.model, min_context=args.min_context, local_only=args.local_only, timeout=args.timeout
        )
    except PreflightError as error:
        print(f"local model preflight failed: {error}", file=sys.stderr)
        return 1
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
