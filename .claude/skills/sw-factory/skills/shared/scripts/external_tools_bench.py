"""Benchmark the optional external token tools (RTK and Context Mode) on ELIMS work.

Advertised savings are not evidence. This harness measures two levels:

``outputs``
    Runs each scenario of ``.claude/evals/external-tools/scenarios.json`` on
    this machine. A command scenario runs the raw command and, when the RTK
    policy rewrites it, the RTK form. A Context Mode scenario compares reading
    a whole file with indexing it and searching for what the verifier needs.
    Each row records the raw and compacted size, both exit codes, the duration,
    and whether every evidence marker (the error, the warning, the finding)
    is still visible. It needs no model and costs nothing.

``sessions``
    Reads the ``metrics.md`` records that ``afk_delivery.py`` writes for each
    leaf run and groups them by the tools that were on (baseline, RTK only,
    Context Mode only, both). It reports tokens by kind, API-equivalent cost,
    duration, tool calls, correction rounds, first-pass acceptance, and the
    cost per accepted leaf, which is the number that decides.

``plan``
    Prints the protocol for the four-configuration experiment.

Token counts in ``outputs`` are estimates (4 bytes per token). The
``sessions`` numbers come from Claude Code's own usage records.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
SHARED = SCRIPTS.parent
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

import external_tools  # noqa: E402

ROOT = SCRIPTS.parents[5]
SCENARIOS = ROOT / ".claude" / "evals" / "external-tools" / "scenarios.json"
BYTES_PER_TOKEN = 4
CONFIGURATIONS = {
    "baseline": {},
    "rtk": {external_tools.RTK_SWITCH: "1"},
    "context-mode": {external_tools.CONTEXT_MODE_SWITCH: "1"},
    "rtk+context-mode": {external_tools.RTK_SWITCH: "1", external_tools.CONTEXT_MODE_SWITCH: "1"},
}
METRICS_BLOCK = re.compile(r"```json\n(.*?)\n```", re.DOTALL)

Runner = Callable[[Sequence[str], Path, Mapping[str, str]], subprocess.CompletedProcess[str]]


@dataclass
class Row:
    name: str
    kind: str
    command: str
    raw_bytes: int = 0
    compact_bytes: int = 0
    raw_exit: int | None = None
    compact_exit: int | None = None
    raw_seconds: float = 0.0
    compact_seconds: float = 0.0
    rewritten: bool = False
    reason: str = ""
    markers: list[str] = field(default_factory=list)
    missing_raw: list[str] = field(default_factory=list)
    missing_compact: list[str] = field(default_factory=list)

    @property
    def exit_preserved(self) -> bool:
        return self.raw_exit == self.compact_exit

    @property
    def evidence_complete(self) -> bool:
        return not self.missing_compact or self.missing_compact == self.missing_raw

    @property
    def saved_percent(self) -> float:
        return round(100 * (1 - self.compact_bytes / self.raw_bytes), 1) if self.raw_bytes else 0.0

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data |= {
            "raw_tokens_estimate": self.raw_bytes // BYTES_PER_TOKEN,
            "compact_tokens_estimate": self.compact_bytes // BYTES_PER_TOKEN,
            "saved_percent": self.saved_percent,
            "exit_preserved": self.exit_preserved,
            "evidence_complete": self.evidence_complete,
        }
        return data


def default_runner(command: Sequence[str], cwd: Path, env: Mapping[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        list(command), cwd=cwd, env=dict(env), capture_output=True, text=True, check=False, timeout=900
    )


def missing(markers: Iterable[str], text: str) -> list[str]:
    return [marker for marker in markers if not re.search(marker, text, re.MULTILINE)]


# --- Fixtures -------------------------------------------------------------

LONG_FAILURE = """import warnings

import pytest


def test_early_failure():
    assert 1 + 1 == 3, "EARLY-FAILURE-MARKER"


@pytest.mark.parametrize("index", range(400))
def test_noise(index):
    print("noise line", index)
    if index == 200:
        warnings.warn("MID-RUN-WARNING-MARKER", UserWarning, stacklevel=1)
"""

PASSING_WARNING_TEST = """import warnings


def test_passes_with_warning():
    warnings.warn("PASSING-WARNING-MARKER", UserWarning, stacklevel=1)
