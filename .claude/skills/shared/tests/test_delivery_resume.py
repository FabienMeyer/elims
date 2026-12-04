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
