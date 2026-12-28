"""Offline GitHub evidence fixtures for AC-4, AC-5 and AC-30."""

import base64
import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import flow
import merge_readiness as gates

HEAD = "a" * 40
OWNER = {"login": "Owner", "type": "User"}
PATH = "docs/product/requirements/approved/PRD-099-example.md"


@pytest.fixture
def evidence(tmp_path, monkeypatch):
    monkeypatch.setenv("ELIMS_AUTHENTICATED_GATES", "1")
    monkeypatch.setenv("ELIMS_GATE_OWNERS", "owner, other")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/project")
    path = tmp_path / PATH
    path.parent.mkdir(parents=True)
    path.write_text("---\nid: PRD-099\nstatus: approved\napproved_by: Owner\ngate_pr: 7\n---\nApproved text\n")
    api = {
        "pulls/7": {"head": {"sha": HEAD, "ref": "feat/12-example"}, "labels": []},
        "pulls/7/reviews": [{"state": "APPROVED", "user": OWNER, "commit_id": HEAD}],
        "issues/7/events": [],
        "pulls/7/files": [{"filename": PATH, "status": "modified"}],
        f"contents/{PATH}?ref={HEAD}": {"content": base64.b64encode(path.read_bytes()).decode(), "encoding": "base64"},
    }
    monkeypatch.setattr(gates, "github_gate_data", lambda endpoint: api[endpoint], raising=False)
    return path, api


def test_review_binds_exact_bytes(evidence):
    path, _ = evidence
    artifact = flow.load(path)
    assert artifact.approved
    record = artifact.gate_record()
    assert record.commit == HEAD
    assert record.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert record.actor == "Owner"
    path.write_bytes(path.read_bytes() + b"changed\n")
    assert not artifact.approved


@pytest.mark.parametrize("reason", ["no-action", "bot", "other-user", "stale", "dismissed", "changes", "wrong-file"])
def test_claimed_approval_is_not_a_gate(evidence, reason):
    path, api = evidence
    reviews = api["pulls/7/reviews"]
    if reason == "no-action":
        reviews.clear()
    elif reason == "bot":
        reviews[0]["user"] = {**OWNER, "type": "Bot"}
    elif reason == "other-user":
        reviews[0]["user"] = {"type": "User", "login": "someone"}
    elif reason == "stale":
        reviews[0]["commit_id"] = "b" * 40
    elif reason == "wrong-file":
        api["pulls/7/files"] = []
    else:
        reviews.append({**reviews[0], "state": "DISMISSED" if reason == "dismissed" else "CHANGES_REQUESTED"})
    assert not flow.load(path).approved


def test_owner_label_must_remain_current(evidence):
    path, api = evidence
    api["pulls/7/reviews"] = []
    api["pulls/7"]["labels"] = [{"name": "elims-approved"}]
    event = {"event": "labeled", "label": {"name": "elims-approved"}, "actor": OWNER, "commit_id": HEAD}
    api["issues/7/events"].append(event)
    assert flow.load(path).approved
    event["commit_id"] = None
    assert not flow.load(path).approved
    event["commit_id"] = HEAD
    api["issues/7/events"].append({**event, "event": "unlabeled"})
    assert not flow.load(path).approved


def test_warning_mode_without_proof(evidence, monkeypatch, capsys):
    path, api = evidence
    api["pulls/7/reviews"] = []
    monkeypatch.delenv("ELIMS_AUTHENTICATED_GATES")
    assert flow.load(path).approved
    assert "warning" in capsys.readouterr().err.lower()


def test_missing_pr_and_outage_fail_closed(evidence, monkeypatch):
    path, _ = evidence

    def offline(_):
        raise OSError("offline")

    monkeypatch.setattr(gates, "github_gate_data", offline, raising=False)
    assert not flow.load(path).approved
    path.write_text(path.read_text().replace("gate_pr: 7", ""))
    assert not flow.load(path).approved


def test_automation_claim_rejected(evidence, monkeypatch):
    path, api = evidence
    monkeypatch.setenv("ELIMS_AUTOMATION_LOGIN", "factory-service")
    path.write_text(path.read_text().replace("approved_by: Owner", "approved_by: factory-service"))
    api[f"contents/{PATH}?ref={HEAD}"]["content"] = base64.b64encode(path.read_bytes()).decode()
    assert not flow.load(path).approved


def test_acceptance_requires_matching_pr(evidence):
    _, api = evidence
    receipt = dict(
        executor="Owner",
        executed_at="today",
        environment="preview",
        evidence="test",
        policy_version=gates.POLICY_VERSION,
        source="human-supplied",
        outcome="human-accepted",
        issue=12,
        candidate_commit=HEAD,
        scenarios=[{"result": "pass"}],
        gate_pr=7,
    )
    assert gates.valid_human_acceptance(receipt, 12, HEAD)[0]
    assert not gates.valid_human_acceptance(receipt, 12, HEAD, pr=8)[0]
    api["pulls/7"]["head"]["sha"] = "b" * 40
    assert not gates.valid_human_acceptance(receipt, 12, HEAD)[0]


def test_offline_status_never_uses_github(evidence, monkeypatch, tmp_path):
    import status

    monkeypatch.setattr(gates, "github_gate_data", lambda *_: pytest.fail("offline GitHub read"))
    report = status.build(tmp_path, offline=True)
    assert any("PRD-099" in item.title and "authentication" in item.title for item in report.needs_you)