"""


def long_log(lines: int = 20000, error_line: int = 777) -> str:
    rows = [f"2026-12-15T10:{index // 60 % 60:02d}:{index % 60:02d} INFO request {index} ok" for index in range(lines)]
    rows[error_line] = "2026-12-15T10:12:57 ERROR database connection refused EARLY-LOG-ERROR-MARKER"
    return "\n".join(rows) + "\n"


def write_fixture(name: str, text: Callable[[], str]) -> Callable[[Path], None]:
    return lambda path: (path / name).write_text(text(), encoding="utf-8") and None


FIXTURES: dict[str, Callable[[Path], None]] = {
    "long_pytest_failure": write_fixture("test_long_failure.py", lambda: LONG_FAILURE),
    "pytest_warning_pass": write_fixture("test_warning_pass.py", lambda: PASSING_WARNING_TEST),
    "long_log": write_fixture("service.log", long_log),
}


# --- Command scenarios ----------------------------------------------------


def run_command(
    scenario: Mapping[str, Any], root: Path, env: Mapping[str, str], runner: Runner, force_rtk: bool
) -> Row:
    command = str(scenario["command"]).replace("__ROOT__", str(root))
    row = Row(name=str(scenario["name"]), kind="command", command=command, markers=list(scenario.get("markers", [])))
    cwd = root
    with tempfile.TemporaryDirectory(prefix="elims-bench-") as temporary:
        if scenario.get("fixture"):
            cwd = Path(temporary)
            FIXTURES[str(scenario["fixture"])](cwd)
        started = time.perf_counter()
        raw = runner(shlex.split(command), cwd, env)
        row.raw_seconds = round(time.perf_counter() - started, 3)
        raw_text = (raw.stdout or "") + (raw.stderr or "")
        row.raw_bytes, row.raw_exit = len(raw_text.encode()), raw.returncode
        row.missing_raw = missing(row.markers, raw_text)
        rtk_env = {**env, external_tools.RTK_SWITCH: "1"} if force_rtk else dict(env)
        rewrite = external_tools.rtk_policy(command, root, rtk_env) if force_rtk else None
        result = external_tools.rtk_rewrite(command, root, rtk_env) if rewrite and rewrite.command else rewrite
        row.reason = result.reason if result else "RTK not requested"
        if (result is None or result.command is None) and scenario.get("rtk_command"):
            binary = external_tools.rtk_binary(rtk_env)
            if binary and external_tools.rtk_version(binary) == external_tools.RTK_VERSION:
                words = [binary if word == "rtk" else word for word in shlex.split(str(scenario["rtk_command"]))]
                probe = " ".join(shlex.quote(word.replace("__ROOT__", str(root))) for word in words)
                result = external_tools.Rewrite(probe, f"probe of an excluded command ({row.reason})")
                row.reason = result.reason
        if result is None or result.command is None:
            row.compact_bytes, row.compact_exit, row.compact_seconds = row.raw_bytes, row.raw_exit, row.raw_seconds
            row.missing_compact = list(row.missing_raw)
            return row
        row.rewritten = True
        started = time.perf_counter()
        compact = runner(shlex.split(result.command), cwd, {**rtk_env, **external_tools.rtk_environment(root)})
        row.compact_seconds = round(time.perf_counter() - started, 3)
        compact_text = (compact.stdout or "") + (compact.stderr or "")
        row.compact_bytes, row.compact_exit = len(compact_text.encode()), compact.returncode
        row.missing_compact = missing(row.markers, compact_text)
    return row


# --- Context Mode scenarios -----------------------------------------------


def mcp_session(server: Sequence[str], cwd: Path, env: Mapping[str, str]) -> Callable[[str, dict[str, Any]], str]:
    """Start a stdio MCP server and return a function that calls one tool and returns its text."""
    process = subprocess.Popen(  # noqa: S603
        list(server), cwd=cwd, env=dict(env), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    )
    if process.stdin is None or process.stdout is None:
        raise RuntimeError("the MCP server has no stdio pipes")
    counter = iter(range(1, 1_000_000))

    def request(method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        number = next(counter)
        message = {"jsonrpc": "2.0", "id": number, "method": method, "params": params or {}}
        process.stdin.write(json.dumps(message) + "\n")  # type: ignore[union-attr]
        process.stdin.flush()  # type: ignore[union-attr]
        while True:
            line = process.stdout.readline()  # type: ignore[union-attr]
            if not line:
                raise RuntimeError("the MCP server stopped")
            reply = json.loads(line)
            if reply.get("id") == number:
                return dict(reply)

    request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "bench"}})
    process.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
    process.stdin.flush()

    def call(name: str, arguments: dict[str, Any]) -> str:
        if name in external_tools.CONTEXT_MODE_DENIED:
            raise ValueError(f"{name} is denied in ELIMS")
        reply = request("tools/call", {"name": name, "arguments": arguments})
        content = (reply.get("result") or {}).get("content") or []
        return "".join(str(part.get("text", "")) for part in content if isinstance(part, dict))

    call.process = process  # type: ignore[attr-defined]
    return call


def run_context_mode(scenario: Mapping[str, Any], server: Sequence[str] | None, env: Mapping[str, str]) -> Row:
    row = Row(
        name=str(scenario["name"]),
        kind="context-mode",
        command=f"ctx_index + ctx_search {scenario.get('queries')}",
        markers=list(scenario.get("markers", [])),
    )
    with tempfile.TemporaryDirectory(prefix="elims-bench-cm-") as temporary:
        project = Path(temporary) / "project"
        project.mkdir()
        FIXTURES[str(scenario["fixture"])](project)
        target = project / str(scenario["file"])
        raw_text = target.read_text(encoding="utf-8")
        row.raw_bytes, row.raw_exit = len(raw_text.encode()), 0
        row.missing_raw = missing(row.markers, raw_text)
        if not server:
            row.reason = "no Context Mode server given (--context-mode-server)"
            row.compact_bytes, row.compact_exit, row.missing_compact = row.raw_bytes, 0, list(row.missing_raw)
            return row
        data = Path(temporary) / "data"
        server_env = {**env, "CONTEXT_MODE_DATA_DIR": str(data), "CLAUDE_PROJECT_DIR": str(project)}
        call = mcp_session(server, project, server_env)
        try:
            started = time.perf_counter()
            text = call("ctx_index", {"path": str(scenario["file"]), "source": str(scenario["file"])})
            text += call("ctx_search", {"queries": list(scenario["queries"])})
            row.compact_seconds = round(time.perf_counter() - started, 3)
        finally:
            call.process.terminate()  # type: ignore[attr-defined]
        row.rewritten, row.reason = True, "indexed and searched"
        row.compact_bytes, row.compact_exit = len(text.encode()), 0
        row.missing_compact = missing(row.markers, text)
    return row


# --- Sessions -------------------------------------------------------------


def configuration(label: Mapping[str, Any] | None) -> str:
    label = label or {}
    rtk, context_mode = bool(label.get("rtk")), bool(label.get("context_mode"))
    if rtk and context_mode:
        return "rtk+context-mode"
    return "rtk" if rtk else "context-mode" if context_mode else "baseline"


def read_records(paths: Iterable[Path]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for path in paths:
        files = sorted(path.rglob("metrics.md")) if path.is_dir() else [path]
        for file in files:
            match = METRICS_BLOCK.search(file.read_text(encoding="utf-8"))
            if match:
                record = json.loads(match.group(1))
                for chapter in record.get("chapters", []):
                    stream = file.parent / f"{chapter.get('chapter')}.jsonl"
                    if stream.is_file():
                        chapter |= stream_details(stream.read_text(encoding="utf-8"))
                records.append(record)
    return records


def stream_details(stream: str) -> dict[str, int]:
    """Count tool calls and cache-creation tokens in one session's ``stream-json`` log."""
    tool_calls = cache_creation = 0
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "assistant":
            content = (event.get("message") or {}).get("content") or []
            tool_calls += sum(1 for part in content if isinstance(part, dict) and part.get("type") == "tool_use")
        if event.get("type") == "result":
            cache_creation = int((event.get("usage") or {}).get("cache_creation_input_tokens") or 0)
    return {"tool_calls": tool_calls, "cache_creation_tokens": cache_creation}


