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


@pytest.mark.parametrize(
    ("resume", "interrupt"),
    [
        (False, None),
        (True, None),
        *[(False, key) for key in CHAPTERS],
        *[
            (False, item)
            for item in (
                "Technical verification",
                "--open-draft",
                "Agent system validation",
                "Technical documentation",
                "--ready",
                "Human acceptance",
            )
        ],
    ],
)
def test_real_local_session_to_publisher(tmp_path, monkeypatch, resume, interrupt):
    import subprocess

    import afk_delivery as delivery
    import runner_session

    monkeypatch.syspath_prepend(str(SHARED / "tests"))
    import test_accept_limitations as fixtures
    from runner_publication import PublicationRunner

    bare = fixtures.origin.__wrapped__(tmp_path)
    if resume:
        fixtures.escalated.__wrapped__(bare, tmp_path)
        fixtures.decide(bare, tmp_path, monkeypatch)

    class Model(RedFixture, fixtures.Agents):
        def session(self, prompt, cwd):
            raw = super().session(prompt, cwd)
            key = self.chapters[-1]
            if key not in {"ch07", "ch08"}:
                return raw
            if key == "ch08" and not interrupt and not resume:
                (cwd / fixtures.EVIDENCE / "ISSUE-7-e2e-plan.md").write_text("Human acceptance scenarios\n")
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
    failed = restarted = False
    if interrupt:
        monkeypatch.setenv("ELIMS_DURABLE_RESUME", "1")

    def execute(command, cwd):
        nonlocal failed
        if interrupt and not failed and interrupt in command:
            failed = True
            return subprocess.CompletedProcess(command, 1, "", "fixture")
        return agents(command, cwd)

    remaining = list(CHAPTERS)
    while remaining:
        chapter = remaining.pop(0)
        before = len(agents.chapters)
        stage = tmp_path / f"{chapter}-{restarted}"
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
        if interrupt == chapter and not restarted:
            args.role = "publish"
            args.session_result = "cancelled"
            runner = PublicationRunner(trusted, True, False, stage / "publication/logs", execute=agents)
            assert delivery.publish_one(args, runner, leaf(), fixtures.CONFIG) == 1
            assert agents.project == "Blocked"
            events = fixtures.git(bare, "show", "refs/elims/runs/7:events.jsonl")
            assert json.loads(events.splitlines()[-1])["data"] == {"chapter": chapter, "verdict": "session-cancelled"}
            schedule_retry(delivery, monkeypatch)
            remaining = list(CHAPTERS)
            previous = None
            restarted = True
            continue
        work = stage / "session-work"
        work.mkdir()
        assert delivery.session_one(args, source, leaf(), work) == 0
        assert not (source / "sample.py").exists()
        if restarted and before == len(agents.chapters):
            assert chapter in agents.chapters
        elif resume and chapter in {"ch05", "ch06"}:
            assert not agents.chapters
        else:
            assert agents.chapters[-1] == chapter
            assert str(source / ".claude/skills/sw-factory") in agents.commands[-1]
        count = len(agents.chapters)
        args.role = "publish"
        args.session_result = "success"
        output = stage / "outputs"
        monkeypatch.setenv("GITHUB_OUTPUT", str(output))
        runner = PublicationRunner(trusted, True, False, stage / "publication/logs", execute=execute)
        code = delivery.publish_one(args, runner, leaf(), fixtures.CONFIG)
        if code and failed and not restarted:
            assert agents.project == "Blocked", runner.log
            assert runner.manifest.published(chapter, fixtures.git(bare, "rev-parse", fixtures.BRANCH)), runner.log
            remaining = list(CHAPTERS)
            previous = None
            restarted = True
            continue
        assert code == 0, runner.log
        assert len(agents.chapters) == count
        assert not (trusted / "sample.py").exists()
        assert fixtures.git(bare, "show", f"{fixtures.BRANCH}:sample.py") == "VALUE = 1"
        if chapter == "ch08":
            if not interrupt and not resume:
                assert (
                    fixtures.git(bare, "show", f"{fixtures.BRANCH}:{fixtures.EVIDENCE}/ISSUE-7-e2e-plan.md")
                    == "Human acceptance scenarios"
                )
            if interrupt in CHAPTERS:
                assert runner.manifest.snapshot()["attempts"][interrupt] == 2
            assert not output.exists()
            break
        result = dict(line.split("=") for line in output.read_text().splitlines())
        assert result["head"] == fixtures.git(bare, "rev-parse", fixtures.BRANCH)
        monkeypatch.setenv("EXPECTED_HEAD", result["head"])
        previous = args.artifact
    assert restarted == bool(interrupt)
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


