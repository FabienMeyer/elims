"""Tests for the local Ollama preflight, the factory-skill guard, and both launchers."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "local_model.py"
ROOT = Path(__file__).resolve().parents[6]


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("local_model", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


local = load()


class FakeOllama:
    def __init__(self) -> None:
        self.tags: dict[str, Any] = {"models": [{"name": "qwen3-coder:latest"}]}
        self.show: dict[str, Any] = {"model_info": {"qwen3moe.context_length": 262144}, "parameters": ""}
        self.ps: dict[str, Any] = {"models": []}


@pytest.fixture
def ollama() -> Iterator[tuple[str, FakeOllama]]:
    state = FakeOllama()

    class Handler(BaseHTTPRequestHandler):
        def _reply(self, body: dict[str, Any]) -> None:
            data = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            self._reply(state.tags if self.path == "/api/tags" else state.ps)

        def do_POST(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            self._reply(state.show)

        def log_message(self, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}", state
    server.shutdown()


def test_preflight_passes_and_warns_when_the_configured_context_is_unknown(ollama: tuple[str, FakeOllama]) -> None:
    host, _ = ollama
    warnings = local.preflight(host, "qwen3-coder", min_context=65536, local_only=True, timeout=2)
    assert len(warnings) == 1 and "OLLAMA_CONTEXT_LENGTH" in warnings[0]


def test_preflight_rejects_a_missing_model(ollama: tuple[str, FakeOllama]) -> None:
    host, _ = ollama
    with pytest.raises(local.PreflightError, match="not pulled"):
        local.preflight(host, "gpt-oss:20b", min_context=65536, local_only=False, timeout=2)


def test_preflight_rejects_small_context(ollama: tuple[str, FakeOllama]) -> None:
    host, state = ollama
    state.show["parameters"] = "num_ctx 4096\ntemperature 0.7"
    with pytest.raises(local.PreflightError, match="configured for 4096"):
        local.preflight(host, "qwen3-coder", min_context=65536, local_only=False, timeout=2)
    state.show = {"model_info": {"llama.context_length": 8192}}
    with pytest.raises(local.PreflightError, match="at most 8192"):
        local.preflight(host, "qwen3-coder", min_context=65536, local_only=False, timeout=2)


def test_preflight_reads_the_loaded_context(ollama: tuple[str, FakeOllama]) -> None:
    host, state = ollama
    state.ps = {"models": [{"name": "qwen3-coder:latest", "context_length": 131072}]}
    assert local.preflight(host, "qwen3-coder", min_context=65536, local_only=False, timeout=2) == []


def test_preflight_times_out_on_a_dead_server() -> None:
    with pytest.raises(local.PreflightError, match="does not answer"):
        local.preflight("http://127.0.0.1:9", "qwen3-coder", min_context=1, local_only=False, timeout=1)


def test_local_only_rejects_a_remote_host() -> None:
    assert local.is_loopback("localhost:11434") and local.is_loopback("http://[::1]:11434")
    with pytest.raises(local.PreflightError, match="loopback"):
        local.preflight("http://gpu.example.com:11434", "m", min_context=1, local_only=True, timeout=1)


def test_guard_blocks_factory_skills_and_allows_others() -> None:
    names = local.factory_names()
    assert {"code-reviewer", "implementation-orchestrator", "approve", "accept"} <= names
    typed = local.guard({"hook_event_name": "UserPromptSubmit", "prompt": "/code-reviewer leaf"}, names)
    assert typed is not None and typed["decision"] == "block"
    plugin = local.guard({"hook_event_name": "UserPromptSubmit", "prompt": "/sw-factory:approve x"}, names)
    assert plugin is not None
    tool = local.guard(
        {"hook_event_name": "PreToolUse", "tool_name": "Skill", "tool_input": {"skill": "security-verifier"}}, names
    )
    assert tool is not None and tool["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert local.guard({"hook_event_name": "UserPromptSubmit", "prompt": "explain main.py"}, names) is None
    assert (
        local.guard({"hook_event_name": "PreToolUse", "tool_name": "Skill", "tool_input": {"skill": "run"}}, names)
        is None
    )


def fake_claude(tmp_path: Path) -> Path:
    record = tmp_path / "claude.json"
    script = tmp_path / "fake_claude.py"
    script.write_text(
        f"import json, os, sys\njson.dump({{'args': sys.argv[1:], 'env': dict(os.environ)}}, open(r'{record}', 'w'))\n",
        encoding="utf-8",
    )
    if os.name == "nt":  # pragma: no cover - CI runs on Linux
        launcher = tmp_path / "claude.cmd"
        launcher.write_text(f'@"{sys.executable}" "{script}" %*\n', encoding="utf-8")
    else:
        launcher = tmp_path / "claude"
        launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
        launcher.chmod(0o755)
    return launcher


def launcher_env(tmp_path: Path, host: str, **extra: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ELIMS_", "OLLAMA_"))}
    env |= {
        "ELIMS_CLAUDE": str(fake_claude(tmp_path)),
        "ELIMS_PYTHON": sys.executable,
        "OLLAMA_HOST": host,
        "ANTHROPIC_API_KEY": "sk-ant-should-be-removed",
        **extra,
    }
    return env


def recorded(tmp_path: Path) -> dict[str, Any]:
    return json.loads((tmp_path / "claude.json").read_text(encoding="utf-8"))


LAUNCHERS = [
    pytest.param(["bash", str(ROOT / "scripts" / "claude-local.sh")], ["--local-only"], id="bash"),
    pytest.param(
        ["pwsh", "-NoProfile", "-File", str(ROOT / "scripts" / "claude-local.ps1")],
        ["-LocalOnly"],
        id="powershell",
        marks=pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell is not installed"),
    ),
]


@pytest.mark.parametrize(("launcher", "local_only"), LAUNCHERS)
def test_launcher_points_every_alias_at_the_local_model(
    launcher: list[str], local_only: list[str], tmp_path: Path, ollama: tuple[str, FakeOllama]
) -> None:
    host, _ = ollama
    if launcher[0] == "pwsh":
        # As typed at a PowerShell prompt, where `--` ends the script's own parameters.
        command = [
            "pwsh",
            "-NoProfile",
            "-Command",
            f"& '{launcher[-1]}' {local_only[0]} -- -p hello; exit $LASTEXITCODE",
        ]
    else:
        command = [*launcher, *local_only, "-p", "hello"]
    completed = subprocess.run(command, env=launcher_env(tmp_path, host), capture_output=True, text=True, check=False)  # noqa: S603
    assert completed.returncode == 0, completed.stderr
    call = recorded(tmp_path)
    env, args = call["env"], call["args"]
    assert env["ANTHROPIC_BASE_URL"] == host
    assert "ANTHROPIC_API_KEY" not in env
    for name in (
        "ANTHROPIC_MODEL",
        "ANTHROPIC_DEFAULT_OPUS_MODEL",
        "ANTHROPIC_DEFAULT_HAIKU_MODEL",
        "CLAUDE_CODE_SUBAGENT_MODEL",
    ):
        assert env[name] == "qwen3-coder"
    assert env["API_TIMEOUT_MS"] == "600000"
    assert "--strict-mcp-config" in args
    assert args[args.index("--disallowedTools") + 1 : args.index("--disallowedTools") + 3] == ["WebFetch", "WebSearch"]
    assert args[args.index("--settings") + 1].endswith("local-session.settings.json")
    assert args[-2:] == ["-p", "hello"]


@pytest.mark.parametrize(("launcher", "local_only"), LAUNCHERS)
def test_launcher_never_starts_claude_when_the_preflight_fails(
    launcher: list[str], local_only: list[str], tmp_path: Path, ollama: tuple[str, FakeOllama]
) -> None:
    host, state = ollama
    state.tags = {"models": []}
    completed = subprocess.run(launcher, env=launcher_env(tmp_path, host), capture_output=True, text=True, check=False)  # noqa: S603
    assert completed.returncode != 0
    assert "not pulled" in completed.stderr
    assert not (tmp_path / "claude.json").exists()


@pytest.mark.parametrize(("launcher", "local_only"), LAUNCHERS)
def test_launcher_without_local_only_keeps_mcp(
    launcher: list[str], local_only: list[str], tmp_path: Path, ollama: tuple[str, FakeOllama]
) -> None:
    host, _ = ollama
    completed = subprocess.run(launcher, env=launcher_env(tmp_path, host), capture_output=True, text=True, check=False)  # noqa: S603
    assert completed.returncode == 0, completed.stderr
    args = recorded(tmp_path)["args"]
    assert "--strict-mcp-config" not in args and "--settings" in args


def test_guard_hook_cli(tmp_path: Path) -> None:
    event = {"hook_event_name": "UserPromptSubmit", "prompt": "/implementation-orchestrator ISSUE-1"}
    completed = subprocess.run(  # noqa: S603
        [sys.executable, str(SCRIPT), "guard"], input=json.dumps(event), capture_output=True, text=True, check=False
    )
    assert completed.returncode == 0
    assert json.loads(completed.stdout)["decision"] == "block"
    settings = json.loads((ROOT / ".claude" / "local-session.settings.json").read_text(encoding="utf-8"))
    assert {"UserPromptSubmit", "PreToolUse"} <= set(settings["hooks"])
