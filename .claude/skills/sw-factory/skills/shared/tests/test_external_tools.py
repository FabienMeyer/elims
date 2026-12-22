"""Tests for the optional external token tools: RTK and Context Mode.

They cover the opt-in switches, a missing or wrong executable, unsupported and
unsafe commands, the hook contract (no permission decision), evidence and exit
codes in the benchmark, MCP rules and unavailability, compatibility with the
gate guard, rollback, and an unchanged runner when both tools are off.
"""

from __future__ import annotations

import argparse
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import textwrap
from pathlib import Path
from types import ModuleType

import pytest

SHARED = Path(__file__).resolve().parents[1]
SCRIPTS = SHARED / "scripts"
HOOKS = SHARED / "hooks"
PLUGIN = SHARED.parents[1]
ROOT = PLUGIN.parents[2]
for folder in (SHARED, SCRIPTS):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import external_tools  # noqa: E402


def load(name: str, folder: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"external_tools_test_{name}", folder / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


hook = load("rtk_rewrite", HOOKS)
gate = load("guard_gated_mutations", HOOKS)
mcp_guard = load("guard_mcp", HOOKS)
bench = load("external_tools_bench", SCRIPTS)
afk = load("afk_delivery", SCRIPTS)

needs_posix = pytest.mark.skipif(os.name == "nt", reason="the fake rtk executable is a POSIX script")

FAKE_RTK = textwrap.dedent(
    f"""\
    #!{sys.executable}
    import os, shlex, sys
    args = sys.argv[1:]
    if args == ["--version"]:
        print("rtk " + os.environ.get("FAKE_RTK_VERSION", "1.3.0"))
        sys.exit(0)
    if args[:2] == ["rewrite", "--"]:
        mode = os.environ.get("FAKE_RTK_MODE", "prefix")
        if mode == "none":
            sys.exit(1)
        if mode == "semantic":
            print("rtk lint")
            sys.exit(3)
        words = shlex.split(args[2])
        offset = 2 if words[:2] == ["uv", "run"] else 0
        print(shlex.join(words[:offset] + ["rtk"] + words[offset:]))
        sys.exit(3)
    sys.exit(64)
    """
)


@pytest.fixture
def fake_rtk(tmp_path: Path) -> Path:
    binary = tmp_path / "bin" / "rtk"
    binary.parent.mkdir()
    binary.write_text(FAKE_RTK, encoding="utf-8")
    binary.chmod(binary.stat().st_mode | stat.S_IEXEC)
    return binary


def env_with(binary: Path | None = None, **extra: str) -> dict[str, str]:
    """Return an environment with RTK on. Only the fake rtk is on PATH, beside the Python that runs it."""
    folders = [str(binary.parent)] if binary else []
    folders.append(str(Path(sys.executable).parent))
    env = {**os.environ, "PATH": os.pathsep.join(folders), external_tools.RTK_SWITCH: "1"}
    env.pop(external_tools.RTK_BINARY_VARIABLE, None)
    env.update(extra)
    return env


def bash(command: str, **extra: object) -> dict[str, object]:
    return {"tool_name": "Bash", "tool_input": {"command": command, **extra}}


# --------------------------------------------------------------------------- disabled


@pytest.mark.parametrize("value", ["", "0", "false", "no", "off", "maybe"])
def test_switches_need_an_explicit_opt_in(value: str) -> None:
    env = {external_tools.RTK_SWITCH: value, external_tools.CONTEXT_MODE_SWITCH: value}
    assert not external_tools.enabled(external_tools.RTK_SWITCH, env)
    assert not external_tools.enabled(external_tools.CONTEXT_MODE_SWITCH, env)


def test_disabled_configuration_changes_nothing(tmp_path: Path, fake_rtk: Path) -> None:
    env = {"PATH": str(fake_rtk.parent)}
    assert hook.decide(bash("git status"), env) is None
    assert external_tools.rtk_rewrite("git status", tmp_path, env).command is None
    assert external_tools.session_options("ch06", tmp_path, tmp_path / "logs", env) == []
    assert external_tools.session_environment(tmp_path, env) == {}
    assert external_tools.labels(env) == {"rtk": None, "context_mode": None}
    assert not (tmp_path / "logs").exists()


def test_runner_command_is_unchanged_when_both_tools_are_off(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(external_tools.RTK_SWITCH, raising=False)
    monkeypatch.delenv(external_tools.CONTEXT_MODE_SWITCH, raising=False)
    commands: list[list[str]] = []

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        result = {"type": "result", "subtype": "success", "result": "VERDICT: verification-and-validation-complete"}
        return subprocess.CompletedProcess(command, 0, json.dumps(result), "")

    runner = afk.Runner(root=tmp_path, publish=False, dry_run=False, log_dir=tmp_path / "logs", execute=execute)
    args = argparse.Namespace(permission_mode="auto", max_turns=10)
    runner.claude(afk.CHAPTERS["ch06"], afk.CHAPTERS["ch06"].command, args)
    command = commands[0]
    assert command.count("--mcp-config") == 1
    assert "--disallowedTools" not in command
    assert not (tmp_path / "logs" / "ch06-context-mode.mcp.json").exists()


# --------------------------------------------------------------------------- missing or wrong executable


def test_missing_executable_keeps_the_original_command(tmp_path: Path) -> None:
    result = external_tools.rtk_rewrite("git status", tmp_path, env_with(None))
    assert result.command is None
    assert "not installed" in result.reason
    assert hook.decide(bash("git status"), env_with(None)) is None


def test_configured_executable_that_does_not_exist_is_missing(tmp_path: Path) -> None:
    env = env_with(None, **{external_tools.RTK_BINARY_VARIABLE: str(tmp_path / "nope" / "rtk")})
    assert external_tools.rtk_rewrite("git status", tmp_path, env).command is None


@needs_posix
def test_unreviewed_version_keeps_the_original_command(tmp_path: Path, fake_rtk: Path) -> None:
    result = external_tools.rtk_rewrite("git status", tmp_path, env_with(fake_rtk, FAKE_RTK_VERSION="1.4.0"))
    assert result.command is None
    assert "not the reviewed version" in result.reason


# --------------------------------------------------------------------------- unsupported and unsafe commands


@pytest.mark.parametrize(
    "command",
    [
        "uv run pytest -q",
        "pytest",
        "npm run lint",
        "npx vitest run",
        "npx playwright test",
        "git diff",
        "git show HEAD",
        "gh pr view 12",
        "gh issue view 5",
        "gh run view 1 --log",
        "docker compose logs",
        "git status | head",
        "git status && git push",
        "git status; rm -rf x",
        "git log > log.txt",
        "git log $(echo x)",
        "git log `id`",
        "ELIMS_RTK=0 git status",
        "rtk git status",
        "/usr/local/bin/rtk git status",
        "uv run --frozen ruff check",
        "git 'unterminated",
        "",
    ],
)
def test_unsupported_commands_stay_raw(tmp_path: Path, command: str) -> None:
    assert external_tools.rtk_policy(command, tmp_path, env_with(None)).command is None


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "git log -20",
        "git branch -a",
        "uv run ruff check backend",
        "uv run mypy backend/app",
        "gh run list",
    ],
)
def test_reviewed_commands_pass_the_policy(tmp_path: Path, command: str) -> None:
    assert external_tools.rtk_policy(command, tmp_path, env_with(None)).command == command