@pytest.mark.parametrize(("enabled", "explicit"), [(True, False), (True, True), (False, False)])
def test_transient_restart_in_fresh_checkouts(tmp_path, monkeypatch, enabled, explicit):
    import afk_delivery as delivery
    import runner_session

    monkeypatch.syspath_prepend(str(SHARED / "tests"))
    import test_accept_limitations as fixtures
    from runner_publication import PublicationRunner

    monkeypatch.setenv("ELIMS_DURABLE_RESUME", "1" if enabled else "0")
    monkeypatch.setenv("TEST_SECRET", "private-value-156")
    bare = fixtures.origin.__wrapped__(tmp_path)

    class Model(RedFixture, fixtures.Agents):
        def session(self, prompt, cwd):
            if prompt.startswith(delivery.CHAPTERS["ch06"].command):
                self.chapters.append("ch06")
                return json.dumps(
                    {"type": "result", "subtype": "error_during_execution", "api_error_status": 429, "is_error": True}
                )
            return super().session(prompt, cwd)

    agents = Model([])
    original = runner_session.Runner
    monkeypatch.setattr(runner_session, "Runner", lambda *args: original(*args, execute=agents))
    previous = None
    for index, key in enumerate(["ch05", "ch06", "ch05", "ch06"]):
        if explicit and index == 2:
            schedule_retry(delivery, monkeypatch)
        stage = tmp_path / f"job-{index}"
        stage.mkdir()
        monkeypatch.setenv("RUNNER_TEMP", str(stage))
        monkeypatch.setenv("GITHUB_OUTPUT", str(stage / "output"))
        session = fixtures.clone(bare, stage / "reader", "main")
        trusted = fixtures.clone(bare, stage / "writer", "main")
        if key == "ch06":
            (stage / "previous").mkdir()
            (stage / "previous/report.md").write_bytes((previous / "report.md").read_bytes())
        args = argparse.Namespace(
            role="session", chapter=key, artifact=stage / "handoff", permission_mode="auto", max_turns=10
        )
        work = stage / "work"
        work.mkdir()
        assert delivery.session_one(args, session, fixtures.leaf(), work) == 0
        args.role = "publish"
        args.session_result = "success"
        runner = PublicationRunner(trusted, True, False, stage / "logs", execute=agents)
        code = delivery.publish_one(args, runner, fixtures.leaf(), fixtures.CONFIG)
        assert code == int(key == "ch06"), runner.log
        if key == "ch05":
            monkeypatch.setenv("EXPECTED_HEAD", fixtures.git(bare, "rev-parse", fixtures.BRANCH))
            assert fixtures.git(bare, "show", fixtures.BRANCH + ":sample.py") == "VALUE = 1"
        previous = args.artifact
        if not enabled:
            assert not fixtures.git(bare, "for-each-ref", "refs/elims/runs/")
            break
        events = fixtures.git(bare, "show", "refs/elims/runs/7:events.jsonl")
        assert "private-value-156" not in events and "ch05" in events
        assert "report.md" not in fixtures.git(bare, "ls-tree", "--name-only", "refs/elims/runs/7")
    if enabled:
        assert agents.chapters == ["ch05", "ch06", "ch06"]
        starts = [
            json.loads(line)["data"]["attempt"]
            for line in events.splitlines()
            if json.loads(line)["kind"] == "chapter-started"
        ]
        assert starts == ([1, 1, 2] if explicit else [1, 1])


