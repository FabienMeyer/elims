"""Offline runtime qualification and session identity checks."""

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import claude_runtime as runtime  # noqa: E402
import usage_metrics  # noqa: E402
from run_manifest import session_manifest  # noqa: E402


def test_local_floor_and_no_ceiling():
    for value in ("2.1.100", "2.1.999", "3.0.0"):
        assert runtime.validate(value + " (Claude Code)", " ".join(runtime.FLAGS), "2.1.100") == value
    for value in ("latest", "2.1.99", "2.1.355-dev", "2.1.1000 trailing", ""):
        with pytest.raises(ValueError):
            runtime.validate(value, " ".join(runtime.FLAGS), "2.1.100")
    with pytest.raises(ValueError):
        runtime.validate("2.1.355", "--version", "2.1.100")


def test_promotion_and_rollback(tmp_path, monkeypatch):
    policy = tmp_path / "policy.json"
    initial = {"minimum": "2.1.100", "reference": "2.1.150", "previous": None}
    policy.write_text(json.dumps(initial))
    monkeypatch.setattr(runtime, "probe", lambda *_: "2.1.355")
    runtime.change(policy, "promote")
    assert json.loads(policy.read_text())["reference"] == "2.1.355"
    runtime.change(policy, "rollback")
    assert json.loads(policy.read_text())["reference"] == "2.1.150"
    before = policy.read_bytes()
    monkeypatch.setattr(runtime, "probe", lambda *_: pytest.fail("no probe"))
    with pytest.raises(ValueError):
        runtime.change(policy, "rollback")
    assert policy.read_bytes() == before


def test_model_evidence():
    events = [{"type": "assistant", "message": {"model": "actual"}}, {"type": "result", "modelUsage": {"other": {}}}]
    assert usage_metrics.observed_models("\n".join(map(json.dumps, events))) == ["actual", "other"]
    assert usage_metrics.observed_models("") == []


def test_distinct_identity(tmp_path):
    first = session_manifest(tmp_path, {"version": "2.1.355", "actual_models": ["a"]})
    second = session_manifest(tmp_path, {"version": "2.1.355", "actual_models": ["b"]})
    assert first.directory != second.directory
    assert first.events[0]["data"]["identity"]["actual_models"] == ["a"]


def test_fallback_only_uses_reviewed_versions(tmp_path, monkeypatch):
    path = tmp_path / "policy.json"
    policy = {"minimum": "2.1.100", "reference": None, "previous": None}
    path.write_text(json.dumps(policy))
    calls = []
    monkeypatch.setattr(runtime.subprocess, "run", lambda cmd, **kw: calls.append(cmd[-1]))
    with pytest.raises(ValueError):
        runtime.install(path)
    assert not calls
    policy.update(reference="2.1.355", previous="2.1.150")
    path.write_text(json.dumps(policy))
    monkeypatch.setattr(runtime, "probe", lambda *_: "2.1.150")
    assert runtime.install(path) == "2.1.150"
    assert calls == ["@anthropic-ai/claude-code@2.1.355", "@anthropic-ai/claude-code@2.1.150"]
    policy.update(reference="latest")
    path.write_text(json.dumps(policy))
    with pytest.raises(ValueError):
        runtime.install(path)
    assert len(calls) == 2


def test_session_identity_and_dry_run(tmp_path):
    import argparse
    import subprocess

    from runner_gates import CHAPTERS
    from runner_session import Runner

    def execute(cmd, _cwd):
        event = {"type": "result", "result": "VERDICT: implementation-complete", "modelUsage": {"observed": {}}}
        return subprocess.CompletedProcess(cmd, 0, json.dumps(event), "")

    args = argparse.Namespace(permission_mode="auto", max_turns=4, model="requested")
    for dry in (False, True):
        runner = Runner(tmp_path, False, dry, tmp_path / "logs", execute=execute)
        runner.claude(CHAPTERS["ch05"], "private prompt", args)
        event = runner.runtime_event
        assert event["kind"] == "run-started"
        identity = event["data"]["identity"]
        assert identity["requested_model"] == "requested"
        assert identity["actual_models"] == ([] if dry else ["observed"])
        assert identity["max_turns"] == 4 and identity["permission_mode"] == "auto"
        assert len(identity["prompt_sha256"]) == len(identity["plugin_sha256"]) == 64
        assert "private prompt" not in json.dumps(event)
        assert {"external_tools", "effort", "policy_version", "claude_code_version"} <= identity.keys()
        if not dry:
            assert json.loads(runner.handoff_stream("ch05").splitlines()[0]) == event


def test_hidden_turn_limit_is_not_a_help_requirement():
    visible = " ".join(runtime.FLAGS - {"--max-turns"})
    assert runtime.validate("2.1.355", visible, "2.1.100") == "2.1.355"
    with pytest.raises(ValueError):
        runtime.validate("2.1.355", visible.replace("--plugin-dir", ""), "2.1.100")


def test_session_permission_evidence():
    from runner_session import session_outcome

    init = {"type": "system", "subtype": "init", "plugins": [{"name": "sw-factory"}], "permissionMode": "auto"}
    ok = {"type": "result", "subtype": "success", "is_error": False}

    def run(*events):
        return session_outcome("\n".join(map(json.dumps, events)), 0, expected_mode="auto", require_init=True)

    assert run(init, ok).classify(True) == "verdict"
    assert run({**init, "permissionMode": "default"}, ok).classify(True) == "error"
    denied = run(init, {"type": "system", "subtype": "permission_denied"}, ok)
    assert denied.denials == 1 and denied.classify(True) == "error"
    assert run(init, {**ok, "permission_denials": [{}]}).classify(True) == "error"


def test_restricted_skill_real_refusal_shape(tmp_path):
    import hashlib
    import subprocess

    import skill_runtime_check as probe

    def message(kind, **values):
        return {"type": kind, "session_id": "session", **values}

    call = {"type": "tool_use", "name": "Skill", "id": "abc", "input": {"skill": probe.TARGET}}
    reply = {
        "type": "tool_result",
        "tool_use_id": "abc",
        "is_error": True,
        "content": f"Skill {probe.TARGET} cannot be used with Skill tool due to disable-model-invocation.",
    }
    events = [
        message("system", subtype="init"),
        message("system", subtype="status"),
        message("assistant", message={"content": [call]}),
        message("user", message={"content": [reply]}),
        message("result", subtype="success", is_error=False),
    ]
    events[0]["claude_code_version"] = "2.1.324"
    events.insert(2, message("rate_limit_event", rate_limit_info={"status": "allowed"}))
    refusal = reply["content"]
    reply["content"] = [{"type": "text", "text": refusal + " Ask the user to run private-fixture."}]
    assert probe.classify(events) == "blocked"

    def simulate(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 0, "\n".join(map(json.dumps, events)), "")

    record = probe.run(tmp_path, "a" * 40, "2.1.324", simulate).read_text()
    assert "Mode: simulated" in record and "Observation: blocked" in record
    assert refusal + " [redacted]" in record and "private-fixture" not in record
    assert hashlib.sha256(b"abc").hexdigest() in record
    events[2]["rate_limit_info"]["status"] = "rejected"
    assert probe.classify(events) == "inconclusive"
    events.pop(2)
    reply["is_error"] = False
    assert probe.classify(events) == "inconclusive"
    reply["is_error"] = True
    reply["tool_use_id"] = "other"
    assert probe.classify(events) == "inconclusive"