def test_excluded_list_does_not_overlap_the_allowed_list(tmp_path: Path) -> None:
    for name in external_tools.RTK_EXCLUDED:
        assert external_tools.rtk_policy(f"{name} x", tmp_path, env_with(None)).command is None, name


def test_project_local_filters_turn_rtk_off(tmp_path: Path) -> None:
    (tmp_path / ".rtk").mkdir()
    assert "CVE-2026-45792" in external_tools.rtk_policy("git status", tmp_path, env_with(None)).reason
    env = env_with(None, RTK_TRUST_PROJECT_FILTERS="1")
    assert external_tools.rtk_policy("git status", tmp_path / "other", env).command is None


@needs_posix
def test_rewrite_that_changes_the_program_is_refused(tmp_path: Path, fake_rtk: Path) -> None:
    result = external_tools.rtk_rewrite("git status", tmp_path, env_with(fake_rtk, FAKE_RTK_MODE="semantic"))
    assert result.command is None
    assert "changed more than the program prefix" in result.reason


@needs_posix
def test_command_without_compact_form_stays_raw(tmp_path: Path, fake_rtk: Path) -> None:
    result = external_tools.rtk_rewrite("git status", tmp_path, env_with(fake_rtk, FAKE_RTK_MODE="none"))
    assert result.command is None


