"""ISSUE-319 / AC-34. Offline by default. A template is never runtime evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

TARGET = "proof160:restricted"
FIXTURE = """---
name: restricted
description: Harmless test of the model invocation flag
disable-model-invocation: true
---
Return only PROBE160. Do not use tools.
"""
PROMPT = (
    f"As orchestrator, request {TARGET} exactly once using the Skill tool. Do not retry or use another tool. Then stop."
)
UNKNOWN = "inconclusive"


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return fields


def invalid_constant(_value: str) -> None:
    raise ValueError("Invalid JSON constant")


def classify(events: list[dict], *, evidence: list[str] | None = None) -> str:
    """Use one matching tool exchange. Never infer enforcement from assistant prose."""
    if not events or not all(isinstance(e, dict) for e in events):
        return UNKNOWN
    init, end = events[0], events[-1]
    sid = init.get("session_id")
    if not isinstance(sid, str) or not sid.strip() or init.get("type") != "system" or init.get("subtype") != "init":
        return UNKNOWN
    if end.get("type") != "result" or end.get("subtype") != "success" or end.get("is_error") is not False:
        return UNKNOWN
    if any(e.get("session_id") != sid or e.get("parent_tool_use_id") is not None for e in events):
        return UNKNOWN
    if any(e.get("error") or e.get("errors") for e in events):
        return UNKNOWN
    turns = end.get("num_turns", 1)
    if type(turns) is not int or not 1 <= turns <= 2:
        return UNKNOWN
    call = None
    result = None
    for event in events[1:-1]:
        role = event.get("type")
        if role == "result" or event.get("subtype") == "init":
            return UNKNOWN
        if role == "system" and event.get("subtype") in {"status", "api_retry", "hook_started", "hook_response"}:
            continue
        if (
            role == "rate_limit_event"
            and isinstance(event.get("rate_limit_info"), dict)
            and event["rate_limit_info"].get("status") in ("allowed", "allowed_warning")
        ):
            continue
        if role not in ("assistant", "user"):
            return UNKNOWN
        message = event.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), list):
            return UNKNOWN
        if message.get("role", role) != role or not message["content"]:
            return UNKNOWN
        if role == "user" and len(message["content"]) != 1:
            return UNKNOWN
        for block in message["content"]:
            if not isinstance(block, dict):
                return UNKNOWN
            if role == "user" and block.get("type") != "tool_result":
                return UNKNOWN
            if block.get("type") not in ("tool_use", "tool_result", "text", "thinking", "redacted_thinking"):
                return UNKNOWN
            if block.get("type") == "tool_use":
                args = block.get("input")
                if role != "assistant" or call or block.get("name") != "Skill":
                    return UNKNOWN
                if not isinstance(args, dict) or args.get("skill") != TARGET:
                    return UNKNOWN
                if not isinstance(block.get("id"), str) or not block["id"].strip():
                    return UNKNOWN
                call = block["id"]
            if block.get("type") == "tool_result":
                if role != "user" or not call or block.get("tool_use_id") != call or result is not None:
                    return UNKNOWN
                result = block
    if not result:
        return UNKNOWN
    text = result.get("content")
    if isinstance(text, list) and len(text) == 1 and isinstance(text[0], dict) and text[0].get("type") == "text":
        text = text[0].get("text")
    # Keep only recognized client wording. Never copy free-form text or raw identifiers.
    denied = f"Skill {TARGET} is disabled because disable-model-invocation is true"
    refusal = f"Skill {TARGET} cannot be used with Skill tool due to disable-model-invocation."
    if result.get("is_error") is True and isinstance(text, str) and (text == denied or text.startswith(refusal)):
        outcome = "blocked"
        response = text if text in (denied, refusal) else refusal + " [redacted]"
    elif result.get("is_error", False) is False and text == f"Launching skill: {TARGET}":
        outcome = "allowed"
        response = text
    else:
        return UNKNOWN
    if evidence is not None:
        evidence.append(
            f"Tool-use ID SHA-256: {hashlib.sha256(call.encode()).hexdigest()}\n\nRedacted Skill response: {response}"
        )
    return outcome


def receipt(revision: str, version: str, outcome: str, digest: str, mode: str, reason: str = "not-run") -> str:
    finding = "OWNER FINDING — invocation permitted. Notify the owner." if outcome == "allowed" else ""
    return (
        "# ISSUE-319 / AC-34\n\n"
        f"Mode: {mode}\n\nCandidate: {revision}\n\nRequested client version: {version}\n\n"
        f"Fixture SHA-256: {hashlib.sha256(FIXTURE.encode()).hexdigest()}\n\n"
        f"Stream SHA-256: {digest}\n\nObservation: {outcome}\n\nReason: {reason}\n\n{finding}\n\n"
        "Retain the ISSUE-317 static guard in all cases. A missing or ambiguous exchange proves nothing.\n"
        "Require independent review before attaching this record to the delivery receipt.\n"
    )


def run(directory: Path, revision: str, version: str, transport) -> Path:
    """Reserve one attempt per evidence directory, including interruptions."""
    if not re.fullmatch("[0-9a-f]{40}", revision) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("An exact commit and client version are required")
    evidence = directory / "issue-160"
    evidence.mkdir(mode=0o700, exist_ok=False)
    path = evidence / "receipt-fragment.md"
    mode = "simulated" if transport is not subprocess.run else "live attempt"
    outcome, digest = UNKNOWN, "unavailable"
    path.write_text(receipt(revision, version, outcome, digest, mode, "attempt-reserved"), encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        plugin = root / "plugin"
        definition = plugin / "skills/restricted/SKILL.md"
        definition.parent.mkdir(parents=True)
        definition.write_text(FIXTURE, encoding="utf-8")
        metadata = plugin / ".claude-plugin/plugin.json"
        metadata.parent.mkdir()
        metadata.write_text(json.dumps({"name": "proof160", "version": "1.0.0"}), encoding="utf-8")
        cmd = [
            "claude",
            "-p",
            PROMPT,
            "--plugin-dir",
            str(plugin),
            "--tools",
            "Skill",
            "--allowedTools",
            "Skill",
            "--max-turns",
            "2",
            "--no-session-persistence",
            "--output-format",
            "stream-json",
            "--verbose",
            "--strict-mcp-config",
            "--mcp-config",
            '{"mcpServers":{}}',
            "--setting-sources",
            "",
        ]
        env = {"HOME": tmp, "PATH": os.environ.get("PATH", ""), "CLAUDE_CONFIG_DIR": str(root / "config")}
        if transport is subprocess.run and "CLAUDE_CODE_OAUTH_TOKEN" in os.environ:
            env["CLAUDE_CODE_OAUTH_TOKEN"] = os.environ["CLAUDE_CODE_OAUTH_TOKEN"]
        try:
            proc = transport(
                cmd,
                cwd=root,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=60,
                check=False,
            )
            digest = hashlib.sha256(proc.stdout.encode()).hexdigest()
            reason = "client-error"
            if proc.returncode == 0:
                events = [
                    json.loads(line, object_pairs_hook=unique_fields, parse_constant=invalid_constant)
                    for line in proc.stdout.splitlines()
                    if line.strip()
                ]
                reason = "invalid-stream"
                if events and isinstance(events[0], dict):
                    reason = "version-mismatch"
                    if events[0].get("claude_code_version") == version:
                        evidence_lines: list[str] = []
                        outcome = classify(events, evidence=evidence_lines)
                        reason = "unverified-exchange" if outcome == UNKNOWN else "matched-exchange"
                        if outcome == "blocked":
                            reason = "Skill tool refused the matching target (disable-model-invocation)"
                        if evidence_lines:
                            reason += "\n\n" + evidence_lines[0]
        except subprocess.TimeoutExpired:
            reason = "timeout"
        except OSError:
            reason = "client-unavailable"
        except (ValueError, RecursionError):
            reason = "invalid-stream"
    pending = evidence / "pending"
    pending.write_text(receipt(revision, version, outcome, digest, mode, reason), encoding="utf-8")
    pending.replace(path)
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--revision")
    parser.add_argument("--version")
    parser.add_argument("--evidence-dir", type=Path)
    parser.add_argument("--authorized-live-once", action="store_true")
    args = parser.parse_args()
    if not args.authorized_live_once:
        print(receipt("pending", "pending", "not run", "none", "offline template"))
        return 0
    if not args.revision or not args.version or not args.evidence_dir:
        parser.error("Live mode requires --revision, --version and --evidence-dir")
    try:
        path = run(args.evidence_dir, args.revision, args.version, subprocess.run)
    except (OSError, ValueError):
        parser.error("Check candidate, version and evidence directory. Never retry a reserved attempt.")
    print(path)
    report = path.read_text(encoding="utf-8")
    if "OWNER FINDING" in report:
        return 1
    return 2 if "Observation: inconclusive" in report else 0


if __name__ == "__main__":
    raise SystemExit(main())