def schedule_retry(delivery, monkeypatch):
    flow = delivery.load_flow()
    monkeypatch.setenv("ELIMS_GATE_OWNERS", "owner")
    comments = [{"user": {"login": "owner"}, "body": '<!-- elims-delivery: {"class":"transient"} -->'}]
    monkeypatch.setattr(delivery, "load_flow", lambda: flow)
    monkeypatch.setattr(flow, "issue_comments", lambda *args: comments)
    commands = []
    with monkeypatch.context() as local:
        local.setattr(flow, "project_config", lambda root: ("owner", 1, "owner/repo"))
        local.setattr(flow, "published_plans", lambda root: [1])
        local.setattr(flow, "leaf_numbers", lambda graph: [7])
        local.setattr(flow, "issue_states", lambda numbers: {7: {"state": "OPEN", "labels": [flow.READY_LABEL]}})
        local.setattr(flow.subprocess, "run", lambda command, **kw: commands.append(command))
        assert flow.main(["retry", "--apply"]) == 0
    note, dispatch = commands
    comments.append({"user": {"login": "owner"}, "body": note[-1]})
    assert dispatch[-1].startswith("retry_id=")
    monkeypatch.setenv("ELIMS_RETRY_ID", dispatch[-1].split("=")[1])


def test_checkpoint_redaction_and_concurrent_writer(tmp_path, monkeypatch):
    import subprocess

    import runner_checkpoint as checkpoints

    monkeypatch.syspath_prepend(str(SHARED / "tests"))
    import test_accept_limitations as fixtures

    bare = fixtures.origin.__wrapped__(tmp_path)
    root = fixtures.clone(bare, tmp_path / "writer", "main")
    first, second = [
        checkpoints.RunManifest.open(tmp_path / name, {"issue": 7, "branch": "candidate"})
        for name in ("first", "second")
    ]
    first.remote_tip = second.remote_tip = ""
    first.append("test", {"value": "private-value-156"})
    monkeypatch.setenv("TEST_SECRET", "private-value-156")
    checkpoints.save_checkpoint(root, first)
    assert "private-value-156" not in fixtures.git(bare, "show", "refs/elims/runs/7:events.jsonl")
    with pytest.raises(subprocess.CalledProcessError):
        checkpoints.save_checkpoint(root, second)
    fixtures.git(root, "branch", "candidate")
    second.start_chapter("ch05", 2)
    with pytest.raises(subprocess.CalledProcessError):
        checkpoints.save_checkpoint(
            root,
            second,
            push=["git", "push", "--atomic", "-u", "origin", "candidate", "HEAD:refs/elims/red/7"],
            key="push:ch05",
        )
    assert not second.operation_completed("push:ch05")
    assert not fixtures.git(bare, "for-each-ref", "refs/heads/candidate", "refs/elims/red/7")
    assert fixtures.git(bare, "rev-parse", "refs/elims/runs/7") == first.remote_tip


def test_lockfile_package_is_not_a_token(monkeypatch):
    from runner_publication import _safe_text

    assert _safe_text(b"/ghp_import-2.1.0.tar.gz") == "/ghp_import-2.1.0.tar.gz"
    with pytest.raises(ValueError):
        _safe_text(b"ghp_" + b"A" * 36)
    monkeypatch.setenv("TEST_SECRET", "ghp_import")
    with pytest.raises(ValueError):
        _safe_text(b"ghp_import")


def test_config_and_timeout_boundary():
    config = yaml.safe_load((WORKFLOW.parent / "elims-config.yml").read_text())
    assert config["jobs"]["read"]["steps"][0]["with"]["ref"] == "refs/heads/main"
    for name in ["delivery", "feature", "planning"]:
        jobs = yaml.safe_load((WORKFLOW.parent / f"elims-{name}.yml").read_text())["jobs"]
        sessions = [job for key, job in jobs.items() if key.startswith("session")]
        assert sessions
        for session in sessions:
            assert "vars.ELIMS_SESSION_TIMEOUT_SECONDS" in str(session)


