"""Tests for the consolidated skill-structure audit."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "audit_skills.py"


def load():
    spec = importlib.util.spec_from_file_location("audit_skills", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_repository_skills_are_structurally_consistent() -> None:
    assert load().audit() == []


HEADER = "name: sample\ndescription: Example\nmodel: sonnet\ndisable-model-invocation: false"


def define(path: Path, header: str = HEADER, body: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{header}\n---\n{body}\n", encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("before", "after", "rule"),
    [
        ("Example", "[", "yaml"),
        ("Example", "Example\nname: other", "duplicate key"),
        ("Example", "Example\nunknown-key: text", "unknown key"),
        ("false", "'false'", "type"),
        ("sample", "Bad Name", "name"),
        ("sample", "a" * 65, "name"),
        ("Example", "a" * 1025, "description"),
        ("Example", "''", "description"),
        ("model: sonnet", "", "model"),
        ("disable-model-invocation: false", "", "disable-model-invocation"),
        ("sample", "help", "built-in"),
    ],
)
def test_skill_rule(tmp_path: Path, before: str, after: str, rule: str) -> None:
    root = tmp_path / "skills"
    path = define(root / "01-sample/SKILL.md")
    module = load()
    assert module.audit(root) == []
    define(path, HEADER.replace(before, after))
    assert any(line.lower().startswith(f"{path}: {rule}".lower()) for line in module.audit(root))


@pytest.mark.parametrize(
    ("file", "header", "rule"),
    [
        ("commands/status.md", "description: Show", "built-in"),
        ("commands/probe.md", "description: Show\nallowed-tools: 7", "type"),
        ("agents/probe.md", "name: probe\ndescription: Test\ntools: true", "type"),
        ("agents/probe.md", "description: Test", "name"),
        ("agents/probe.md", "name: probe\ndescription: Test\nskills: [absent]", "reference"),
        ("skills/probe/SKILL.md", "name: probe\ndescription: Test\nagent: missing", "reference"),
    ],
)
def test_other_definitions(tmp_path: Path, file: str, header: str, rule: str) -> None:
    root = tmp_path / "skills"
    define(root / "01-sample/SKILL.md")
    path = define(tmp_path / file, header)
    assert any(line.lower().startswith(f"{path}: {rule}".lower()) for line in load().audit(root))


@pytest.mark.parametrize(
    ("body", "rule"),
    [
        ("Invoke `/missing`.", "reference"),
        ("Read `${CLAUDE_SKILL_DIR}/missing.md`.", "reference"),
        ("See [guide](missing.md).", "reference"),
        ("Invoke `/child`.", "invocation"),
        ("Run `/sample`, then `/child`.", "invocation"),
    ],
)
def test_reference(tmp_path: Path, body: str, rule: str) -> None:
    root = tmp_path / "skills"
    define(root / "02-child/SKILL.md", HEADER.replace("sample", "child").replace("false", "true"))
    path = define(root / "01-sample/SKILL.md", body=body)
    assert any(line.lower().startswith(f"{path}: {rule}".lower()) for line in load().audit(root))


def test_valid_definitions(tmp_path: Path) -> None:
    root = tmp_path / "skills"
    define(root / "01-sample/SKILL.md", body="Invoke `/child`. See [guide](guide.md).")
    (root / "01-sample/guide.md").touch()
    define(root / "child/SKILL.md", HEADER.replace("sample", "child"))
    define(tmp_path / "commands/probe.md", "description: Test")
    define(tmp_path / "agents/helper.md", "name: helper\ndescription: Test\nskills: [child]")
    assert load().audit(root) == []


@pytest.mark.parametrize("text", ["no header", "---\nname: x", "---\n- list\n---", "---\n1: bad\n---"])
def test_malformed_header(tmp_path: Path, text: str) -> None:
    root = tmp_path / "skills"
    path = define(root / "01-sample/SKILL.md")
    path.write_text(text, encoding="utf-8")
    assert any(line.startswith(f"{path}: yaml") for line in load().audit(root))


def test_duplicate_name(tmp_path: Path) -> None:
    root = tmp_path / "skills"
    define(root / "01-sample/SKILL.md")
    define(root / "02-other/SKILL.md")
    assert any("duplicate skill name" in line for line in load().audit(root))


def test_no_call_for_paths_or_negative_instructions(tmp_path: Path) -> None:
    root = tmp_path / "skills"
    define(root / "child/SKILL.md", HEADER.replace("sample", "child").replace("false", "true"))
    define(
        root / "01-sample/SKILL.md",
        body="Do not invoke [human-only] `/child`. Run /usr/bin/tool. See [human-only] `/child`.",
    )
    assert load().audit(root) == []


def test_continued_invocation(tmp_path: Path) -> None:
    root = tmp_path / "skills"
    define(root / "child/SKILL.md", HEADER.replace("sample", "child").replace("false", "true"))
    define(root / "01-sample/SKILL.md", body="After approval, continue\n`/child`.")
    assert any("invocation prohibited" in line for line in load().audit(root))


def test_command_skill_collision(tmp_path: Path) -> None:
    root = tmp_path / "skills"
    define(root / "01-sample/SKILL.md")
    define(tmp_path / "commands/sample.md", "description: Test")
    assert any("duplicate slash" in line for line in load().audit(root))


def test_duplicate_agent_and_invalid_folder(tmp_path: Path) -> None:
    root = tmp_path / "skills"
    define(root / "09-sample/SKILL.md", body="A `risk:low` leaf does not enter Chapter 8")
    for name in ["one", "two"]:
        define(tmp_path / f"agents/{name}.md", "name: helper\ndescription: Test")
    findings = load().audit(root)
    assert any("folder must" in line for line in findings)
    assert any("deprecated policy" in line for line in findings)
    assert any("duplicate agent" in line for line in findings)


def test_description_and_name_limits(tmp_path: Path) -> None:
    root = tmp_path / "skills"
    define(root / "01-sample/SKILL.md", HEADER.replace("sample", "a" * 64).replace("Example", "d" * 1024))
    assert load().audit(root) == []


@pytest.mark.parametrize("invalid", [False, True])
def test_cli_exit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], invalid: bool
) -> None:
    module = load()
    root = tmp_path / "skills"
    path = define(root / "01-sample/SKILL.md", HEADER.replace("sample", "BAD" if invalid else "sample"))
    audit_root = module.audit
    monkeypatch.setattr(module, "audit", lambda: audit_root(root))
    monkeypatch.setattr(module, "SKILLS", root)
    assert module.main() == int(invalid)
    output = capsys.readouterr().out
    assert (f"{path}: name" if invalid else "skill audit passed: 1") in output


def test_status_alias() -> None:
    commands = SCRIPT.parents[3] / "commands"
    original = (commands / "status.md").read_bytes()
    assert (commands / "factory-status.md").read_bytes() == original
    assert b"Run `uv run python .claude/skills/sw-factory/skills/shared/scripts/status.py`" in original


def test_status_compatibility_is_narrow(tmp_path: Path) -> None:
    root = tmp_path / "skills"
    define(root / "01-sample/SKILL.md")
    commands = tmp_path / "commands"
    commands.mkdir()
    original = (SCRIPT.parents[3] / "commands/status.md").read_bytes()
    (commands / "status.md").write_bytes(original)
    alias = commands / "factory-status.md"
    alias.write_bytes(original)
    audit = load().audit
    assert audit(root) == []
    alias.write_bytes(original + b"Changed instructions")
    assert any("built-in" in line for line in audit(root))
    alias.write_bytes(original)
    define(commands / "help.md", "description: Help")
    assert any("built-in command collision /help" in line for line in audit(root))


def test_human_only_steps_stay_restricted() -> None:
    root = SCRIPT.parents[2]
    for target in ["specification-shaper", "architecture-shaper", "issue-shaper", "issue-publisher"]:
        (path,) = root.glob(f"*-{target}/SKILL.md")
        assert "disable-model-invocation: true" in path.read_text(encoding="utf-8").split("---")[1]
    for number in ["01", "04"]:
        (path,) = root.glob(f"{number}-*orchestrator/SKILL.md")
        assert "human-only" in path.read_text(encoding="utf-8")


def test_chapter_six_single_caller() -> None:
    root = SCRIPT.parents[2]
    (technical,) = root.glob("06-*-technical-verifier/SKILL.md")
    (orchestrator,) = root.glob("06-*-orchestrator/SKILL.md")
    assert "/electronics-verifier" not in technical.read_text(encoding="utf-8")
    workflow = orchestrator.read_text(encoding="utf-8").split("## Workflow")[1]
    assert workflow.count("/electronics-verifier") == 1
    assert workflow.index("/technical-verifier") < workflow.index("/electronics-verifier")
    assert workflow.index("/electronics-verifier") < workflow.index("/security-verifier")
    triggers = ("hardware_validation", "electronics", "hardware", "KiCad", "SPICE", "BOM", "fabrication", "assembly")
    for trigger in triggers:
        assert trigger in workflow.split("/electronics-verifier")[0]
    assert "exactly once" in workflow
    assert "same anchor" in workflow


def test_matching_non_status_commands_still_collide(tmp_path: Path) -> None:
    root = tmp_path / "skills"
    define(root / "01-sample/SKILL.md")
    for name in ("status", "factory-status"):
        define(tmp_path / f"commands/{name}.md", "description: Unrelated")
    assert any("built-in command collision /status" in line for line in load().audit(root))


def test_disabled_mentions_in_prompts_and_handoffs(tmp_path: Path) -> None:
    root = tmp_path / "skills"
    define(root / "child/SKILL.md", HEADER.replace("sample", "child").replace("false", "true"))
    define(root / "01-sample/SKILL.md", body="Hand off to /child. [human-only] /child and /child.")
    scripts = root / "shared/scripts"
    scripts.mkdir(parents=True)
    (scripts / "afk_example.py").write_text(
        'ENTRY = ChapterRun("start", "/child")\ndef prompt(name):\n    return f"{name} delegates to /child"\n'
    )
    findings = load().audit(root)
    assert sum("invocation prohibited" in item for item in findings) == 3
    assert any("afk_example.py" in item for item in findings)
