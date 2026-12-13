"""Tests for the config-protection and frontend type-check hooks adapted from everything-claude-code."""

from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

HOOKS = Path(__file__).resolve().parents[1] / "hooks"
REPO_FRONTEND = Path(__file__).resolve().parents[6] / "frontend"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, HOOKS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


protect = load("protect_config")
typecheck = load("frontend_typecheck")

PYPROJECT = """[project]
name = "demo"
dependencies = ["fastapi"]

[tool.ruff]
line-length = 120

[tool.pytest.ini_options]
testpaths = ["tests"]

[tool.coverage.run]
source = ["app"]

[tool.coverage.report]
fail_under = 80
"""


def run_hook(module: ModuleType, monkeypatch: pytest.MonkeyPatch, payload: dict[str, object]) -> int:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    return int(module.main())


def edit(path: Path, old: str, new: str) -> dict[str, object]:
    return {"tool_name": "Edit", "tool_input": {"file_path": str(path), "old_string": old, "new_string": new}}


# --------------------------------------------------------------------------- protect_config


@pytest.fixture
def pyproject(tmp_path: Path) -> Path:
    path = tmp_path / "pyproject.toml"
    path.write_text(PYPROJECT, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("line-length = 120", "line-length = 200"),
        ("fail_under = 80", "fail_under = 10"),
        ("[tool.ruff]\nline-length = 120\n", '[tool.ruff]\nline-length = 120\nextend-ignore = ["S"]\n'),
    ],
)
def test_protect_blocks_checker_tables_in_pyproject(
    pyproject: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], old: str, new: str
) -> None:
    monkeypatch.delenv(protect.OVERRIDE, raising=False)
    assert run_hook(protect, monkeypatch, edit(pyproject, old, new)) == 2
    assert "pyproject.toml" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('dependencies = ["fastapi"]', 'dependencies = ["fastapi", "httpx"]'),
        ('testpaths = ["tests"]', 'testpaths = ["tests", "more"]'),
        ('source = ["app"]', 'source = ["app", "elims_new"]'),
        ("absent text", "anything"),
    ],
)
def test_protect_allows_other_pyproject_edits(
    pyproject: Path, monkeypatch: pytest.MonkeyPatch, old: str, new: str
) -> None:
    monkeypatch.delenv(protect.OVERRIDE, raising=False)
    assert run_hook(protect, monkeypatch, edit(pyproject, old, new)) == 0


def test_protect_checks_multiedit_and_write(pyproject: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(protect.OVERRIDE, raising=False)
    edits = [
        {"old_string": 'dependencies = ["fastapi"]', "new_string": "dependencies = []"},
        {"old_string": "line-length = 120", "new_string": "line-length = 90"},
    ]
    multi = {"tool_name": "MultiEdit", "tool_input": {"file_path": str(pyproject), "edits": edits}}
    assert run_hook(protect, monkeypatch, multi) == 2
    rewritten = PYPROJECT.replace('"fastapi"', '"fastapi", "httpx"')
    write = {"tool_name": "Write", "tool_input": {"file_path": str(pyproject), "content": rewritten}}
    assert run_hook(protect, monkeypatch, write) == 0


def test_protect_blocks_dedicated_config_files_but_allows_creation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(protect.OVERRIDE, raising=False)
    biome = tmp_path / "biome.json"
    write = {"tool_name": "Write", "tool_input": {"file_path": str(biome), "content": "{}"}}
    assert run_hook(protect, monkeypatch, write) == 0
    biome.write_text("{}", encoding="utf-8")
    assert run_hook(protect, monkeypatch, edit(biome, "{}", '{"linter": {"enabled": false}}')) == 2
    other = tmp_path / "app.ts"
    other.write_text("x", encoding="utf-8")
    assert run_hook(protect, monkeypatch, edit(other, "x", "y")) == 0


def test_protect_override_allows_the_edit(pyproject: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(protect.OVERRIDE, "1")
    assert run_hook(protect, monkeypatch, edit(pyproject, "line-length = 120", "line-length = 200")) == 0


# --------------------------------------------------------------------------- frontend_typecheck


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)  # noqa: S603, S607


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    git(tmp_path, "init", "-q")
    (tmp_path / "frontend" / "src").mkdir(parents=True)
    (tmp_path / "README.md").write_text("x\n", encoding="utf-8")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.setattr(typecheck.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    return tmp_path


def test_typecheck_lists_only_changed_frontend_typescript(repo: Path) -> None:
    (repo / "frontend" / "src" / "App.tsx").write_text("x", encoding="utf-8")
    (repo / "frontend" / "src" / "style.css").write_text("x", encoding="utf-8")
    (repo / "backend.ts").write_text("x", encoding="utf-8")
    assert typecheck.changed_typescript(repo) == [repo / "frontend" / "src" / "App.tsx"]


def test_typecheck_runs_once_per_state_and_reports_errors(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    source = repo / "frontend" / "src" / "App.tsx"
    source.write_text("const x: number = 'a'\n", encoding="utf-8")
    runs: list[list[str]] = []
    real_run = subprocess.run

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if command[0] == "git":
            return real_run(command, **kwargs)  # type: ignore[call-overload,no-any-return]
        runs.append(command)
        return subprocess.CompletedProcess(command, 2, "src/App.tsx(1,7): error TS2322", "")

    monkeypatch.setattr(typecheck, "tsc_command", lambda frontend: ["tsc", "-b"])
    monkeypatch.setattr(typecheck.subprocess, "run", fake_run)
    payload = {"session_id": "s1", "stop_hook_active": False}
    assert run_hook(typecheck, monkeypatch, payload) == 2
    assert "TS2322" in capsys.readouterr().err
    assert run_hook(typecheck, monkeypatch, payload) == 0
    assert len(runs) == 1
    source.write_text("const x: number = 1\n", encoding="utf-8")
    assert run_hook(typecheck, monkeypatch, payload) == 2
    assert len(runs) == 2


def test_typecheck_skips_continued_stops_and_missing_typescript(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (repo / "frontend" / "src" / "App.tsx").write_text("x", encoding="utf-8")
    assert run_hook(typecheck, monkeypatch, {"stop_hook_active": True}) == 0
    assert run_hook(typecheck, monkeypatch, {"session_id": "s"}) == 0


@pytest.mark.skipif(typecheck.tsc_command(REPO_FRONTEND) is None, reason="frontend dependencies are not installed")
def test_typecheck_runs_real_tsc(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    frontend = repo / "frontend"
    (frontend / "tsconfig.json").write_text(
        json.dumps({"compilerOptions": {"strict": True, "noEmit": True}, "include": ["src"]}), encoding="utf-8"
    )
    command = typecheck.tsc_command(REPO_FRONTEND)
    monkeypatch.setattr(typecheck, "tsc_command", lambda root: command)
    (frontend / "src" / "bad.ts").write_text("export const x: number = 'a'\n", encoding="utf-8")
    assert run_hook(typecheck, monkeypatch, {"session_id": "real"}) == 2
    assert "TS2322" in capsys.readouterr().err
    (frontend / "src" / "bad.ts").write_text("export const x: number = 1\n", encoding="utf-8")
    assert run_hook(typecheck, monkeypatch, {"session_id": "real"}) == 0