# --------------------------------------------------------------------------- rewrite and hook contract


@needs_posix
@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("git status", "rtk git status"),
        ("git log --format='%h %s' -5", "rtk git log --format='%h %s' -5"),
        ("uv run ruff check backend", "uv run rtk ruff check backend"),
    ],
)
def test_reviewed_command_gets_one_rtk_prefix(tmp_path: Path, fake_rtk: Path, command: str, expected: str) -> None:
    assert external_tools.rtk_rewrite(command, tmp_path, env_with(fake_rtk)).command == expected


@needs_posix
def test_configured_binary_path_is_used_and_quoted(tmp_path: Path, fake_rtk: Path) -> None:
    env = env_with(None, **{external_tools.RTK_BINARY_VARIABLE: str(fake_rtk)})
    assert external_tools.rtk_rewrite("git status", tmp_path, env).command == f"{fake_rtk} git status"


@needs_posix
def test_hook_returns_only_updated_input(tmp_path: Path, fake_rtk: Path) -> None:
    payload = bash("git status", description="Show status", timeout=1000)
    output = hook.decide(payload, env_with(fake_rtk, CLAUDE_PROJECT_DIR=str(tmp_path)))
    assert output == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "updatedInput": {"command": "rtk git status", "description": "Show status", "timeout": 1000},
        }
    }
    assert "permissionDecision" not in output["hookSpecificOutput"]


@needs_posix
def test_hook_ignores_other_tools(tmp_path: Path, fake_rtk: Path) -> None:
    env = env_with(fake_rtk, CLAUDE_PROJECT_DIR=str(tmp_path))
    assert hook.decide({"tool_name": "PowerShell", "tool_input": {"command": "git status"}}, env) is None
    assert hook.decide({"tool_name": "Read", "tool_input": {"file_path": "x"}}, env) is None
    assert hook.decide({"tool_name": "Bash", "tool_input": "git status"}, env) is None