def test_gate_record_cli(evidence, tmp_path, capsys):
    import json

    path, _ = evidence
    assert flow.main(["--root", str(tmp_path), "gate-record", PATH]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert output["pull_request"] == 7


def test_migration_never_trusts_a_path_or_date_alone(evidence, monkeypatch):
    path, api = evidence
    api["pulls/7/reviews"] = []
    monkeypatch.setitem(flow.LEGACY, PATH, hashlib.sha256(path.read_bytes()).hexdigest())
    assert flow.load(path).approved
    path.write_text(path.read_text() + "\napproved_at: 2020-01-01")
    assert not flow.load(path).approved


def test_label_after_merge_with_immutable_head(evidence):
    path, api = evidence
    api["pulls/7/reviews"] = []
    api["pulls/7"].update(labels=[{"name": "elims-approved"}], merged_at="2026-01-01T00:00:00Z", merged=True)
    event = {
        "event": "labeled",
        "actor": OWNER,
        "label": {"name": "elims-approved"},
        "created_at": "2026-01-02T00:00:00Z",
    }
    api["issues/7/events"].append(event)
    assert flow.load(path).approved
    event["created_at"] = "2025-12-01T00:00:00Z"
    assert not flow.load(path).approved


def test_read_adapter_paginates_events(monkeypatch):
    import subprocess

    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/project")

    def read(command, **kwargs):
        assert command[:4] == ["gh", "api", "--hostname", "github.com"]
        assert "--paginate" in command and "--slurp" in command
        assert command[-1] == "repos/owner/project/issues/7/events"
        assert not kwargs.get("shell")
        return subprocess.CompletedProcess(command, 0, b'[[{"event":"labeled"}],[{"event":"unlabeled"}]]')

    monkeypatch.setattr(gates.subprocess, "run", read)
    assert gates.github_gate_data("issues/7/events") == [{"event": "labeled"}, {"event": "unlabeled"}]


def test_changed_head_during_lookup_is_rejected(evidence, monkeypatch):
    path, api = evidence
    calls = 0

    def read(endpoint):
        nonlocal calls
        if endpoint == "pulls/7":
            calls += 1
            if calls > 1:
                return {"head": {"sha": "c" * 40}}
        return api[endpoint]

    monkeypatch.setattr(gates, "github_gate_data", read)
    assert not flow.load(path).approved


def test_automation_login_cannot_also_be_owner(evidence, monkeypatch):
    path, api = evidence
    monkeypatch.setenv("ELIMS_AUTOMATION_LOGIN", "other")
    api["pulls/7/reviews"][0]["user"] = {"type": "User", "login": "Other"}
    assert not flow.load(path).approved


def test_empty_owner_list_never_authenticates(evidence, monkeypatch):
    path, _ = evidence
    monkeypatch.delenv("ELIMS_GATE_OWNERS")
    assert not flow.load(path).approved


def test_app_acting_for_owner_cannot_supply_human_evidence(evidence):
    path, api = evidence
    app = {"slug": "chatgpt-codex-connector"}
    assert not gates.comment_author({"user": OWNER, "performed_via_github_app": app})
    assert gates.comment_author({"user": OWNER, "performed_via_github_app": None})
    api["pulls/7/reviews"].append({**api["pulls/7/reviews"][0], "performed_via_github_app": app})
    assert not flow.load(path).approved
    api["pulls/7"]["labels"] = [{"name": "elims-approved"}]
    api["issues/7/events"].append(
        dict(
            event="labeled", label={"name": "elims-approved"}, actor=OWNER, commit_id=HEAD, performed_via_github_app=app
        )
    )
    assert not flow.load(path).approved


def test_strict_limitation_decision_needs_owner_on_exact_content(evidence):
    import json

    _, api = evidence
    receipt = {"review_anchor": "abc"}
    decision = gates.limitation_decision(12, receipt, ["one"], "Owner", "reason", "2026-12-01")

    def problem():
        return gates.limitation_decision_problem(decision, 12, receipt, ["one"])

    assert problem()
    decision["gate_pr"] = 7
    path = "docs/product/traceability/ISSUE-12-limitations.json"
    api["pulls/7/files"] = [{"filename": path, "status": "added"}]
    blob = {
        "encoding": "base64",
        "content": base64.b64encode((json.dumps(decision, indent=2, sort_keys=True) + "\n").encode()).decode(),
    }
    api[f"contents/{path}?ref={HEAD}"] = blob
    assert problem() is None
    decision["reason"] = "other"
    assert problem()
    decision["reason"] = "reason"
    review = api["pulls/7/reviews"][0]
    review["user"] = {"login": "Other", "type": "User"}
    assert problem()
    review["user"] = OWNER
    review["commit_id"] = "b" * 40
    assert problem()


@pytest.mark.parametrize("actor", ["ELIMS autopilot", "github-actions[bot]", "@Service"])
def test_limitation_automation_is_invalid_even_in_warning_mode(monkeypatch, actor):
    monkeypatch.setenv("ELIMS_AUTOMATION_LOGIN", "service")
    monkeypatch.delenv("ELIMS_AUTHENTICATED_GATES", raising=False)
    decision = gates.limitation_decision(12, {}, ["one"], actor, "reason", "2026-12-01")
    assert gates.limitation_decision_problem(decision, 12, {}, ["one"])
