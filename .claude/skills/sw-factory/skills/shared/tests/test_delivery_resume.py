"""Integration tests for AFK delivery recovery behavior."""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "afk_delivery.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("resume_afk", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


afk = load()


def leaf(root: Path) -> dict[str, object]:
    paths = ["plan.md", "prd.md", "spec.md", "architecture.md"]
    for path in paths:
        (root / path).write_text(path, encoding="utf-8")
    return {
        "issue": 7,
        "local_id": "ISSUE-007",
        "url": "https://github.com/o/r/issues/7",
        "title": "[backend] Add a sample",
        "state": "OPEN",
        "ready": True,
        "risk": "high",
        "workflow_profile": "significant",
        "policy_version": "1.5.0",
        "retry_budget": 3,
        "scope": "backend",
        "type": "feat",
        "branch": "feat/7-backend-add-sample",
        "plan": paths[0],
        "prd": paths[1],
        "specification": paths[2],
        "architecture": paths[3],
    }


def test_terminal_delivery_resumes_without_repeating_chapters(tmp_path: Path) -> None:
    data = leaf(tmp_path)
    args = argparse.Namespace(base="origin/main", permission_mode="auto", max_turns=10)
    first = afk.Runner(root=tmp_path, publish=True, dry_run=True, log_dir=tmp_path / "logs")
    assert afk.deliver(args, first, data, ("owner", 1, "o/r")) == "ready-for-human-acceptance"
    assert sum("claude -p" in line for line in first.log) == 4

    resumed = afk.Runner(root=tmp_path, publish=True, dry_run=True, log_dir=tmp_path / "logs")
    assert afk.deliver(args, resumed, data, ("owner", 1, "o/r")) == "ready-for-human-acceptance"
    assert not any("claude -p" in line for line in resumed.log)
    assert any("resumed terminal outcome" in line for line in resumed.log)


def test_chapter_model_and_session_metrics(monkeypatch: object) -> None:
    import json

    import pytest

    assert isinstance(monkeypatch, pytest.MonkeyPatch)
    monkeypatch.setenv("ELIMS_AFK_MODEL_CH07", "sonnet")
    assert afk.chapter_model("ch07", "opus") == "sonnet"
    assert afk.chapter_model("ch05", "opus") == "opus"
    assert afk.chapter_model("ch05", None) is None
    stream = json.dumps(
        {
            "type": "result",
            "duration_ms": 61500,
            "num_turns": 42,
            "result": "Done.\nROUNDS: 2\nVERDICT: implementation-complete",
            "usage": {
                "input_tokens": 10,
                "cache_creation_input_tokens": 5,
                "cache_read_input_tokens": 900,
                "output_tokens": 70,
            },
            "total_cost_usd": 1.234567,
            "modelUsage": {
                "claude-opus-5-5": {"outputTokens": 50, "costUSD": 1.2},
                "claude-haiku-5-5": {"outputTokens": 20, "costUSD": 0.034567},
            },
        }
    )
    metrics = afk.session_metrics(stream, "ch05", "opus")
    assert metrics.pop("api_retries") == metrics.pop("permission_denials") == 0
    assert metrics.pop("agents")[0]["status"] == "completed"
    assert metrics == {
        "chapter": "ch05",
        "model": "opus",
        "duration_s": 62,
        "api_duration_s": 0,
        "turns": 42,
        "uncached_input_tokens": 10,
        "cache_creation_tokens": 5,
        "cache_read_tokens": 900,
        "output_tokens": 70,
        "input_tokens": 15,
        "cached_tokens": 900,
        "api_equivalent_cost_usd": 1.2346,
        "models": {
            "claude-haiku-5-5": {
                "uncached_input_tokens": 0,
                "cache_creation_tokens": 0,
                "cache_read_tokens": 0,
                "output_tokens": 20,
                "api_equivalent_cost_usd": 0.0346,
            },
            "claude-opus-5-5": {
                "uncached_input_tokens": 0,
                "cache_creation_tokens": 0,
                "cache_read_tokens": 0,
                "output_tokens": 50,
                "api_equivalent_cost_usd": 1.2,
            },
        },
        "rounds": 2,
    }