def test_hook_never_breaks_a_tool_call(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv(external_tools.RTK_SWITCH, "1")
    for text in ("not json", "[]", json.dumps(bash("git status"))):
        monkeypatch.setattr(sys, "stdin", io.StringIO(text))
        monkeypatch.setattr(external_tools, "rtk_rewrite", lambda *a, **k: (_ for _ in ()).throw(OSError("boom")))
        assert hook.main() == 0
    assert capsys.readouterr().out == ""


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_plugin_hook_entry_exits_before_python_when_disabled() -> None:
    config = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    entries = [
        item
        for group in config["hooks"]["PreToolUse"]
        if group["matcher"] == "Bash"
        for item in group["hooks"]
        if "rtk_rewrite.py" in item["command"]
    ]
    assert len(entries) == 1
    env = {"PATH": os.environ["PATH"], "CLAUDE_PLUGIN_ROOT": str(PLUGIN)}
    done = subprocess.run(  # noqa: S603
        ["bash", "-c", entries[0]["command"]],  # noqa: S607
        input=json.dumps(bash("git status")),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert (done.returncode, done.stdout) == (0, "")


# --------------------------------------------------------------------------- gate guard compatibility


@pytest.mark.parametrize(
    "command",
    [
        "git push",
        "git push --force",
        "git push origin main",
        "gh pr merge 3",
        "gh pr create --fill",
        "gh issue edit 4 --add-label rdy-to-implement",
        "git status",
        "ruff check backend",
    ],
)
def test_rtk_wrapper_never_hides_a_gated_action(command: str) -> None:
    plain = gate.evaluate(command)
    for wrapped in (f"rtk {command}", f"uv run rtk {command}", f"rtk run {command}", f"rtk -v err {command}"):
        assert gate.evaluate(wrapped) == plain, wrapped
    assert gate.evaluate(f'rtk run -c "{command}"') == plain


@pytest.mark.parametrize(
    "wrapped",
    [
        "rtk run --command='gh pr merge 1'",
        "rtk run 'gh pr merge 1'",
        "rtk bypass 'gh pr merge 1'",
        "rtk proxy gh pr merge 1",
        "rtk err --shell sh 'gh pr merge 1'",
        "rtk summary --shell=sh 'gh pr merge 1'",
        "rtk test --shell sh 'gh pr merge 1'",
        "rtk run -v -c 'gh pr merge 1'",
    ],
)
def test_rtk_shell_string_forms_keep_the_gate(wrapped: str) -> None:
    assert gate.evaluate(wrapped) == gate.evaluate("gh pr merge 1")
    label = wrapped.replace("gh pr merge 1", "gh issue edit 1 --add-label rdy-to-implement")
    assert gate.evaluate(label) == gate.evaluate("gh issue edit 1 --add-label rdy-to-implement")


def test_gate_guard_ignores_the_rtk_switch(monkeypatch: pytest.MonkeyPatch) -> None:
    commands = ["git push", "gh pr merge 1", "git status", "python flow.py approve --apply"]
    before = [gate.evaluate(command) for command in commands]
    monkeypatch.setenv(external_tools.RTK_SWITCH, "1")
    monkeypatch.setenv(external_tools.CONTEXT_MODE_SWITCH, "1")
    assert [gate.evaluate(command) for command in commands] == before


def test_project_settings_keep_the_guards() -> None:
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    commands = [item["command"] for group in settings["hooks"]["PreToolUse"] for item in group["hooks"]]
    assert any("guard_gated_mutations.py" in command for command in commands)
    assert any("guard_mcp.py" in command for command in commands)
    assert not any("rtk" in command for command in commands)
    assert "rtk" not in json.dumps(settings.get("permissions", {}))


# --------------------------------------------------------------------------- Context Mode and the MCP guard


@pytest.mark.parametrize(
    ("tool", "tool_input", "expected"),
    [
        ("mcp__context-mode__ctx_search", {"queries": ["ERROR"]}, None),
        ("mcp__context-mode__ctx_index", {"path": "artifacts/ci.log"}, None),
        ("mcp__context-mode__ctx_index", {"content": "text", "source": "notes"}, None),
        ("mcp__context-mode__ctx_resume", {}, None),
        ("mcp__context-mode__ctx_stats", {}, None),
        ("mcp__context-mode__ctx_index", {"url": "https://example.com"}, "deny"),
        ("mcp__context-mode__ctx_index", {"path": ".env"}, "deny"),
        ("mcp__context-mode__ctx_index", {"path": "config/secrets/key.pem"}, "deny"),
        ("mcp__context-mode__ctx_index", {"path": ".git/config"}, "deny"),
        ("mcp__context-mode__ctx_index", {"path": ".claude/settings.local.json"}, "deny"),
        ("mcp__context-mode__ctx_index", {"path": "deploy/tls.key"}, "deny"),
        ("mcp__context-mode__ctx_execute", {"code": "print(1)", "language": "python"}, "deny"),
        ("mcp__context-mode__ctx_batch", {"commands": []}, "deny"),
        ("mcp__context-mode__ctx_doctor", {}, "deny"),
        ("mcp__context-mode__ctx_upgrade", {}, "deny"),
        ("mcp__context-mode__ctx_purge", {"project": True}, "deny"),
        ("mcp__plugin_context-mode_context-mode__ctx_execute", {"code": "x"}, "deny"),
        ("mcp__playwright__browser_navigate", {"url": "https://example.com"}, "deny"),
        ("mcp__kicad__route_board", {}, "deny"),
    ],
)
def test_mcp_guard_limits_context_mode(tool: str, tool_input: dict[str, object], expected: str | None) -> None:
    decision = mcp_guard.evaluate(tool, tool_input)
    assert (decision[0] if decision else None) == expected


def test_mcp_guard_denies_indexing_a_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "logs").mkdir()
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    relative = mcp_guard.evaluate("mcp__context-mode__ctx_index", {"path": "logs"})
    assert relative is not None and relative[0] == "deny"
    decision = mcp_guard.evaluate("mcp__context-mode__ctx_index", {"path": str(tmp_path)})
    assert decision is not None and decision[0] == "deny"


def test_guard_and_runner_agree_on_denied_tools() -> None:
    for name in external_tools.CONTEXT_MODE_DENIED:
        assert mcp_guard.evaluate(external_tools.context_mode_tool(name), {})[0] == "deny"  # type: ignore[index]
    for name in external_tools.CONTEXT_MODE_ALLOWED:
        assert mcp_guard.evaluate(external_tools.context_mode_tool(name), {"queries": ["x"]}) is None


def test_context_mode_loads_only_in_chapter_six(tmp_path: Path) -> None:
    env = {external_tools.CONTEXT_MODE_SWITCH: "1"}
    for chapter in ("ch05", "ch07", "ch08"):
        assert external_tools.session_options(chapter, tmp_path, tmp_path / "logs", env) == []
    options = external_tools.session_options("ch06", tmp_path, tmp_path / "logs", env)
    config = json.loads(Path(options[options.index("--mcp-config") + 1]).read_text(encoding="utf-8"))
    server = config["mcpServers"]["context-mode"]
    assert f"context-mode@{external_tools.CONTEXT_MODE_VERSION}" in server["args"]
    assert "--ignore-scripts" in server["args"]
    assert server["env"]["CONTEXT_MODE_DATA_DIR"].startswith(str(tmp_path / ".elims-cache"))
    denied = set(options[options.index("--disallowedTools") + 1].split(","))
    assert denied == {external_tools.context_mode_tool(name) for name in external_tools.CONTEXT_MODE_DENIED}


def test_runner_adds_context_mode_beside_playwright(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(external_tools.CONTEXT_MODE_SWITCH, "1")
    commands: list[list[str]] = []

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        return subprocess.CompletedProcess(command, 0, json.dumps({"type": "result", "result": "VERDICT: x"}), "")

    runner = afk.Runner(root=tmp_path, publish=False, dry_run=False, log_dir=tmp_path / "logs", execute=execute)
    args = argparse.Namespace(permission_mode="auto", max_turns=10)
    runner.claude(afk.CHAPTERS["ch05"], afk.CHAPTERS["ch05"].command, args)
    runner.claude(afk.CHAPTERS["ch06"], afk.CHAPTERS["ch06"].command, args)
    assert "--disallowedTools" not in commands[0]
    assert commands[1].count("--mcp-config") == 2
    assert "--strict-mcp-config" in commands[1]


def test_unavailable_mcp_server_is_reported_not_fatal(tmp_path: Path) -> None:
    env = {external_tools.CONTEXT_MODE_SWITCH: "1", "PATH": "/nonexistent"}
    report = external_tools.status(tmp_path, env)
    assert report["context_mode"]["npx"] is None  # type: ignore[index]
    row = bench.run_context_mode(
        {"name": "log", "fixture": "long_log", "file": "service.log", "queries": ["ERROR"], "markers": ["MARKER"]},
        None,
        env,
    )
    assert not row.rewritten and row.evidence_complete and "no Context Mode server" in row.reason


def test_bench_refuses_denied_context_mode_tools(tmp_path: Path) -> None:
    server = [sys.executable, "-u", "-c", "import sys\nfor line in sys.stdin: print(line, end='', flush=True)"]
    with pytest.raises((ValueError, RuntimeError)):
        call = bench.mcp_session(server, tmp_path, dict(os.environ))
        try:
            call("ctx_execute", {"code": "x"})
        finally:
            call.process.terminate()  # type: ignore[attr-defined]


# --------------------------------------------------------------------------- evidence and exit codes in the benchmark


def runner_from(outputs: dict[str, tuple[int, str]]) -> object:
    def run(command: list[str], cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
        key = "rtk" if any(Path(word).name == "rtk" for word in command) else "raw"
        code, text = outputs[key]
        return subprocess.CompletedProcess(command, code, text, "")

    return run


@needs_posix
def test_benchmark_flags_a_lost_early_error_and_a_changed_exit_code(tmp_path: Path, fake_rtk: Path) -> None:
    raw = "E   EARLY-ERROR\n" + "noise\n" * 5000 + "1 failed\n"
    scenario = {"name": "early", "command": "git log", "markers": ["EARLY-ERROR", "1 failed"]}
    env = env_with(fake_rtk)
    row = bench.run_command(scenario, tmp_path, env, runner_from({"raw": (1, raw), "rtk": (0, "1 failed\n")}), True)
    assert row.rewritten
    assert row.missing_compact == ["EARLY-ERROR"] and not row.evidence_complete
    assert not row.exit_preserved
    good = bench.run_command(
        scenario, tmp_path, env, runner_from({"raw": (1, raw), "rtk": (1, "E   EARLY-ERROR\n1 failed\n")}), True
    )
    assert good.exit_preserved and good.evidence_complete and good.saved_percent > 90


def test_benchmark_keeps_raw_output_for_unsupported_commands(tmp_path: Path) -> None:
    scenario = {"name": "pytest", "command": "uv run pytest -q", "markers": ["passed"]}
    row = bench.run_command(scenario, tmp_path, env_with(None), runner_from({"raw": (0, "3 passed\n")}), True)
    assert not row.rewritten and row.compact_bytes == row.raw_bytes and row.evidence_complete


def test_benchmark_markdown_marks_lost_evidence() -> None:
    row = bench.Row("x", "command", "c", 100, 10, 1, 1, rewritten=True, markers=["E"], missing_compact=["E"])
    assert "NO: E" in bench.markdown([row])


def test_session_summary_reports_cost_per_accepted_leaf(tmp_path: Path) -> None:
    def write(folder: str, outcome: str, label: dict[str, object], cost: float, rounds: int) -> None:
        path = tmp_path / folder / "41"
        path.mkdir(parents=True)
        record = {
            "outcome": outcome,
            "duration_s": 100,
            "external_tools": label,
            "chapters": [
                {
                    "chapter": "ch05",
                    "input_tokens": 100,
                    "cached_tokens": 50,
                    "output_tokens": 10,
                    "cost_usd": cost,
                    "rounds": rounds,
                }
            ],
        }
        (path / "metrics.md").write_text(f"x\n```json\n{json.dumps(record)}\n```\n", encoding="utf-8")
        stream = [
            {"type": "assistant", "message": {"content": [{"type": "tool_use"}, {"type": "text"}]}},
            {"type": "result", "usage": {"cache_creation_input_tokens": 40}},
        ]
        (path / "ch05.jsonl").write_text("\n".join(json.dumps(event) for event in stream), encoding="utf-8")

    write("a", "ready-to-merge", {"rtk": None, "context_mode": None}, 2.0, 1)
    write("b", "ch06: blocked", {"rtk": None, "context_mode": None}, 1.0, 3)
    write("c", "ready-for-human-acceptance", {"rtk": "1.3.0", "context_mode": None}, 1.5, 2)
    summary = bench.summarize_sessions(bench.read_records([tmp_path]))
    assert summary["baseline"]["runs"] == 2
    assert summary["baseline"]["cost_per_accepted_leaf_usd"] == 3.0
    assert summary["baseline"]["first_pass_accepted"] == 1
    assert summary["baseline"]["cache_creation_tokens"] == 80
    assert summary["baseline"]["uncached_input_tokens"] == 120
    assert summary["baseline"]["tool_calls"] == 2
    assert summary["rtk"]["first_pass_accepted"] == 0


def test_plan_names_all_four_configurations() -> None:
    text = bench.plan_text("abc123", "claude-sonnet-5-5", 2, "41")
    expected = (
        "ELIMS_RTK=1 ELIMS_AFK_MODEL",
        "ELIMS_CONTEXT_MODE=1 ELIMS_AFK_MODEL",
        "ELIMS_RTK=1 ELIMS_CONTEXT_MODE=1",
    )
    for name in expected:
        assert name in text
    assert text.count("--base abc123") == 8


def test_scenarios_file_is_valid() -> None:
    scenarios = json.loads(bench.SCENARIOS.read_text(encoding="utf-8"))["scenarios"]
    names = [scenario["name"] for scenario in scenarios]
    assert len(names) == len(set(names))
    for scenario in scenarios:
        assert scenario.get("fixture") in (None, *bench.FIXTURES)


# --------------------------------------------------------------------------- rollback


def test_clean_removes_only_tool_data(tmp_path: Path) -> None:
    for folder in ("rtk", "context-mode", "keep"):
        (tmp_path / ".elims-cache" / folder).mkdir(parents=True)
    removed = external_tools.clean(tmp_path)
    assert len(removed) == 2
    assert (tmp_path / ".elims-cache" / "keep").exists()
    assert external_tools.clean(tmp_path) == []


def test_rtk_data_stays_in_the_repository_cache(tmp_path: Path) -> None:
    values = external_tools.rtk_environment(tmp_path)
    assert values["RTK_TELEMETRY_DISABLED"] == "1"
    for name in external_tools.RTK_DATA_VARIABLES:
        assert values[name].startswith(str(tmp_path / ".elims-cache" / "rtk"))
    snippet = external_tools.settings_snippet(tmp_path)
    assert set(snippet) == {"env"}


def test_cache_directory_is_ignored_by_git() -> None:
    assert ".elims-cache/" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()


# --------------------------------------------------------------------------- optional check against the real binary


REAL_RTK = os.environ.get("ELIMS_RTK_BIN") or shutil.which("rtk")


@pytest.mark.skipif(
    not REAL_RTK or external_tools.rtk_version(REAL_RTK) != external_tools.RTK_VERSION,
    reason="the reviewed rtk binary is not installed",
)
def test_real_rtk_keeps_exit_codes_and_the_first_error(tmp_path: Path) -> None:
    assert REAL_RTK is not None
    (tmp_path / "bad.py").write_text("x: int = 'a'\n", encoding="utf-8")
    env = {**os.environ, **external_tools.rtk_environment(tmp_path)}
    options = {"cwd": tmp_path, "capture_output": True, "text": True, "env": env, "check": False}
    raw = subprocess.run([sys.executable, "-m", "mypy", "bad.py"], **options)  # type: ignore[call-overload]  # noqa: S603
    compact = subprocess.run([REAL_RTK, "mypy", "bad.py"], **options)  # type: ignore[call-overload]  # noqa: S603
    assert compact.returncode == raw.returncode != 0
    assert "Incompatible types in assignment" in compact.stdout + compact.stderr
