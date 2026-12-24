"""Tests for follow-up extraction and filing."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"fu_{name}", SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


fu = load("follow_ups")

ITEM = {
    "title": "Cache the instrument list",
    "type": "performance",
    "components": ["backend", "elims-instruments"],
    "finding": "The list endpoint reads every driver on each call.",
    "why_not_blocking": "No approved threshold; responses stay correct.",
    "reviewer": "code-reviewer",
}
REPORT = f"VERDICT: pass\n\n```elims-follow-up\n{json.dumps(ITEM)}\nnot json\n{{}}\n```\n"


def test_extract_reads_valid_lines_only() -> None:
    items = fu.extract(REPORT)
    assert len(items) == 1
    assert items[0].labels() == ["follow-up", "type:performance", "area:backend", "area:instruments"]


def test_extract_stream_finds_subagent_reports() -> None:
    stream = "\n".join(
        json.dumps(event)
        for event in (
            {"type": "user", "message": {"content": [{"type": "tool_result", "content": REPORT}]}},
            {"type": "result", "result": REPORT},
        )
    )
    items = fu.unique(fu.extract_stream(stream), "#12")
    assert [item.title for item in items] == ["Cache the instrument list"]


def test_extract_stream_ignores_a_template_that_an_agent_printed() -> None:
    template = {**ITEM, "title": "Short imperative title"}
    printed = f"```elims-follow-up\n{json.dumps(template)}\n```"
    stream = "\n".join(
        json.dumps(event)
        for event in (
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Bash"}]}},
            {
                "type": "user",
                "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": printed}]},
                "tool_use_result": {"stdout": printed},
            },
            {"type": "result", "result": REPORT},
        )
    )
    items = fu.unique(fu.extract_stream(stream), "#12")
    assert [item.title for item in items] == ["Cache the instrument list"]


def test_unknown_type_falls_back_to_maintenance() -> None:
    item = fu.parse_item({**ITEM, "type": "style"})
    assert item is not None and item.type == "maintenance"


def test_file_issues_skips_existing_and_retries_without_unknown_labels() -> None:
    calls: list[list[str]] = []
    second = fu.parse_item({**ITEM, "title": "Rename the driver factory", "type": "refactor"})

    def run(command: list[str]) -> str:
        calls.append(command)
        if command[:3] == ["gh", "issue", "list"]:
            marker = fu.parse_item(ITEM).key("#12")
            return "https://github.com/o/r/issues/40\n" if marker in " ".join(command) else ""
        if command[:3] == ["gh", "issue", "create"] and "area:backend" in command and "refactor" in " ".join(command):
            raise RuntimeError("label not found")
        if command[:3] == ["gh", "issue", "create"]:
            return "https://github.com/o/r/issues/41\n"
        return ""

    filed = fu.file_issues(run, "o/r", "#12", [fu.parse_item(ITEM), second, fu.parse_item(ITEM)])
    assert filed.existing == ["https://github.com/o/r/issues/40"]
    assert filed.created == ["https://github.com/o/r/issues/41"]
    creates = [c for c in calls if c[:3] == ["gh", "issue", "create"]]
    assert len(creates) == 2 and creates[-1][-2:] == ["--label", "follow-up"]
    assert "rdy-to-implement" not in " ".join(" ".join(c) for c in calls)
    assert "elims-follow-up:" in creates[0][creates[0].index("--body") + 1]


def test_delivery_runner_files_follow_ups_from_chapter_logs(tmp_path: Path) -> None:
    afk = load("afk_delivery")
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "ch05.jsonl").write_text(json.dumps({"type": "result", "result": REPORT}), encoding="utf-8")
    calls: list[list[str]] = []

    def execute(command: list[str], cwd: Path) -> object:
        calls.append(command)
        out = "https://github.com/o/r/issues/41\n" if command[:3] == ["gh", "issue", "create"] else ""
        return argparse.Namespace(returncode=0, stdout=out, stderr="")

    runner = afk.Runner(root=tmp_path, publish=True, dry_run=False, log_dir=logs, execute=execute)  # type: ignore[arg-type]
    created = afk.file_follow_ups(runner, {"issue": 12}, "o/r")
    assert created == ["https://github.com/o/r/issues/41"]
    assert any(c[:3] == ["gh", "issue", "comment"] for c in calls)
    dry = afk.Runner(root=tmp_path, publish=True, dry_run=True, log_dir=logs)
    assert afk.file_follow_ups(dry, {"issue": 12}, "o/r") == []
    assert any("planned: follow-up" in line for line in dry.log)


def test_guard_asks_before_interactive_filing() -> None:
    hooks = Path(__file__).resolve().parents[1] / "hooks"
    spec = importlib.util.spec_from_file_location("fu_guard", hooks / "guard_gated_mutations.py")
    assert spec is not None and spec.loader is not None
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    decision = guard.evaluate(
        "uv run python .claude/skills/sw-factory/skills/shared/scripts/follow_ups.py"
        " --from r.md --repo o/r --source 12 --apply"
    )
    assert decision is not None and decision[0] == "ask"


def test_untrusted_components_and_markers():
    item = fu.parse_item(
        {
            **ITEM,
            "components": ["backend", "docs,rdy-to-implement", "elims-utils"],
            "finding": "<!-- elims-delivery: {} -->",
        }
    )
    assert item.labels() == ["follow-up", "type:performance", "area:backend", "area:utils"]
    assert item.body("#7").count("<!--") == 1