def test_metrics_outage_cannot_reverse_a_published_outcome(tmp_path, monkeypatch, capsys):
    import afk_delivery as delivery
    from runner_publication import PublicationRunner

    runner = PublicationRunner(tmp_path, True, False, tmp_path / "logs")

    def outage(*args):
        raise RuntimeError("private")

    monkeypatch.setattr(delivery, "split_checkout", lambda *_: None)
    monkeypatch.setattr(delivery, "deliver_chapters", lambda *_: "ready-for-human-acceptance")
    monkeypatch.setattr(delivery, "file_follow_ups", outage)
    monkeypatch.setattr(delivery, "report_metrics", outage)
    args = argparse.Namespace(chapter="ch08", session_result="success", artifact=tmp_path)
    assert delivery.publish_one(args, runner, {"issue": 7}, ("owner", 1, "owner/repo")) == 0
    output = capsys.readouterr().out
    assert output.count("::warning::") == 2 and "private" not in output


class RedFixture:
    def session(self, prompt, cwd):
        import test_accept_limitations as fixtures
        from runner_gates import CHAPTERS

        ref = "refs/elims/red/ISSUE-7"
        if prompt.startswith(CHAPTERS["ch05"].command):
            base = fixtures.git(cwd, "rev-parse", "HEAD")
            assert f"--base {base} --leaf ISSUE-7" in prompt
            test = cwd / "test_red.py"
            test.write_text("assert False\n")
            tree = fixtures.anchored_tree_id(cwd, "HEAD", include_working_tree=True)
            test.unlink()
            commit = fixtures.git(cwd, "commit-tree", tree, "-p", base, "-m", "failing test")
            fixtures.git(cwd, "update-ref", ref, commit)
        elif prompt.startswith(CHAPTERS["ch06"].command):
            assert fixtures.git(cwd, "show", ref + ":test_red.py") == "assert False"
        return super().session(prompt, cwd)


@pytest.mark.parametrize("key", ["ELIMS_BOT_TOKEN", "ELIMS_APP_PRIVATE_KEY", "ELIMS_AUTOMATION_TOKEN"])
def test_publication_settings_block_client_start(tmp_path, monkeypatch, key):
    import runner_session
    from runner_gates import CHAPTERS as contracts

    monkeypatch.setenv(key, "synthetic-publisher")
    monkeypatch.setattr(runner_session.claude_runtime, "probe", lambda *_: pytest.fail("client started"))
    runner = runner_session.Runner(tmp_path, False, False, tmp_path / "logs")
    with pytest.raises(ValueError, match="Automation credential present"):
        runner.claude(contracts["ch05"], "fixture", argparse.Namespace())


