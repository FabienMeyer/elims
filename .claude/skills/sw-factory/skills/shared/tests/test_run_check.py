"""Tests for the compact check runner."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_check.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("run_check", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


check = load()
PY = sys.executable


def repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)  # noqa: S603, S607
    (tmp_path / "src.py").write_text("VALUE = 1\n", encoding="utf-8")
    return tmp_path


def script(tmp_path: Path, body: str) -> list[str]:
    path = tmp_path / "tool.py"
    path.write_text(body, encoding="utf-8")
    return [PY, str(path)]


def test_preserves_exit_code_and_extracts_the_failure_not_the_tail(tmp_path: Path) -> None:
    root = repo(tmp_path)
    body = (
        "import sys\n"
        "print('collected 40 items')\n"
        "for i in range(200): print(f'noise {i}')\n"
        "print('FAILED tests/test_a.py::test_x - AssertionError: 1 != 2')\n"
        "for i in range(100): print(f'more noise {i}')\n"
        "print('1 failed, 39 passed in 0.5s')\n"
        "sys.exit(3)\n"
    )
    result = check.run(script(tmp_path, body), name="unit", log_dir=tmp_path / "logs", root=root)
    assert result["exit_code"] == 3
    assert result["status"] == "failed"
    assert result["counts"] == {"failed": 1, "passed": 39}
    assert any("FAILED tests/test_a.py::test_x" in line for line in result["failures"])
    assert len(result["failures"]) < 30
    log = Path(result["log"]).read_text(encoding="utf-8")
    assert "noise 199" in log and "more noise 99" in log  # the complete output is the evidence
    assert result["output_lines"] == 303


def test_passing_result_is_short(tmp_path: Path) -> None:
    root = repo(tmp_path)
    result = check.run(script(tmp_path, "print('3 passed in 0.1s')\n"), name="ok", log_dir=tmp_path / "l", root=root)
    assert result["status"] == "passed"
    assert "failures" not in result and "tail" not in result
    assert result["counts"] == {"passed": 3}


def test_redacts_secrets_in_log_and_result(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = repo(tmp_path)
    monkeypatch.setenv("MY_SERVICE_TOKEN", "supersecretvalue123")
    body = (
        "import sys\n"
        "print('token supersecretvalue123')\n"
        "print('key ghp_' + 'a' * 36)\n"
        "print('Authorization: Bearer abc.def.ghi')\n"
        "print('error: boom')\n"
        "sys.exit(1)\n"
    )
    result = check.run(script(tmp_path, body), name="secret", log_dir=tmp_path / "l", root=root)
    text = Path(result["log"]).read_text(encoding="utf-8") + json.dumps(result)
    assert "supersecretvalue123" not in text
    assert "ghp_aaaa" not in text
    assert "abc.def.ghi" not in text
    assert "[REDACTED]" in text


def test_timeout_stops_the_command(tmp_path: Path) -> None:
    root = repo(tmp_path)
    body = "import time\nprint('start', flush=True)\ntime.sleep(30)\n"
    result = check.run(script(tmp_path, body), name="slow", log_dir=tmp_path / "l", root=root, timeout=1)
    assert result["exit_code"] == check.TIMEOUT_EXIT
    assert result["status"] == "timeout"
    assert result["duration_s"] < 20


def test_missing_command(tmp_path: Path) -> None:
    result = check.run(["no-such-tool-elims"], name="x", log_dir=tmp_path / "l", root=repo(tmp_path))
    assert result["exit_code"] == check.NOT_FOUND_EXIT


def test_reuse_only_for_identical_inputs_and_only_when_allowed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = repo(tmp_path)
    monkeypatch.chdir(root)
    monkeypatch.delenv("ELIMS_CHECK_REUSE", raising=False)
    counter = tmp_path / "runs.txt"
    command = script(tmp_path, f"open(r'{counter}', 'a').write('x')\nprint('1 passed')\n")
    options = {"name": "c", "log_dir": tmp_path / "l", "root": root, "inputs": ["src.py"]}
    first = check.run(command, reuse=True, **options)
    second = check.run(command, reuse=True, **options)
    assert first["reused"] is False and second["reused"] is True
    assert counter.read_text() == "x"
    (root / "src.py").write_text("VALUE = 2\n", encoding="utf-8")
    third = check.run(command, reuse=True, **options)
    assert third["reused"] is False and third["cache_key"] != first["cache_key"]
    monkeypatch.setenv("ELIMS_CHECK_REUSE", "off")
    fourth = check.run(command, reuse=True, **options)
    assert fourth["reused"] is False and "cache_key" not in fourth
    assert counter.read_text() == "xxx"


def test_failures_are_never_reused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = repo(tmp_path)
    monkeypatch.chdir(root)
    monkeypatch.delenv("ELIMS_CHECK_REUSE", raising=False)
    command = script(tmp_path, "import sys\nprint('error')\nsys.exit(1)\n")
    options = {"name": "f", "log_dir": tmp_path / "l", "root": root, "reuse": True}
    assert check.run(command, **options)["reused"] is False
    assert check.run(command, **options)["reused"] is False


def test_cli_exits_with_the_command_code(tmp_path: Path) -> None:
    root = repo(tmp_path)
    body = "import sys\nsys.exit(5)\n"
    command = [PY, str(SCRIPT), "--root", str(root), "--log-dir", str(tmp_path / "l"), "--", *script(tmp_path, body)]
    completed = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    assert completed.returncode == 5
    assert json.loads(completed.stdout)["exit_code"] == 5


def test_noise_cannot_push_out_the_failure_or_the_summary() -> None:
    lines = [f"ERROR app.db connection retry {i}" for i in range(80)]
    lines += ["", "FAILED tests/test_x.py::test_y - assert 1 == 2", "=== 1 failed, 9 passed in 1.0s ==="]
    selected = check.extract_failures(lines)
    assert len([line for line in selected if not line.startswith("...")]) <= check.MAX_FAILURE_LINES
    assert any("FAILED tests/test_x.py::test_y" in line for line in selected)
    assert any("1 failed, 9 passed" in line for line in selected)
    assert selected[-1].startswith("... (") and "more matching lines" in selected[-1]


def test_reuse_is_refused_outside_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ELIMS_CHECK_REUSE", raising=False)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    command = script(tmp_path, "print('1 passed')\n")
    first = check.run(command, name="n", log_dir=Path("logs"), root=tmp_path, reuse=True)
    second = check.run(command, name="n", log_dir=Path("logs"), root=tmp_path, reuse=True)
    assert first["reused"] is False and second["reused"] is False
    assert Path(first["log"]).parent == tmp_path / "logs"
