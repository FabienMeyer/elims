"""Offline contract for the Wave A automation identity. Never use real credentials."""

import json
import sys
from pathlib import Path

import pytest
import yaml

SHARED = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SHARED / "scripts"))
WORKFLOWS = SHARED.parents[4] / ".github/workflows"


@pytest.mark.parametrize("name", ["delivery", "planning", "feature", "label-waves", "merge"])
def test_permissions_and_order(name):
    flow = yaml.safe_load((WORKFLOWS / f"elims-{name}.yml").read_text())
    assert "secrets.ELIMS_AUTOMATION_TOKEN" not in str(flow)
    for key, job in flow["jobs"].items():
        if key == "authorize" and name in {"delivery", "planning", "feature"}:
            checkout, mint, probe = job["steps"][-3:]
            assert checkout["with"] == {"ref": "${{ github.sha }}", "persist-credentials": False}
            assert mint["with"]["permission-contents"] == "read"
            assert "write" not in mint["with"].values()
            assert "ELIMS_BOT_TOKEN" in probe["env"]["GH_TOKEN"]
            assert "git config" not in probe["run"]
            continue
        if not key.startswith(("publish", "merge", "label")):
            assert "ELIMS_APP_PRIVATE_KEY" not in str(job)
            assert "ELIMS_BOT_TOKEN" not in str(job)
            continue
        steps = job["steps"]
        if name == "merge":
            assert steps[1]["env"] == {"TARGET": "${{ github.event.pull_request.base.ref }}"}
            assert "exit 1" in steps[1]["run"]
            steps = [steps[0], *steps[2:]]
        assert "config" in job["needs"]
        assert steps[0]["with"]["persist-credentials"] is False
        assert steps[1]["uses"] == "actions/create-github-app-token@fee1f7d63c2ff003460e3d139729b119787bc349"
        permissions = {k for k in steps[1]["with"] if k.startswith("permission-")}
        assert permissions == {
            "permission-contents",
            "permission-actions",
            "permission-issues",
            "permission-pull-requests",
        }
        assert steps[1]["with"]["permission-actions"] == ("write" if name == "label-waves" else "read")
        assert "automation_identity.py" in steps[2]["run"]
        assert "ELIMS_GATE_OWNERS" in steps[2]["env"]
        for step in steps[2:]:
            if "GH_TOKEN" in step.get("env", {}):
                assert step["env"]["GH_TOKEN"] == steps[2]["env"]["GH_TOKEN"]
                assert "steps.app.outputs.token" in step["env"]["GH_TOKEN"]
                assert "secrets.ELIMS_BOT_TOKEN" in step["env"]["GH_TOKEN"]


def environment(mode="app"):
    return {
        "ELIMS_AUTOMATION_MODE": mode,
        "ELIMS_GATE_OWNERS": "Owner, second",
        "ELIMS_EXPECTED_LOGIN": "factory[bot]" if mode == "app" else "service",
        "APP_SLUG": "factory" if mode == "app" else "",
        "PROJECT_OWNER": "Owner",
        "PROJECT_NUMBER": "14",
        "GITHUB_REPOSITORY": "Owner/repo",
        "GH_TOKEN": "synthetic-token",
    }


def response(login="factory[bot]", writable=True):
    return {"data": {"viewer": {"login": login}, "user": {"projectV2": {"number": 14, "viewerCanUpdate": writable}}}}


@pytest.mark.parametrize(
    "case", ["owner", "second", "app-mismatch", "wrong-viewer", "denied", "missing", "unknown", "empty"]
)
def test_reject_unverified_identity(case):
    import automation_identity as identity

    env = environment()
    result = response()
    if case in {"owner", "second"}:
        env = environment("bot")
        env["ELIMS_EXPECTED_LOGIN"] = case
        result = response(case)
    if case == "app-mismatch":
        env["APP_SLUG"] = "other"
    if case == "wrong-viewer":
        result = response("owner")
    if case == "denied":
        result = response(writable=False)
    if case == "missing":
        result["data"]["user"]["projectV2"] = None
    if case == "unknown":
        env["ELIMS_AUTOMATION_MODE"] = "legacy"
    if case == "empty":
        env["ELIMS_GATE_OWNERS"] = ""
    with pytest.raises(ValueError):
        identity.verify(env, result, "repo, project")


def test_verified_modes_and_bot_scopes():
    import automation_identity as identity

    assert identity.verify(environment(), response(), "") == "factory[bot]"
    assert identity.verify(environment("bot"), response("service"), "repo, project") == "service"
    for scopes in ["", "repo", "repo, project, workflow", "project, repo, admin:org"]:
        with pytest.raises(ValueError):
            identity.verify(environment("bot"), response("service"), scopes)


def test_manifest_binds_identity(tmp_path, monkeypatch):
    from runner_checkpoint import open_checkpoint

    leaf = dict(issue=1, branch="feat/1-test", policy_version="1", workflow_profile="critical", risk="high")
    for key in ("plan", "prd", "specification", "architecture"):
        leaf[key] = key
        (tmp_path / key).write_text(key)
    monkeypatch.setenv("ELIMS_AUTOMATION_LOGIN", "factory[bot]")
    monkeypatch.setenv("ELIMS_AUTOMATION_MODE", "app")
    monkeypatch.setenv("GH_TOKEN", "synthetic-token")
    logs = tmp_path / "logs"
    manifest = open_checkpoint(tmp_path, logs, leaf, "base")
    assert manifest.identity["automation"] == {"mode": "app", "login": "factory[bot]"}
    assert "synthetic-token" not in json.dumps(manifest.events)
    monkeypatch.setenv("ELIMS_AUTOMATION_LOGIN", "other")
    with pytest.raises(RuntimeError, match="run identity changed"):
        open_checkpoint(tmp_path, logs, leaf, "base")


