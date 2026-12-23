"""Offline split-job contract. No GitHub or model calls."""

import argparse
import json
import sys
from pathlib import Path

import pytest
import yaml

SHARED = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SHARED / "scripts"))
WORKFLOW = SHARED.parents[4] / ".github/workflows/elims-delivery.yml"
CHAPTERS = ("ch05", "ch06", "ch07", "ch08")


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_distinct_job_credentials(chapter):
    workflow = yaml.safe_load(WORKFLOW.read_text())
    jobs = workflow["jobs"]
    session = jobs[f"session_{chapter}"]
    trusted = jobs[f"publish_{chapter}"]
    assert workflow["permissions"] == {"contents": "read", "issues": "read", "pull-requests": "read"}
    assert "secrets." not in str(workflow.get("env", {}))
    assert "ELIMS_AUTOMATION_TOKEN" not in str(session)
    assert "CLAUDE_CODE_OAUTH_TOKEN" in str(session)
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in str(trusted)
    assert "ELIMS_APP_PRIVATE_KEY" in str(trusted) and "ELIMS_BOT_TOKEN" in str(trusted)
    assert "github.token" in str(session)
    assert "permissions" not in session
    assert f"session_{chapter}" in trusted["needs"]
    assert "always()" in trusted["if"]
    assert "authorize" in trusted["needs"]
    assert "needs.authorize.result == 'success'" in trusted["if"]
    assert "refs/heads/main" in jobs["authorize"]["if"]
    assert "needs.session_" not in str(trusted["steps"])
    for job in (session, trusted):
        checkout = next(step for step in job["steps"] if step.get("uses", "").startswith("actions/checkout@"))
        assert checkout["with"]["ref"] == "${{ github.sha }}"
        if job is session:
            assert checkout["with"]["persist-credentials"] is False
        for step in job["steps"]:
            action = step.get("uses", "")
            assert "actions/cache" not in action
            if "setup-uv" in action:
                assert step["with"]["enable-cache"] is False
            if "setup-node" in action:
                assert step["with"]["package-manager-cache"] is False
    assert "--role session" in str(session)
    assert "--role publish" in str(trusted)
    assert "actions/upload-artifact@" in str(session)
    assert "actions/download-artifact@" in str(trusted)


def test_failed_session_blocks_without_artifact(tmp_path):
    import afk_delivery as delivery
    from runner_publication import PublicationRunner

    events = []
    runner = PublicationRunner(tmp_path, True, False, tmp_path / "logs")
    runner.project_status = lambda *_: "Implementation"
    runner.status = lambda *args: events.append(args[-1])
    runner.note = lambda *_: events.append("note")
    args = argparse.Namespace(chapter="ch05", session_result="failure")
    assert delivery.publish_one(args, runner, {"issue": 7}, ("owner", 1, "owner/repo")) == 1
    assert events == ["note", "Blocked"]


def test_missing_artifact_blocks(tmp_path):
    import afk_delivery as delivery
    from runner_publication import PublicationRunner

    events = []
    runner = PublicationRunner(tmp_path, True, False, tmp_path / "logs")
    runner.project_status = lambda *_: "Technical verification"
    runner.status = lambda *args: events.append(args[-1])
    runner.note = lambda *_: events.append("note")
    args = argparse.Namespace(chapter="ch06", session_result="success", artifact=tmp_path / "absent")
    assert delivery.publish_one(args, runner, {"issue": 7}, ("owner", 1, "owner/repo")) == 1
    assert events == ["note", "Blocked"]


