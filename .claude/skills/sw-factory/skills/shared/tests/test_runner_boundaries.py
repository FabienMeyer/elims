"""Characterize the AFK runner split without calling a provider."""

import ast
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def test_delivery_transitions(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from runner_publication import TRANSITIONS, resume_status

    assert TRANSITIONS == {
        "ch05": ("Technical verification",),
        "ch06": ("Agent system validation", "Technical documentation"),
        "ch07": ("Human acceptance",),
        "automatic": ("Ready to merge",),
    }
    assert resume_status(set()) == "Ready to implement"
    assert resume_status({"ch05"}) == "Technical verification"
    assert resume_status({"ch06", "ch05"}) == "Technical documentation"
    assert resume_status({"ch05", "ch06", "ch07"}) == "Human acceptance"


def test_publication_imports_without_session(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    monkeypatch.delitem(sys.modules, "runner_publication", raising=False)
    for name in ("afk_delivery", "runner_session", "session_stream"):
        monkeypatch.setitem(sys.modules, name, None)
    import runner_publication

    assert not hasattr(runner_publication.PublicationRunner, "claude")


def test_gate_inputs_are_data_only(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from runner_gates import changed_paths, verification_verdict

    tree = ast.parse((SCRIPTS / "runner_gates.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.module in {"__future__", "dataclasses"}
        if isinstance(node, ast.Import):
            assert all(alias.name == "re" for alias in node.names)
    assert changed_paths("b\na\n", "b\nc\n") == ["a", "b", "c"]
    assert verification_verdict("ok", "pass") == "ok"
    assert verification_verdict("ok", "escalate") == "verification-confidence-escalate"
    assert verification_verdict("verification-and-validation-escalated", "pass") == (
        "verification-evidence-invalid: escalated without a recorded limitation"
    )
