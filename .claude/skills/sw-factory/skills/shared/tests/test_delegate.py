"""Tests for the explicit tier delegation of factory side tasks."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "delegate.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("delegate", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


delegate = load()
LOG = (
    "collected 3 items\nFAILED tests/test_a.py::test_x - AssertionError\n"
    "tests/test_a.py:12: in test_x\n1 failed, 2 passed\n"
)


def answer(text: str):  # type: ignore[no-untyped-def]
    calls: list[str] = []

    def chat(prompt: str, source: str, **_: object) -> str:
        calls.append(prompt)
        return text

    chat.calls = calls  # type: ignore[attr-defined]
    return chat


def test_gating_tasks_never_run_and_follow_the_skill_model() -> None:
    assert delegate.TASKS["code-review"].tiers == ("opus",)
    assert delegate.TASKS["system-validation"].tiers == ("sonnet",)
    chat = answer("pass")
    result = delegate.run("security-verification", "diff", chat=chat)
    assert result["status"] == "refused" and result["tier"] == "opus"
    assert chat.calls == []
    assert all("local" not in task.tiers for task in delegate.TASKS.values() if task.gating)


def test_log_summary_is_deterministic_first() -> None:
    chat = answer("unused")
    result = delegate.run("summarize-log", LOG, chat=chat)
    assert result["status"] == "done" and result["tier"] == "deterministic"
    assert "FAILED tests/test_a.py::test_x" in result["answer"]
    assert chat.calls == []


def test_local_summary_with_invented_reference_escalates_without_calling_claude() -> None:
    result = delegate.run("summarize-log", LOG, tier="local", chat=answer("Fails at tests/test_b.py:99"))
    assert result["status"] == "escalate" and result["to"] == "haiku"
    assert "not in the log" in result["attempts"][0]["reason"]


def test_classification_must_be_an_allowed_label() -> None:
    assert delegate.run("classify-failure", LOG, chat=answer("Assertion."))["answer"] == "assertion"
    bad = delegate.run("classify-failure", LOG, chat=answer("probably a bug"))
    assert bad["status"] == "escalate" and bad["to"] == "haiku"


def test_unavailable_local_model_escalates() -> None:
    result = delegate.run("classify-failure", LOG, host="http://127.0.0.1:9", timeout=1)
    assert result["status"] == "escalate"
    assert "unavailable" in result["attempts"][0]["reason"]


def test_exploration_paths_must_exist(tmp_path: Path) -> None:
    (tmp_path / "backend").mkdir()
    (tmp_path / "backend" / "main.py").write_text("", encoding="utf-8")
    good = delegate.run("explore-code", "q", root=tmp_path, chat=answer("backend/main.py entry point"))
    assert good["status"] == "done"
    bad = delegate.run("explore-code", "q", root=tmp_path, chat=answer("backend/ghost.py invented"))
    assert bad["status"] == "escalate"


def test_drafts_are_marked_and_tiers_are_enforced() -> None:
    draft = delegate.run("draft-docs", "change", chat=answer("# Title"))
    assert draft["answer"].startswith("<!-- Local model draft")
    assert delegate.run("draft-docs", "x", tier="deterministic")["status"] == "refused"


def test_a_requested_cloud_tier_is_named_not_called() -> None:
    chat = answer("x")
    result = delegate.run("summarize-log", LOG, tier="haiku", chat=chat)
    assert result == {"task": "summarize-log", "status": "escalate", "to": "haiku", "attempts": []}
    assert chat.calls == []
    assert delegate.run("summarize-log", LOG, tier="opus")["status"] == "refused"