def accepted(record: Mapping[str, Any]) -> bool:
    return str(record.get("outcome", "")).startswith(("ready-to-merge", "ready-for-human-acceptance"))


def summarize_sessions(records: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    groups: dict[str, list[Mapping[str, Any]]] = {}
    for record in records:
        groups.setdefault(configuration(record.get("external_tools")), []).append(record)
    summary: dict[str, dict[str, Any]] = {}
    for name, items in groups.items():
        chapters = [chapter for item in items for chapter in item.get("chapters", [])]

        def total(key: str, rows: list[Mapping[str, Any]] = chapters) -> float:
            return sum(float(row.get(key) or 0) for row in rows)

        wins = [item for item in items if accepted(item)]
        first_pass = [item for item in wins if all(int(c.get("rounds") or 0) <= 1 for c in item.get("chapters", []))]
        cost = total("cost_usd")
        summary[name] = {
            "runs": len(items),
            "accepted": len(wins),
            "first_pass_accepted": len(first_pass),
            "uncached_input_tokens": int(total("input_tokens") - total("cache_creation_tokens")),
            "cache_creation_tokens": int(total("cache_creation_tokens")),
            "cache_read_tokens": int(total("cached_tokens")),
            "output_tokens": int(total("output_tokens")),
            "tool_calls": int(total("tool_calls")),
            "correction_rounds": int(total("rounds")),
            "cost_usd": round(cost, 4),
            "duration_s_median": statistics.median([float(item.get("duration_s") or 0) for item in items]),
            "cost_per_accepted_leaf_usd": round(cost / len(wins), 4) if wins else None,
        }
    return summary


# --- Output ---------------------------------------------------------------


def markdown(rows: Sequence[Row]) -> str:
    lines = [
        "| Scenario | Kind | Rewritten | Raw B | Compact B | Saved | Exit kept | Evidence kept | Note |",
        "| --- | --- | --- | ---: | ---: | ---: | --- | --- | --- |",
    ]
    for row in rows:
        lost = ", ".join(sorted(set(row.missing_compact) - set(row.missing_raw)))
        lines.append(
            f"| {row.name} | {row.kind} | {'yes' if row.rewritten else 'no'} | {row.raw_bytes} | {row.compact_bytes} "
            f"| {row.saved_percent}% | {'yes' if row.exit_preserved else 'NO'} "
            f"| {'yes' if row.evidence_complete else 'NO: ' + lost} | {row.reason} |"
        )
    return "\n".join(lines) + "\n"


def plan_text(revision: str, model: str, repeats: int, issue: str) -> str:
    lines = [
        "# External token tools: four-configuration protocol",
        "",
        f"Revision: {revision}. Model: {model} for every chapter. Repeats: {repeats} per configuration.",
        "Use the same leaf, the same revision, and the same Claude Code version in every run.",
        "Reset the leaf branch between runs. Keep human acceptance out of the measurement:",
        "the run ends at ready-to-merge or ready-for-human-acceptance.",
        "",
    ]
    for name, env in CONFIGURATIONS.items():
        assignments = " ".join(f"{key}={value}" for key, value in env.items())
        for repeat in range(1, repeats + 1):
            log = f"artifacts/external-tools-bench/{name}/{repeat}"
            lines.append(
                f"{assignments} ELIMS_AFK_MODEL={model} ".lstrip()
                + "uv run python .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py "
                + f"--issue {issue} --base {revision} --log-dir {log}"
            )
    lines += [
        "",
        "Then summarize:",
        "uv run python .claude/skills/sw-factory/skills/shared/scripts/external_tools_bench.py sessions "
        "artifacts/external-tools-bench",
    ]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    outputs = sub.add_parser("outputs", help="measure command output with and without the tools")
    outputs.add_argument("--scenarios", type=Path, default=SCENARIOS)
    outputs.add_argument("--root", type=Path, default=ROOT)
    outputs.add_argument("--only", nargs="*", help="scenario names to run")
    outputs.add_argument("--context-mode-server", help="command that starts the pinned Context Mode MCP server")
    outputs.add_argument("--out", type=Path, help="write report.json and report.md here")
    sessions = sub.add_parser("sessions", help="summarize afk_delivery metrics by configuration")
    sessions.add_argument("paths", nargs="+", type=Path)
    plan = sub.add_parser("plan", help="print the four-configuration protocol")
    plan.add_argument("--revision", default="origin/main")
    plan.add_argument("--model", default="claude-sonnet-5-5")
    plan.add_argument("--repeats", type=int, default=3)
    plan.add_argument("--issue", default="<leaf>")
    args = parser.parse_args(argv)

    if args.action == "plan":
        print(plan_text(args.revision, args.model, args.repeats, args.issue), end="")
        return 0
    if args.action == "sessions":
        print(json.dumps(summarize_sessions(read_records(args.paths)), indent=2))
        return 0

    scenarios = json.loads(args.scenarios.read_text(encoding="utf-8"))["scenarios"]
    if args.only:
        scenarios = [scenario for scenario in scenarios if scenario["name"] in args.only]
    env = dict(os.environ)
    server = shlex.split(args.context_mode_server) if args.context_mode_server else None
    rows: list[Row] = []
    for scenario in scenarios:
        if scenario.get("kind") == "context-mode":
            rows.append(run_context_mode(scenario, server, env))
        elif scenario.get("requires") and not shutil.which(str(scenario["requires"])):
            rows.append(Row(str(scenario["name"]), "command", str(scenario["command"]), reason="tool not installed"))
        else:
            rows.append(run_command(scenario, args.root.resolve(), env, default_runner, force_rtk=True))
    report = {"tools": external_tools.status(args.root.resolve()), "rows": [row.as_dict() for row in rows]}
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        (args.out / "report.md").write_text(markdown(rows), encoding="utf-8")
    print(markdown(rows), end="")
    return 0 if all(row.exit_preserved and row.evidence_complete for row in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