@pytest.mark.skipif(sys.platform != "linux", reason="Linux job fixture")
@pytest.mark.parametrize("leak", ["none", "env", "config", "process", "file"])
def test_session_child_with_synthetic_job_surfaces(tmp_path, monkeypatch, leak):
    """Use a real client subprocess with only constructed data. Never inspect host processes."""
    import os

    import runner_session
    from runner_gates import CHAPTERS as contracts

    job = yaml.safe_load(WORKFLOW.read_text())["jobs"]["session_ch05"]
    step = next(step for step in job["steps"] if step.get("id") == "session")
    assert step["env"]["GH_TOKEN"] == "${{ github.token }}"  # noqa: S105 - workflow expression
    assert step["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}"  # noqa: S105 - workflow expression
    root = tmp_path / "workspace"
    root.mkdir()
    plugin = tmp_path / "plugin"
    plugin.mkdir()
    for name in list(os.environ):
        if name not in {"PATH", "LANG", "TMPDIR", "SYSTEMROOT"}:
            monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GH_TOKEN", "synthetic-reader")
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "synthetic-model")
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    monkeypatch.setenv("GITHUB_ENV", str(tmp_path / "env"))
    monkeypatch.setenv("GITHUB_PATH", str(tmp_path / "path"))
    canary = "synthetic-publisher"
    if leak == "env":
        monkeypatch.setenv("FIXTURE_VALUE", canary)
    config = root / "fixture.gitconfig"
    config.write_text("[fixture]\nvalue = " + (canary if leak == "config" else "reader") + "\n")
    process = root / "fixture-processes/1"
    process.mkdir(parents=True)
    (process / "environ").write_bytes(b"ROLE=" + (canary.encode() if leak == "process" else b"reader") + b"\0")
    (root / "fixture-file").write_text(canary if leak == "file" else "safe")
    binary = tmp_path / "stub-client"
    binary.write_text(
        f"#!{sys.executable} -I\n"
        + """
import json, os, subprocess
from pathlib import Path
assert os.environ['GH_TOKEN'] == 'synthetic-reader'
assert os.environ['CLAUDE_CODE_OAUTH_TOKEN'] == 'synthetic-model'
assert not {'GITHUB_OUTPUT', 'GITHUB_STEP_SUMMARY', 'GITHUB_ENV', 'GITHUB_PATH'}.intersection(os.environ)
samples = [
    *[value.encode() for value in os.environ.values()],
    subprocess.check_output(['git', 'config', '--file', 'fixture.gitconfig', '--list']),
    *[path.read_bytes() for path in Path('fixture-processes').glob('*/environ')],
    Path('fixture-file').read_bytes(),
]
detected = any(b'synthetic-publisher' in sample for sample in samples)
print(json.dumps(dict(type='system', subtype='init', plugins=[dict(name='sw-factory')], permissionMode='auto')))
verdict = 'implementation-blocked' if detected else 'implementation-complete'
print(json.dumps(dict(type='result', subtype='success', is_error=False, result='VERDICT: ' + verdict)))
"""
    )
    binary.chmod(0o700)
    original = runner_session.shutil.which
    monkeypatch.setattr(
        runner_session.shutil, "which", lambda name: str(binary) if name == "claude" else original(name)
    )
    monkeypatch.setattr(runner_session.claude_runtime, "probe", lambda *_: "2.1.324")
    runner = runner_session.Runner(root, False, False, tmp_path / "logs")
    args = argparse.Namespace(plugin_dir=plugin, permission_mode="auto", max_turns=1)
    verdict = runner.claude(contracts["ch05"], "fixture", args)
    assert verdict == ("implementation-complete" if leak == "none" else "implementation-blocked")
    assert canary not in (tmp_path / "logs/ch05.jsonl").read_text()


@pytest.mark.parametrize("delivery", [True, False])
def test_changed_hook_blocks_candidate_checkout(tmp_path, delivery):
    import afk_delivery
    import afk_planning

    hooks = ".claude/skills/sw-factory/skills/shared/hooks"

    class Checkout:
        log_dir = tmp_path / "logs"

        def run(self, command, **kwargs):
            if command[1] == "diff":
                if delivery:
                    assert hooks in command
                else:
                    assert "--no-renames" in command
                return hooks + "/guard_mcp.py"
            if command[1] == "for-each-ref":
                return "feat/1-test"
            return "base"

    with pytest.raises(ValueError, match="session control"):
        if delivery:
            leaf = {"state": "OPEN", "ready": True, "issue": 1}
            afk_delivery.split_checkout(argparse.Namespace(chapter="ch05"), Checkout(), leaf)
        else:
            afk_planning.job_checkout(Checkout(), "integration/1-test", planning=False)


@pytest.mark.parametrize("delivery", [True, False])
@pytest.mark.parametrize("candidate_edit", [True, False])
def test_control_changes_since_fork(tmp_path, monkeypatch, delivery, candidate_edit):
    import afk_delivery
    import afk_planning
    from runner_publication import PublicationRunner

    monkeypatch.syspath_prepend(str(SHARED / "tests"))
    import test_accept_limitations as fixtures

    bare = fixtures.origin.__wrapped__(tmp_path)
    writer = fixtures.clone(bare, tmp_path / "writer", "main")
    git = fixtures.git
    branch = fixtures.BRANCH if delivery else "integration/7-test"
    git(writer, "switch", "-c", branch)
    path = ".mcp.json" if candidate_edit else "candidate.txt"
    (writer / path).write_text("{}")
    git(writer, "add", path)
    git(writer, "commit", "-m", "Candidate change")
    git(writer, "push", "origin", branch)
    git(writer, "switch", "main")
    settings = writer / ".claude/settings.json"
    settings.parent.mkdir(exist_ok=True)
    settings.write_text("{}")
    git(writer, "add", ".claude/settings.json")
    git(writer, "commit", "-m", "Main-only settings change")
    git(writer, "push", "origin", "main")
    root = fixtures.clone(bare, tmp_path / "trusted", "main")
    runner = PublicationRunner(root, True, False, tmp_path / "logs")

    def checkout():
        if delivery:
            afk_delivery.split_checkout(argparse.Namespace(chapter="ch05"), runner, fixtures.leaf())
        else:
            afk_planning.job_checkout(runner, branch, planning=False)

    if candidate_edit:
        with pytest.raises(ValueError, match="session control"):
            checkout()
    else:
        checkout()
        assert (runner.root / path).is_file()