@pytest.mark.parametrize("resume", [False, True])
def test_real_local_session_to_publisher(tmp_path, monkeypatch, resume):
    import afk_delivery as delivery
    import runner_session

    monkeypatch.syspath_prepend(str(SHARED / "tests"))
    import test_accept_limitations as fixtures
    from runner_publication import PublicationRunner

    bare = fixtures.origin.__wrapped__(tmp_path)
    if resume:
        fixtures.escalated.__wrapped__(bare, tmp_path)
        fixtures.decide(bare, tmp_path, monkeypatch)

    class Model(fixtures.Agents):
        def session(self, prompt, cwd):
            raw = super().session(prompt, cwd)
            key = self.chapters[-1]
            if key not in {"ch07", "ch08"}:
                return raw
            if key == "ch07":
                receipt = f"{fixtures.EVIDENCE}/ISSUE-7-ch07.json"
                anchor = fixtures.anchored_tree_id(cwd, "HEAD", include_working_tree=False)
                (cwd / receipt).write_text(
                    json.dumps(
                        {
                            "policy_version": fixtures.POLICY_VERSION,
                            "workflow_profile": "trivial",
                            "implementation_anchor": anchor,
                            "documentation_anchor": anchor,
                            "implementation_files": ["sample.py"],
                            "documentation_files": [receipt],
                            "actors": {"writer": "writer", "reviewer": "reviewer"},
                            "writer_verdict": "documented",
                            "reviewer_verdict": "pass",
                            "validation_commands": ["offline fixture"],
                        }
                    )
                )
            return raw.replace("documentation-blocked", delivery.CHAPTERS[key].success)

    agents = Model([], verdict="verified-and-agent-validated")
    if resume:
        agents.project = "Blocked"

    def leaf():
        return {**fixtures.leaf(), "risk": "high"}

    delivery_runner = runner_session.Runner
    monkeypatch.setattr(runner_session, "Runner", lambda *args: delivery_runner(*args, execute=agents))
    previous = None
    for chapter in CHAPTERS:
        stage = tmp_path / chapter
        stage.mkdir()
        monkeypatch.setenv("RUNNER_TEMP", str(stage))
        monkeypatch.setenv("GITHUB_OUTPUT", str(stage / "session-output"))
        source = fixtures.clone(bare, stage / "session", "main")
        trusted = fixtures.clone(bare, stage / "trusted", "main")
        if previous and (previous / "report.md").exists():
            (stage / "previous").mkdir()
            (stage / "previous/report.md").write_bytes((previous / "report.md").read_bytes())
        args = argparse.Namespace(
            chapter=chapter,
            role="session",
            artifact=stage / "handoff",
            max_turns=10,
            permission_mode="auto",
        )
        work = stage / "session-work"
        work.mkdir()
        assert delivery.session_one(args, source, leaf(), work) == 0
        assert not (source / "sample.py").exists()
        if resume and chapter in {"ch05", "ch06"}:
            assert not agents.chapters
        else:
            assert agents.chapters[-1] == chapter
            assert str(source / ".claude/skills/sw-factory") in agents.commands[-1]
        count = len(agents.chapters)
        args.role = "publish"
        args.session_result = "success"
        output = stage / "outputs"
        monkeypatch.setenv("GITHUB_OUTPUT", str(output))
        runner = PublicationRunner(trusted, True, False, stage / "publication/logs", execute=agents)
        assert delivery.publish_one(args, runner, leaf(), fixtures.CONFIG) == 0, runner.log
        assert len(agents.chapters) == count
        assert not (trusted / "sample.py").exists()
        assert fixtures.git(bare, "show", f"{fixtures.BRANCH}:sample.py") == "VALUE = 1"
        if chapter == "ch08":
            assert not output.exists()
            break
        result = dict(line.split("=") for line in output.read_text().splitlines())
        assert result["head"] == fixtures.git(bare, "rev-parse", fixtures.BRANCH)
        monkeypatch.setenv("EXPECTED_HEAD", result["head"])
        previous = args.artifact
    assert agents.opened_pull_request()
    assert agents.project == "Human acceptance"
    assert agents.chapters == list(CHAPTERS[2:] if resume else CHAPTERS)


def test_publisher_imports_without_client(monkeypatch):
    import importlib

    monkeypatch.delitem(sys.modules, "afk_delivery", raising=False)
    monkeypatch.setitem(sys.modules, "runner_session", None)
    module = importlib.import_module("afk_delivery")
    assert callable(module.publish_one)
    assert "Runner" not in vars(module)


def test_job_failure_does_not_skip_note_on_project_error(tmp_path):
    import afk_delivery as delivery
    from runner_publication import PublicationRunner

    events = []
    runner = PublicationRunner(tmp_path, True, False, tmp_path / "logs")

    def unavailable(*_):
        raise RuntimeError("Project offline")

    runner.project_status = unavailable
    runner.note = lambda *_: events.append("note")
    args = argparse.Namespace(chapter="ch05", session_result="failure")
    with pytest.raises(RuntimeError, match="Project offline"):
        delivery.publish_one(args, runner, {"issue": 7}, ("owner", 1, "owner/repo"))
    assert events == ["note"]


