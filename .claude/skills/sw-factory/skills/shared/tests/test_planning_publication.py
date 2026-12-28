"""Plan-to-issue publication in the trusted runner, using fake GitHub responses."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import afk_planning as planning

PLAN = """---
id: ISSUE-PLAN-004
status: approved
github_publication: pending
github_repository: null
approval_basis: definition approval
product_review: pass
issue_review: pass
---
## Main tracking issue

### Title

`[tracking] Example`

### Body

- **Type:** `tracking`
- **Stable identifier:** ISSUE-PLAN-004
- **Planned labels:** `type:tracking`, `area:repository`

## Issue hierarchy

## Issue drafts

### ISSUE-401: [repository] Example leaf

- **Type:** `leaf`
- **Parent:** ISSUE-PLAN-004 (main issue)
- **Planned labels:** `type:feature`, `risk:medium`, `workflow:significant`, `rdy-to-implement`

## Approval

## GitHub publication

| Local identifier | GitHub issue | URL | Parent | Labels | Verification |
| --- | --- | --- | --- | --- | --- |
"""


def test_parse_approved_plan():
    parent, child = planning.publication_drafts(PLAN, "ISSUE-PLAN-004")
    assert parent.title == "[tracking] Example"
    assert child.parent == parent.identifier
    assert child.identifier == "ISSUE-401"
    assert child.labels == ("type:feature", "risk:medium", "workflow:significant")
    assert "## Approval" not in child.body


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("status: approved", "status: proposed"),
        ("issue_review: pass", "issue_review: failed"),
        ("github_publication: pending", "github_publication: published"),
        ("ISSUE-PLAN-004 (main issue)", "ISSUE-999"),
        ("risk:medium", "elims-approved"),
        ("workflow:significant", "auto-merge"),
        ("type:feature", "type:tracking"),
        ("Example leaf", "Example leaf\n\n<!-- elims-issue-id: ISSUE-002 -->"),
        ("## Approval", "### ISSUE-401: Duplicate\n\n## Approval"),
        ("## Approval", "### Unsupported\n\n## Approval"),
        ("risk:medium", "risk:medium`, `risk:low"),
    ],
)
def test_reject_ambiguous_plan(before, after):
    with pytest.raises(ValueError):
        planning.publication_drafts(PLAN.replace(before, after), "ISSUE-PLAN-004")


@pytest.mark.parametrize("conflict", [True, False])
def test_trusted_publisher(tmp_path, conflict, monkeypatch):
    import base64
    import json

    import merge_readiness as gates
    from runner_publication import PublicationRunner

    flow = planning.load_flow()
    monkeypatch.setenv("ELIMS_AUTHENTICATED_GATES", "1")
    monkeypatch.setenv("ELIMS_GATE_OWNERS", "owner")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    folder = tmp_path / "docs/product/issues"
    (folder / "approved").mkdir(parents=True)
    (folder / "proposed").mkdir()
    proposal = folder / "proposed/ISSUE-PLAN-004.md"
    proposal.write_text(
        PLAN.replace("status: approved", "status: proposed").replace(
            "approval_basis: definition approval", "approval_basis: null"
        )
    )
    with pytest.raises(flow.FlowError, match="gate-pr"):
        flow.plan_approval([proposal], tmp_path, "Owner", "2026-12-28")
    changes = flow.plan_approval([proposal], tmp_path, "Owner", "2026-12-28", gate_pr=77)
    flow.apply_approval(changes, tmp_path)
    plan = changes[0].destination
    approved = plan.read_bytes()
    relative = plan.relative_to(tmp_path).as_posix()
    head = "a" * 40
    api = {
        "pulls/77": {"head": {"sha": head}, "labels": []},
        "pulls/77/reviews": [dict(user={"login": "Owner", "type": "User"}, state="APPROVED", commit_id=head)],
        "pulls/77/files": [{"filename": relative, "status": "added"}],
        f"contents/{relative}?ref={head}": {"encoding": "base64", "content": base64.b64encode(approved).decode()},
    }
    monkeypatch.setattr(gates, "github_gate_data", lambda endpoint: api[endpoint])
    assert flow.load(plan).approved
    commands = []

    def fake(cmd, **kwargs):
        commands.append(cmd)
        assert "claude" not in cmd
        if cmd[0] == "gh":
            assert cmd[1:3] == ["label", "list"]
            return "[]"
        if "github_labels.py" in cmd[1]:
            return '{"status":"applied"}'
        assert cmd[1].endswith("/github_issue.py")
        identifier = cmd[cmd.index("--stable-id") + 1]
        if "--apply" not in cmd:
            if conflict and identifier == "ISSUE-401":
                return json.dumps({"status": "found", "matches": [{"title": "Unrelated", "number": 17}]})
            return '{"status":"not-found","matches":[]}'
        assert "rdy-to-implement" not in cmd
        number = 10 if identifier == "ISSUE-PLAN-004" else 11
        if number == 11:
            assert cmd[cmd.index("--parent") + 1] == "10"
        return json.dumps(
            {
                "status": "applied",
                "issue": {
                    "number": number,
                    "url": f"https://github.com/owner/repo/issues/{number}",
                    "state": "OPEN",
                    "title": cmd[cmd.index("--title") + 1],
                    "body": f"<!-- elims-issue-id: {identifier} -->",
                    "labels": [{"name": cmd[i + 1]} for i, arg in enumerate(cmd) if arg == "--label"],
                },
            }
        )

    runner = PublicationRunner(tmp_path, True, False, tmp_path / "logs")
    runner.run = fake
    if conflict:
        with pytest.raises(ValueError):
            planning.publish_approved(runner, "owner/repo", plan, "ISSUE-PLAN-004")
        assert not any("--apply" in cmd for cmd in commands)
        assert plan.read_bytes() == approved
        assert not flow.publication_path(plan).exists()
        return
    planning.publish_approved(runner, "owner/repo", plan, "ISSUE-PLAN-004")
    assert plan.read_bytes() == approved
    assert flow.load(plan).approved
    (graph,) = flow.published_plans(tmp_path)
    assert graph.numbers == {"ISSUE-PLAN-004": 10, "ISSUE-401": 11}
    assert flow.plan_waves([graph], {11: {"state": "OPEN"}}, 1) == [("ISSUE-PLAN-004", 11)]
    applied = []

    def issue_state(*args):
        number = int(args[2])
        identifier = {10: "ISSUE-PLAN-004", 11: "ISSUE-401"}[number]
        return {"state": "OPEN", "labels": [], "body": f"<!-- elims-issue-id: {identifier} -->"}

    monkeypatch.setattr(flow, "gh_json", issue_state)
    monkeypatch.setattr(flow, "mark_merge_blocks", lambda *_: None)
    with monkeypatch.context() as local:
        local.setattr(flow.subprocess, "run", lambda cmd, **kw: applied.append(cmd))
        assert flow.main(["--root", str(tmp_path), "waves", "--apply"]) == 0
    assert len(applied) == 1 and applied[0][-3:] == ["11", "--add-label", "rdy-to-implement"]
    with pytest.raises(flow.FlowError, match="does not match"):
        flow.verify_issue_marker("ISSUE-401", "<!-- elims-issue-id: ISSUE-402 -->")
    with pytest.raises(ValueError, match="already exists"):
        planning.publish_approved(runner, "owner/repo", plan, "ISSUE-PLAN-004")
    record = flow.publication_path(plan)
    original = record.read_text()
    for modified in [
        original.replace("owner/repo", "owner/other"),
        original.replace(": 11", ": 10"),
        original.replace("ISSUE-401", "ISSUE-402"),
    ]:
        record.write_text(modified)
        with pytest.raises(flow.FlowError):
            flow.published_plans(tmp_path)
    record.write_text(original)
    plan.write_bytes(approved + b"changed")
    assert not flow.load(plan).approved
    with pytest.raises(flow.FlowError):
        flow.publication_mapping(flow.load(plan))
    assert len([cmd for cmd in commands if "--stable-id" in cmd and "--apply" in cmd]) == 2


@pytest.mark.parametrize("name", ["planning", "feature"])
def test_job_boundary(name):
    import yaml

    path = Path(__file__).resolve().parents[6] / f".github/workflows/elims-{name}.yml"
    workflow = yaml.safe_load(path.read_text())
    jobs = workflow["jobs"]
    session = jobs["session"]
    trusted = jobs["publish"]
    assert "ELIMS_AUTOMATION_TOKEN" not in str(session)
    assert "CLAUDE_CODE_OAUTH_TOKEN" in str(session)
    assert "ELIMS_APP_PRIVATE_KEY" in str(trusted) and "ELIMS_BOT_TOKEN" in str(trusted)
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in str(trusted)
    assert "persist-credentials" in str(session)
    assert "always()" in trusted["if"] and "session" in trusted["needs"]
    assert "steps.receive.outcome" in str(trusted)
    assert "refs/heads/main" in jobs["authorize"]["if"]
    assert "permissions" not in session and all(v == "read" for v in workflow["permissions"].values())
    for job in [session, trusted]:
        checkout = next(step for step in job["steps"] if "actions/checkout@" in step.get("uses", ""))
        assert checkout["with"]["ref"] == "${{ github.sha }}"
        if job is session:
            assert checkout["with"]["persist-credentials"] is False
        assert "actions/cache" not in str(job)
        assert all(
            step["with"]["enable-cache"] is False for step in job["steps"] if "setup-uv@" in step.get("uses", "")
        )


@pytest.mark.parametrize("module", ["afk_feature", "afk_planning"])
def test_trusted_entrypoint_without_client(monkeypatch, module):
    import importlib

    monkeypatch.delitem(sys.modules, module, raising=False)
    monkeypatch.setitem(sys.modules, "runner_session", None)
    assert callable(importlib.import_module(module).main)


@pytest.mark.parametrize(
    "path,allowed",
    [
        ("docs/product/issues/proposed/ISSUE-PLAN-004-new.md", True),
        ("docs/product/issues/approved/ISSUE-PLAN-004-new.md", False),
        ("docs/product/requirements/approved/PRD-004.md", False),
        (".claude/settings.json", False),
        ("docs/product/issues/proposed/ISSUE-PLAN-004-new.py", False),
    ],
)
def test_planning_scope(path, allowed):
    assert planning.allowed_document(path, planning.SHAPE) == allowed


@pytest.mark.parametrize("mode", ["planning", "feature", "forbidden"])
def test_local_document_transfer(tmp_path, monkeypatch, mode):
    import argparse
    import json
    import subprocess

    import afk_feature
    import runner_session
    from runner_publication import PublicationRunner

    monkeypatch.syspath_prepend(str(Path(__file__).parent))
    import test_accept_limitations as git_fixture

    remote = git_fixture.origin.__wrapped__(tmp_path)
    branch = "integration/40-example" if mode == "feature" else "chore/no-issue-plan-prd-004"
    if mode == "feature":
        git_fixture.git(remote, "branch", branch, "main")
    chapter = afk_feature.ACCEPTANCE if mode == "feature" else planning.SHAPE
    relative = {
        "planning": "docs/product/issues/proposed/ISSUE-PLAN-004-example.md",
        "feature": "docs/product/traceability/ISSUE-40-acceptance.md",
        "forbidden": "docs/product/requirements/approved/PRD-004-example.md",
    }[mode]

    def execute(command, cwd):
        if command[0] in ("git", "env"):
            return subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False)  # noqa: S603
        assert "--permission-mode" in command
        path = cwd / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Test fixture")
        data = {"type": "result", "subtype": "success", "result": f"VERDICT: {chapter.success}"}
        return subprocess.CompletedProcess(command, 0, json.dumps(data), "")

    artifact = tmp_path / "transfer"
    for role in ["session", "publish"]:
        base = git_fixture.clone(remote, tmp_path / role, "main")
        logs = tmp_path / (role + "-work") / "logs"
        logs.parent.mkdir()
        args = argparse.Namespace(role=role, permission_mode="auto", max_turns=2)
        runner = (
            runner_session.Runner(base, False, False, logs, execute=execute)
            if role == "session"
            else PublicationRunner(base, True, False, logs)
        )
        planning.job_checkout(runner, branch, planning=mode != "feature")
        if role == "publish" and mode == "forbidden":
            with pytest.raises(ValueError, match="permitted scope"):
                planning.document_job(args, runner, chapter, "example", 40, artifact)
        else:
            assert planning.document_job(args, runner, chapter, "example", 40, artifact) == chapter.success
            assert (runner.root / relative).read_text() == "Test fixture"
        assert not (base / relative).exists()
    assert git_fixture.git(remote, "rev-parse", "main") == git_fixture.git(remote, "rev-parse", git_fixture.BRANCH)


def test_shaping_then_trusted_approval(tmp_path, monkeypatch):
    import argparse
    import json
    import subprocess

    import runner_session
    from runner_publication import PublicationRunner

    monkeypatch.syspath_prepend(str(Path(__file__).parent))
    import test_accept_limitations as fixture
    import test_autopilot as autopilot

    seed = tmp_path / "seed"
    seed.mkdir()
    autopilot.repo.__wrapped__(seed)
    (seed / "docs/product/issues/approved/.gitkeep").touch()
    fixture.git(seed, "init", "-q", "-b", "main")
    fixture.git(seed, "add", "-A")
    fixture.git(seed, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "definitions")
    bare = tmp_path / "origin.git"
    fixture.git(tmp_path, "clone", "-q", "--bare", str(seed), str(bare))
    flow = planning.load_flow()
    events = []

    def execute(command, cwd):
        if command[0] in ("env", "git"):
            return subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False)  # noqa: S603
        if command[0] == "gh":
            assert command[1:3] == ["issue", "list"]
            return subprocess.CompletedProcess(command, 0, "[]", "")
        assert "--permission-mode" in command
        events.append("shape")
        path = cwd / "docs/product/issues/proposed/ISSUE-PLAN-004-example.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            PLAN.replace(
                "status: approved", "status: proposed\nrelated_prd: PRD-004\nrelated_specifications: [SPEC-004]"
            ).replace("approval_basis: definition approval", "approved_by: null\napproved_at: null")
        )
        value = json.dumps({"type": "result", "subtype": "success", "result": "VERDICT: issue-plan-reviewed"})
        return subprocess.CompletedProcess(command, 0, value, "")

    def publish(runner, repo, path, plan_id):
        assert runner.publish and not hasattr(runner, "claude")
        assert "definition approval of SPEC-004 by Owner" in path.read_text()
        assert planning.publication_drafts(path.read_text(), plan_id)
        events.append("publish")
        path.write_text(path.read_text().replace("github_publication: pending", "github_publication: published"))

    monkeypatch.setattr(planning, "publish_approved", publish)
    monkeypatch.setattr(planning.Planner, "merge", lambda *_: "planned")
    for role in ("session", "publish"):
        root = fixture.clone(bare, tmp_path / role, "main")
        logs = tmp_path / (role + "-work") / "logs"
        logs.parent.mkdir()
        args = argparse.Namespace(
            base="origin/main",
            role=role,
            artifact=tmp_path / "transfer",
            session_result="success",
            permission_mode="auto",
            max_turns=2,
        )
        runner = (
            runner_session.Runner(root, False, False, logs, execute=execute)
            if role == "session"
            else PublicationRunner(root, True, False, logs, execute=execute)
        )
        [target] = flow.planning_targets(root)
        outcome = planning.Planner(runner, args, "owner/repo", flow).plan(target)
        if role == "session":
            assert "handoff prepared" in outcome
            assert fixture.git(bare, "branch", "--format=%(refname:short)") == "main"
        else:
            assert "published" in outcome
    assert events == ["shape", "publish"]


def test_failed_planning_session_posts_to_planning_issue(tmp_path):
    from types import SimpleNamespace

    from runner_publication import PublicationRunner

    commands = []
    runner = PublicationRunner(tmp_path, True, False, tmp_path / "logs")

    def execute(command, **_):
        commands.append(command)
        return '[{"number":42,"body":"<!-- elims-planning: PRD-004 -->","url":"test"}]' if "list" in command else ""

    runner.run = execute
    args = SimpleNamespace(role="publish", session_result="failure")
    outcome = planning.Planner(runner, args, "owner/repo", None).plan(
        SimpleNamespace(prd=SimpleNamespace(ident="PRD-004"))
    )
    assert "failed" in outcome
    assert any(cmd[:4] == ["gh", "issue", "comment", "42"] for cmd in commands)
    assert all("push" not in cmd for cmd in commands)


def test_failed_feature_session_posts_note(tmp_path):
    from types import SimpleNamespace

    import afk_feature
    from runner_publication import PublicationRunner

    commands = []
    runner = PublicationRunner(tmp_path, True, False, tmp_path / "logs")

    def execute(command, **_):
        commands.append(command)
        return "[]"

    runner.run = execute
    args = SimpleNamespace(role="publish", session_result="failure", dry_run=False)
    flow = SimpleNamespace(
        tracking_number=lambda _: 42, integration_branch=lambda _: "integration/42-test", leaf_numbers=lambda _: []
    )
    graph = SimpleNamespace(plan=SimpleNamespace(meta={}))
    assert "failed" in afk_feature.finish(args, runner, flow, graph, "owner/repo")
    assert any(cmd[:4] == ["gh", "issue", "comment", "42"] for cmd in commands)
    assert all("push" not in cmd for cmd in commands)


def test_strict_planner_waits_for_owner(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from runner_publication import PublicationRunner

    monkeypatch.setenv("ELIMS_AUTHENTICATED_GATES", "1")
    flow = planning.load_flow()
    target = SimpleNamespace(
        prd=SimpleNamespace(ident="PRD-004"), stage="approve", plan=SimpleNamespace(ident="ISSUE-PLAN-004")
    )
    runner = PublicationRunner(tmp_path, True, False, tmp_path / "logs")
    planner = planning.Planner(runner, SimpleNamespace(role="publish", session_result="success"), "owner/repo", flow)
    monkeypatch.setattr(planner, "checkout", lambda *_: None)
    monkeypatch.setattr(planner, "refresh", lambda *_: target)
    monkeypatch.setattr(planner, "planning_issue", lambda *_: None)
    notes = []
    monkeypatch.setattr(planner, "ask", lambda _, text: notes.append(text))
    assert "Owner approval required" in planner.plan(target)
    assert len(notes) == 1 and "--gate-pr" in notes[0]