@pytest.mark.parametrize("role", ["session", "publish"])
def test_approved_spec_changed_on_main(tmp_path, monkeypatch, role):
    import afk_delivery as delivery
    from runner_publication import PublicationRunner

    monkeypatch.syspath_prepend(str(SHARED / "tests"))
    import test_accept_limitations as fixtures

    monkeypatch.setenv("ELIMS_DURABLE_RESUME", "1")
    bare = fixtures.origin.__wrapped__(tmp_path)
    main = fixtures.clone(bare, tmp_path / "main", "main")
    head = fixtures.git(main, "rev-parse", "HEAD")
    checkpoint = delivery.runner_checkpoint.open_checkpoint(
        main, tmp_path / "prior", fixtures.leaf(), head, durable=True
    )
    checkpoint.start_chapter("ch05", 3)
    checkpoint.complete_chapter("ch05", head, "ch05-report.md")
    delivery.runner_checkpoint.save_checkpoint(main, checkpoint)
    (main / "spec.md").write_text("New approved requirements")
    fixtures.git(main, "commit", "-am", "Revise specification")
    fixtures.git(main, "push", "origin", "main")
    runner = PublicationRunner(main, role == "publish", False, tmp_path / "logs")
    with pytest.raises(ValueError, match="approved artifacts"):
        delivery.split_checkout(argparse.Namespace(chapter="ch05", role=role), runner, fixtures.leaf())
    assert runner.root == main


@pytest.mark.parametrize("failure", ["comment", "dispatch"])
def test_retry_failure_isolated_by_issue(monkeypatch, capsys, failure):
    import subprocess

    import afk_delivery

    flow = afk_delivery.load_flow()
    monkeypatch.setenv("ELIMS_GATE_OWNERS", "owner")
    comments = [{"user": {"login": "owner"}, "body": '<!-- elims-delivery: {"class":"transient"} -->'}]
    monkeypatch.setattr(flow, "issue_comments", lambda *args: comments)
    monkeypatch.setattr(flow, "project_config", lambda root: ("owner", 1, "owner/repo"))
    monkeypatch.setattr(flow, "published_plans", lambda root: [1])
    monkeypatch.setattr(flow, "leaf_numbers", lambda graph: [7, 8])
    monkeypatch.setattr(
        flow, "issue_states", lambda numbers: {n: {"state": "OPEN", "labels": [flow.READY_LABEL]} for n in numbers}
    )
    calls = []

    def execute(command, **kwargs):
        calls.append(command)
        if failure == "comment" and "7" in command:
            raise OSError("sensitive diagnostic")
        if failure == "dispatch" and "issue=7" in command:
            raise subprocess.CalledProcessError(1, command, stderr="sensitive diagnostic")

    monkeypatch.setattr(flow.subprocess, "run", execute)
    assert flow.main(["retry", "--apply"]) == 1
    assert sum("issue=8" in cmd for cmd in calls) == 1
    assert sum("issue=7" in cmd for cmd in calls) == int(failure == "dispatch")
    captured = capsys.readouterr()
    assert "#7" in captured.err and failure in captured.err
    assert "sensitive diagnostic" not in captured.err + captured.out
    assert "started 1 delivery run" in captured.out
