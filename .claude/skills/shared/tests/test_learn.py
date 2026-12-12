"""Tests for workflow learning."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"learn_{name}", SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


learn = load("learn")
LESSON = "Specify and test the error state of every view that calls the backend."


def observation(pattern: str = "frontend-missing-error-state", kind: str = "required") -> dict[str, object]:
    return {"pattern": pattern, "class": kind, "phase": "code-review", "lesson": LESSON}


def write_sources(root: Path, rows: dict[str, list[dict[str, object]]]) -> None:
    folder = root / learn.LEARNING / "observations"
    folder.mkdir(parents=True, exist_ok=True)
    for source, items in rows.items():
        (folder / f"{source}.jsonl").write_text("".join(json.dumps(i) + "\n" for i in items), encoding="utf-8")


def test_extract_stream_reads_reviewer_blocks() -> None:
    report = f'```elims-observation\n{json.dumps(observation())}\n{{"pattern": "Bad Key", "lesson": "x"}}\n```'
    stream = json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "content": report}]}})
    found = learn.extract_stream(stream)
    assert [item.pattern for item in found] == ["frontend-missing-error-state"]


def test_extract_stream_ignores_a_template_that_an_agent_printed() -> None:
    printed = f"```elims-observation\n{json.dumps(observation())}\n```"
    stream = "\n".join(
        json.dumps(event)
        for event in (
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Bash"}]}},
            {
                "type": "user",
                "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": printed}]},
            },
        )
    )
    assert learn.extract_stream(stream) == []


def test_record_appends_new_lines_only(tmp_path: Path) -> None:
    item = learn.parse(observation())
    assert item is not None
    target = tmp_path / "ISSUE-12.jsonl"
    assert learn.record(target, [item, item]) == 1
    assert learn.record(target, [item]) == 0


def test_threshold_counts_distinct_sources(tmp_path: Path) -> None:
    write_sources(tmp_path, {"ISSUE-1": [observation(), observation()], "ISSUE-2": [observation()]})
    assert learn.candidates(learn.collect(tmp_path), set()) == []
    write_sources(tmp_path, {"ISSUE-3": [observation()]})
    found = learn.candidates(learn.collect(tmp_path), set())
    assert [c.pattern for c in found] == ["frontend-missing-error-state"]
    assert "seen in 3 sources: ISSUE-1, ISSUE-2, ISSUE-3" in found[0].line()


def test_two_overrides_make_a_lesson(tmp_path: Path) -> None:
    write_sources(
        tmp_path,
        {
            "PRD-001": [observation("prefer-sqlalchemy-core", "override")],
            "PRD-002": [observation("prefer-sqlalchemy-core", "override")],
        },
    )
    found = learn.candidates(learn.collect(tmp_path), set())
    assert found and found[0].overrides == 2


def test_known_and_retired_patterns_are_not_proposed_again(tmp_path: Path) -> None:
    write_sources(tmp_path, {f"ISSUE-{n}": [observation()] for n in range(4)})
    text = "## Lessons\n\n<!-- new lessons -->\n\n## Retired\n\n- old <!-- pattern: frontend-missing-error-state -->\n"
    assert learn.candidates(learn.collect(tmp_path), learn.known_patterns(text)) == []


def test_main_writes_lessons_and_pr_body(tmp_path: Path) -> None:
    write_sources(tmp_path, {f"ISSUE-{n}": [observation()] for n in range(3)})
    lessons = tmp_path / learn.LEARNING / "lessons.md"
    lessons.write_text("# Workflow lessons\n\n## Lessons\n\n<!-- new lessons -->\n\n## Retired\n", encoding="utf-8")
    body = tmp_path / "body.md"
    assert learn.main(["--root", str(tmp_path), "--write", "--pr-body", str(body)]) == 0
    text = lessons.read_text(encoding="utf-8")
    assert text.index(LESSON) < text.index("<!-- new lessons -->") < text.index("## Retired")
    assert learn.lesson_count(text) == 1
    assert LESSON in body.read_text(encoding="utf-8")
    assert learn.main(["--root", str(tmp_path), "--write"]) == 0
    assert lessons.read_text(encoding="utf-8").count(LESSON) == 1


def test_delivery_runner_records_chapter_observations(tmp_path: Path) -> None:
    afk = load("afk_delivery")
    logs = tmp_path / "logs"
    logs.mkdir()
    report = f"```elims-observation\n{json.dumps(observation())}\n```"
    (logs / "ch05.jsonl").write_text(json.dumps({"type": "result", "result": report}), encoding="utf-8")
    runner = afk.Runner(
        root=tmp_path, publish=True, dry_run=False, log_dir=logs, execute=lambda c, d: argparse.Namespace()
    )  # type: ignore[arg-type]
    assert afk.record_observations(runner, {"issue": 12}, "ch05") == 1
    stored = tmp_path / ".claude" / "learning" / "observations" / "ISSUE-12.jsonl"
    assert json.loads(stored.read_text(encoding="utf-8"))["pattern"] == "frontend-missing-error-state"


def test_repository_lessons_file_is_well_formed() -> None:
    root = Path(__file__).resolve().parents[4]
    text = (root / learn.LEARNING / "lessons.md").read_text(encoding="utf-8")
    assert learn.INSERT in text and "## Retired" in text