@pytest.mark.parametrize("comment_fails", [False, True])
def test_gh_failure_after_push(tmp_path, monkeypatch, comment_fails):
    import subprocess

    import afk_delivery as delivery
    from runner_publication import PublicationRunner

    actions = []

    def execute(command, cwd):
        if command[:2] == ["git", "push"]:
            actions.append("push")
        elif command[:3] == ["gh", "pr", "ready"]:
            actions.append("gh failure")
            return subprocess.CompletedProcess(command, 1, "", "private diagnostic")
        elif command[:3] == ["gh", "issue", "comment"]:
            actions.append("note")
            return subprocess.CompletedProcess(command, int(comment_fails), "", "")
        else:
            pytest.fail("unexpected command")
        return subprocess.CompletedProcess(command, 0, "", "")

    runner = PublicationRunner(tmp_path, True, False, tmp_path / "logs", execute=execute)
    runner.project_status = lambda *_: "Implementation"
    runner.status = lambda *args: actions.append(args[-1])

    def publish(*_):
        runner.run(["git", "push", "origin", "test"], mutation=True)
        runner.run(["gh", "pr", "ready", "7"], mutation=True)

    monkeypatch.setattr(delivery, "split_checkout", lambda *_: None)
    monkeypatch.setattr(delivery, "deliver_chapters", publish)
    args = argparse.Namespace(chapter="ch07", session_result="success", artifact=tmp_path)
    assert delivery.publish_one(args, runner, {"issue": 7}, ("owner", 1, "owner/repo")) == 1
    assert actions == ["push", "gh failure", "note", "Blocked"]
    text = (runner.log_dir / "stop-note.md").read_text()
    assert '"class": "harness-error"' in text and "gh" in text and "after push" in text
    assert "private diagnostic" not in text
    if comment_fails:
        assert any("note failed" in line for line in runner.log)


def test_cancelled_job_preserves_reason(tmp_path):
    import afk_delivery as delivery
    from runner_publication import PublicationRunner

    runner = PublicationRunner(tmp_path, True, False, tmp_path / "logs")
    actions = []
    runner.note = lambda *args: actions.append(args[3])
    runner.project_status = lambda *_: "Technical verification"
    runner.status = lambda *args: actions.append(args[-1])
    args = argparse.Namespace(chapter="ch06", session_result="cancelled")
    assert delivery.publish_one(args, runner, {"issue": 7}, ("owner", 1, "owner/repo")) == 1
    assert actions == ["cancelled", "Blocked"]
    for key in CHAPTERS:
        job = yaml.safe_load(WORKFLOW.read_text())["jobs"]["publish_" + key]
        assert 'if [[ "$SESSION_RESULT" == success && "$RECEIVED" != success ]]' in str(job)


@pytest.mark.parametrize("verified", [True, False])
def test_early_lookup_failure_only_reports_published_leaves(tmp_path, monkeypatch, verified):
    from types import SimpleNamespace

    import afk_delivery as delivery
    from runner_publication import PublicationRunner

    def unavailable(*args):
        raise RuntimeError("private lookup diagnostic")

    flow = SimpleNamespace(
        project_config=lambda _: ("owner", 1, "owner/repo"),
        resolve_leaf=unavailable,
        published_plans=lambda _: [object()],
        leaf_numbers=lambda _: [7] if verified else [],
    )
    monkeypatch.setattr(delivery, "load_flow", lambda: flow)
    actions = []
    monkeypatch.setattr(
        PublicationRunner, "note", lambda self, leaf, repo, outcome, kind, *args: actions.append((leaf["issue"], kind))
    )
    monkeypatch.setattr(PublicationRunner, "project_status", lambda *_: "Implementation")
    monkeypatch.setattr(PublicationRunner, "status", lambda *args: actions.append(args[-1]))
    assert (
        delivery.main(
            [
                "--issue",
                "7",
                "--root",
                str(tmp_path),
                "--role",
                "publish",
                "--chapter",
                "ch05",
                "--artifact",
                str(tmp_path),
            ]
        )
        == 1
    )
    assert actions == ([(7, "harness-error"), "Blocked"] if verified else [])