@pytest.mark.parametrize("mode,allowed", [("app", True), ("bot", True), ("app", False), ("bot", False)])
def test_preflight_output_is_safe(tmp_path, monkeypatch, capsys, mode, allowed):
    import subprocess

    import automation_identity as identity

    env = environment(mode)
    output = tmp_path / "env"
    summary = tmp_path / "summary"
    env.update(GITHUB_ENV=str(output), GITHUB_STEP_SUMMARY=str(summary))
    for name, value in env.items():
        monkeypatch.setenv(name, value)

    def fake(command, **options):
        assert command[:5] == ["gh", "api", "--hostname", "github.com", "--include"]
        assert "viewerCanUpdate" in str(command)
        assert env["GH_TOKEN"] not in str(command)
        assert options["check"]
        scopes = "repo, project" if mode == "bot" else ""
        body = json.dumps(response(env["ELIMS_EXPECTED_LOGIN"], allowed))
        return subprocess.CompletedProcess(command, 0, f"HTTP/2.0 200 OK\nX-OAuth-Scopes: {scopes}\n\n{body}")

    monkeypatch.setattr(identity.subprocess, "run", fake)
    assert identity.main() == (0 if allowed else 1)
    if allowed:
        assert output.read_text() == f"ELIMS_AUTOMATION_LOGIN={env['ELIMS_EXPECTED_LOGIN']}\n"
        assert ("fallback" in summary.read_text()) == (mode == "bot")
    else:
        assert not output.exists()
        if mode == "app":
            assert "dedicated bot" in summary.read_text()
    assert env["GH_TOKEN"] not in summary.read_text() + capsys.readouterr().err


def test_owner_can_review_automation_pr_but_service_cannot_approve(monkeypatch):
    import merge_readiness as gates

    monkeypatch.setenv("ELIMS_AUTOMATION_LOGIN", "service")
    monkeypatch.setenv("ELIMS_GATE_OWNERS", "Owner,service")
    head = "a" * 40
    service = {"login": "service", "type": "User"}
    pull = {"user": service, "head": {"sha": head, "ref": "feat/1-work"}, "labels": [{"name": "elims-accepted"}]}
    review = {"state": "APPROVED", "user": service, "commit_id": head}
    event = {"event": "labeled", "label": pull["labels"][0], "actor": service, "commit_id": head}
    data = {"pulls/2": pull, "pulls/2/reviews": [review], "issues/2/events": [event]}
    monkeypatch.setattr(gates, "github_gate_data", data.__getitem__)
    assert gates.authenticated_gate(2, issue=1, commit=head) is None
    review["user"] = {"login": "Owner", "type": "User"}
    record = gates.authenticated_gate(2, issue=1, commit=head)
    assert record and record.actor == "Owner" and record.commit == head


@pytest.mark.parametrize(
    ("name", "job_id", "permissions", "writes"),
    [
        ("learn", "learn", {"contents": "write", "pull-requests": "write"}, 1),
        ("report", "report", {"contents": "read", "issues": "write"}, 1),
        ("status", "update", {"contents": "read", "actions": "read", "issues": "write", "pull-requests": "read"}, 2),
        (
            "main-guard",
            "guard",
            {"contents": "write", "actions": "read", "issues": "write", "pull-requests": "write"},
            2,
        ),
    ],
)
def test_maintenance_identity(name, job_id, permissions, writes):
    job = yaml.safe_load((WORKFLOWS / f"elims-{name}.yml").read_text())["jobs"][job_id]
    assert "github.ref == 'refs/heads/main'" in job["if"]
    assert "secrets." not in str(job.get("env", {}))
    steps = job["steps"]
    if name == "main-guard":
        for step in steps[:2]:
            assert step["env"] == {"GH_TOKEN": "${{ github.token }}"}
        steps = steps[2:]
    checkout, mint, probe = steps[:3]
    assert checkout["with"]["ref"] == "refs/heads/main"
    assert checkout["with"]["persist-credentials"] is False and "token" not in checkout["with"]
    assert mint["uses"] == "actions/create-github-app-token@fee1f7d63c2ff003460e3d139729b119787bc349"
    assert mint["if"].startswith("vars.ELIMS_AUTOMATION_MODE == 'app'")
    assert {
        k.removeprefix("permission-"): v for k, v in mint["with"].items() if k.startswith("permission-")
    } == permissions
    assert "automation_identity.py" in probe["run"]
    assert ("!gh auth git-credential" in probe["run"]) == (name in {"learn", "main-guard"})
    assert probe["env"]["ELIMS_GATE_OWNERS"] == "${{ vars.ELIMS_GATE_OWNERS }}"
    assert probe["env"]["ELIMS_EXPECTED_LOGIN"] == "${{ vars.ELIMS_AUTOMATION_LOGIN }}"
    token = probe["env"]["GH_TOKEN"]
    assert "steps.app.outputs.token" in token and "secrets.ELIMS_BOT_TOKEN" in token
    consumers = [step for step in steps[3:] if "run" in step]
    assert len(consumers) == writes
    for step in consumers:
        assert step["env"]["GH_TOKEN"] == token
        assert "always()" not in step.get("if", "")
        if name == "main-guard":
            assert step["if"] in probe["if"]
        else:
            assert "if" not in probe


def test_no_legacy_token_in_workflows():
    for path in WORKFLOWS.glob("*.y*ml"):
        assert "ELIMS_AUTOMATION_TOKEN" not in path.read_text(), path