def test_session_metrics_records_effort_attempt_and_observed_rounds(monkeypatch: object) -> None:
    import json

    import pytest

    assert isinstance(monkeypatch, pytest.MonkeyPatch)
    monkeypatch.delenv("CLAUDE_CODE_EFFORT_LEVEL", raising=False)
    review = {"type": "tool_use", "name": "Skill", "input": {"skill": "sw-factory:code-reviewer", "args": "leaf"}}
    tdd = {"type": "tool_use", "name": "Skill", "input": {"skill": "tdd-engineer"}}
    events = [
        {"type": "assistant", "message": {"content": [tdd]}},
        {"type": "assistant", "message": {"content": [review]}},
        {"type": "assistant", "message": {"content": [review]}},
        {"type": "result", "result": "VERDICT: implementation-complete"},
    ]
    stream = "\n".join(json.dumps(event) for event in events)
    metrics = afk.session_metrics(stream, "ch05", None, command="/implementation-orchestrator", attempt=2)
    assert metrics["orchestrator_model"] == "haiku"
    assert metrics["effort"] == "default"
    assert metrics["attempt"] == 2
    assert metrics["ai_calls"] == {"skill:code-reviewer": 2, "skill:tdd-engineer": 1}
    assert metrics["rounds_observed"] == 1
    assert metrics["api_equivalent_cost_usd"] is None
    monkeypatch.setenv("CLAUDE_CODE_EFFORT_LEVEL", "high")
    assert (
        afk.session_metrics(stream, "ch07", None, command="/technical-documentation-orchestrator")["effort"] == "high"
    )


def test_report_metrics_posts_one_comment(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def execute(command: list[str], cwd: Path) -> object:
        calls.append(command)
        return argparse.Namespace(returncode=0, stdout="", stderr="")

    runner = afk.Runner(root=tmp_path, publish=True, dry_run=False, log_dir=tmp_path / "logs", execute=execute)  # type: ignore[arg-type]
    runner.metrics = [{"chapter": "ch05", "verdict": "implementation-complete", "duration_s": 60}]
    record = afk.report_metrics(runner, {"issue": 7, "risk": "low"}, "o/r", "ready-to-merge", 600, 2)
    assert record["follow_ups"] == 2 and record["chapters"][0]["chapter"] == "ch05"
    body = (tmp_path / "logs" / "metrics.md").read_text(encoding="utf-8")
    assert body.startswith(afk.METRICS_MARKER) and '"outcome": "ready-to-merge"' in body
    assert [c[:3] for c in calls] == [["gh", "issue", "comment"]]


def test_audit_blocks_a_risky_agent_decision(tmp_path: Path) -> None:
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "ch05-report.md").write_text(
        "[AGENT-DECISION] D-1: Library for SCPI\n- Options: a; b\n- Choice: Add a new dependency on pyvisa\n"
        "- Reason: common\n- Reversal: remove it\n\nVERDICT: implementation-complete\n",
        encoding="utf-8",
    )

    def execute(command: list[str], cwd: Path) -> object:
        return argparse.Namespace(returncode=0, stdout="", stderr="")

    runner = afk.Runner(root=tmp_path, publish=True, dry_run=False, log_dir=logs, execute=execute)  # type: ignore[arg-type]
    violation = afk.audit_chapter(runner, "ch05", "abc")
    assert violation is not None and violation.verdict() == "risky-agent-decision: D-1"
    runner.metrics = [{"chapter": "ch05", "rounds": 7}]
    (logs / "ch05-report.md").write_text("VERDICT: implementation-complete\n", encoding="utf-8")
    assert afk.audit_chapter(runner, "ch05", "abc").kind == "round-limit-exceeded"  # type: ignore[union-attr]


def test_only_browser_chapters_load_the_project_mcp_servers(tmp_path: Path) -> None:
    import json
    import os
    import subprocess

    commands: list[list[str]] = []
    reuse: list[str | None] = []

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        reuse.append(os.environ.get("ELIMS_CHECK_REUSE"))
        result = {"type": "result", "subtype": "success", "result": "VERDICT: implementation-complete"}
        return subprocess.CompletedProcess(command, 0, json.dumps(result), "")

    runner = afk.Runner(root=tmp_path, publish=False, dry_run=False, log_dir=tmp_path / "logs", execute=execute)
    args = argparse.Namespace(permission_mode="auto", max_turns=10)
    for key in ("ch05", "ch06", "ch07", "ch08"):
        runner.claude(afk.CHAPTERS[key], afk.CHAPTERS[key].command, args)
    loaded = {
        key: "--mcp-config" in command for key, command in zip(("ch05", "ch06", "ch07", "ch08"), commands, strict=True)
    }
    assert all("--strict-mcp-config" in command for command in commands)
    assert loaded == {"ch05": False, "ch06": True, "ch07": False, "ch08": True}
    assert str(tmp_path / ".mcp.json") in commands[1]
    # Chapters 6 and 8 never reuse earlier check results.
    assert reuse == [None, "off", None, "off"]
    assert "ELIMS_CHECK_REUSE" not in os.environ


def test_agent_tree_survives_manifest_replay(tmp_path):
    import hashlib
    import json

    def message(kind, time, parent, model, *blocks):
        return {
            "type": kind,
            "timestamp": time,
            "parent_tool_use_id": parent,
            "message": {"model": model, "content": list(blocks)},
        }

    result = {"type": "tool_result", "tool_use_id": "b", "content": "private evidence", "is_error": True}
    events = [
        message(
            "assistant",
            10,
            None,
            "opus",
            {"type": "tool_use", "name": "Agent", "id": "a", "input": {"subagent_type": "reviewer"}},
        ),
        message(
            "assistant",
            11,
            "a",
            "sonnet",
            {"type": "tool_use", "name": "Task", "id": "b", "input": {"subagent_type": "checker"}},
        ),
        message("assistant", 12, "b", "haiku", {"type": "text", "text": "private response"}),
        {"type": "system", "subtype": "api_retry"},
        message("user", 13, "a", None, result),
        message("user", 14, None, None, {"type": "tool_result", "tool_use_id": "a", "content": "review"}),
        {
            "type": "result",
            "timestamp": 15,
            "permission_denials": [{"input": "private denial"}],
            "usage": {"output_tokens": 42},
        },
    ]
    metrics = afk.session_metrics(
        "\n".join(map(json.dumps, events)), "ch05", "default", command="/implementation-orchestrator"
    )
    assert metrics["output_tokens"] == 42
    assert metrics["permission_denials"] == metrics["api_retries"] == 1
    run = afk.RunManifest.open(tmp_path, {"issue": 7})
    assert run.snapshot()["sessions"] == []
    run.start_chapter("ch05", 3)
    run.record_usage(metrics)
    run.finish("ready-to-merge")
    session = afk.RunManifest.load(tmp_path).snapshot()["sessions"][0]
    root, a, b = session["agents"]
    assert root["parent"] is None and root["skill"] == "implementation-orchestrator" and root["model"] == "opus"
    assert a["parent"] == root["id"] and a["model"] == "sonnet" and a["status"] == "completed"
    assert b["parent"] == "a" and b["skill"] == "checker" and b["model"] == "haiku"
    assert (b["start"], b["end"], b["status"]) == (11, 13, "failed")
    assert (
        hashlib.sha256(json.dumps(result, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        in b["evidence_hashes"]
    )
    assert all(agent["evidence_hashes"] for agent in session["agents"])
    assert "private" not in run.event_path.read_text()
