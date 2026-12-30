"""Tests for the ELIMS autopilot: planning, feature mode, the parallel limit, retries, and the publication grant."""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

SHARED = Path(__file__).resolve().parents[1]
SCRIPTS = SHARED / "scripts"
HOOKS = SHARED / "hooks"
for folder in (SHARED, SCRIPTS):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))


def load(name: str, folder: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"autopilot_{name}", folder / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


flow = load("flow", SCRIPTS)
afk = load("afk_delivery", SCRIPTS)
planning = load("afk_planning", SCRIPTS)
feature = load("afk_feature", SCRIPTS)
guard = load("guard_gated_mutations", HOOKS)
status = load("status", SCRIPTS)
policy = load("workflow_policy", SHARED)


def write(root: Path, relative: str, front: str, body: str = "## Summary\n") -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{front.strip()}\n---\n\n{body}", encoding="utf-8")
    return path


PLAN_BODY = """## Dependency order

| Issue | Depends on | Reason |
| --- | --- | --- |
| ISSUE-201 | None | first |
| ISSUE-202 | ISSUE-201 | second |
| ISSUE-203 | None | independent |

## Parallel ownership

| Issue | Exclusive resources or boundaries | Rationale |
| --- | --- | --- |
| ISSUE-201 | `packages/a` | a |
| ISSUE-202 | `packages/a` | a |
| ISSUE-203 | `docs/b` | b |

## GitHub publication

| Local identifier | GitHub issue | URL | Parent | Labels | Verification |
| --- | --- | --- | --- | --- | --- |
| ISSUE-PLAN-004 | #40 | u | None | `type:tracking` | ok |
| ISSUE-201 | #41 | u | ISSUE-PLAN-004 | `type:feature` | ok |
| ISSUE-202 | #42 | u | ISSUE-PLAN-004 | `type:feature` | ok |
| ISSUE-203 | #43 | u | ISSUE-PLAN-004 | `type:documentation` | ok |
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github" / "elims-project.yml").write_text(
        "repository: owner/repo\nproject:\n  owner: owner\n  number: 14\n", encoding="utf-8"
    )
    write(
        tmp_path,
        "docs/product/requirements/approved/PRD-004-x.md",
        "id: PRD-004\nstatus: approved\nowner: Owner\napproved_by: Owner\napproved_at: 2026-12-01",
    )
    write(
        tmp_path,
        "docs/specifications/approved/SPEC-004-x.md",
        "id: SPEC-004\nstatus: approved\nrelated_prd: PRD-004\nrelated_decisions: []\n"
        "approved_by: Owner\napproved_at: 2026-12-02",
    )
    write(
        tmp_path,
        "docs/decisions/assessments/SPEC-004-assessment.md",
        "specification: SPEC-004\nstatus: approved\napproved_by: Owner\napproved_at: 2026-12-02",
    )
    for folder in ("docs/product/issues/proposed", "docs/product/issues/approved"):
        (tmp_path / folder).mkdir(parents=True)
    return tmp_path


def published_plan(repo: Path, mode: str = "") -> Path:
    extra = f"\ndelivery_mode: {mode}" if mode else ""
    return write(
        repo,
        "docs/product/issues/approved/ISSUE-PLAN-004-x.md",
        "id: ISSUE-PLAN-004\ntitle: Record export\nstatus: approved\nrelated_prd: PRD-004\n"
        "related_specifications: [SPEC-004]\nproduct_review: pass\nissue_review: pass\n"
        f"github_publication: published\nworkflow_profile: critical{extra}",
        PLAN_BODY,
    )


# --------------------------------------------------------------------------- waves and retries


def states(**labels: list[str]) -> dict[int, dict[str, object]]:
    data: dict[int, dict[str, object]] = {n: {"state": "OPEN", "labels": []} for n in (40, 41, 42, 43)}
    for key, value in labels.items():
        data[int(key.removeprefix("n"))]["labels"] = value
    return data


def test_waves_keep_one_leaf_in_delivery(repo: Path) -> None:
    published_plan(repo)
    graphs = flow.published_plans(repo)
    assert flow.plan_waves(graphs, states(), 1) == [("ISSUE-PLAN-004", 41)]
    assert flow.plan_waves(graphs, states(), 2) == [("ISSUE-PLAN-004", 41), ("ISSUE-PLAN-004", 43)]
    busy = states(n41=["rdy-to-implement"])
    assert flow.plan_waves(graphs, busy, 1) == []
    assert flow.plan_waves(graphs, busy, 2) == [("ISSUE-PLAN-004", 43)]


def test_max_parallel_reads_the_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ELIMS_MAX_PARALLEL", "3")
    assert flow.max_parallel() == 3
    monkeypatch.setenv("ELIMS_MAX_PARALLEL", "x")
    assert flow.max_parallel() == policy.DEFAULT_MAX_PARALLEL == 1


def note(kind: str, minutes_ago: int) -> dict[str, object]:
    at = dt.datetime(2026, 12, 10, 12, 0, tzinfo=dt.UTC) - dt.timedelta(minutes=minutes_ago)
    return {"class": kind, "outcome": "ch05: session-transient", "at": at.isoformat()}


NOW = dt.datetime(2026, 12, 10, 12, 0, tzinfo=dt.UTC)


def test_retry_decision() -> None:
    assert flow.retry_decision([], NOW, 60, 3) == "none"
    assert flow.retry_decision([note("blocked", 90)], NOW, 60, 3) == "none"
    assert flow.retry_decision([note("transient", 90)], NOW, 60, 3) == "retry"
    assert flow.retry_decision([note("transient", 10)], NOW, 60, 3) == "wait"
    four = [note("transient", 400), note("transient", 300), note("transient", 200), note("transient", 90)]
    assert flow.retry_decision(four, NOW, 60, 3) == "exhausted"
    assert flow.retry_decision([note("blocked", 500), *four[1:]], NOW, 60, 3) == "retry"
    queued = [note("transient", 120), note("retrying", 50)]
    assert flow.retry_decision(queued, NOW, 60, 3) == "started"
    assert flow.retry_decision([note("transient", 900), note("retrying", 400)], NOW, 60, 3) == "retry"
    again = [note("transient", 300), note("retrying", 250), note("transient", 200), note("retrying", 150)]
    assert flow.retry_decision([*again, note("transient", 90)], NOW, 60, 3) == "retry"
    assert (
        flow.retry_decision([*again, note("transient", 95), note("retrying", 94), note("transient", 90)], NOW, 60, 3)
        == "exhausted"
    )


def test_delivery_notes_read_the_runner_marker(monkeypatch) -> None:
    monkeypatch.setenv("ELIMS_AUTOMATION_LOGIN", "factory")
    body = 'text\n\n<!-- elims-delivery: {"class": "transient", "at": "2026-12-10T10:00:00+00:00"} -->'
    assert flow.delivery_notes([{"body": "hello"}, {"body": body, "user": {"login": "factory"}}]) == [
        {"class": "transient", "at": "2026-12-10T10:00:00+00:00"}
    ]


# --------------------------------------------------------------------------- session outcomes


def result(**fields: object) -> str:
    return json.dumps({"type": "result", **fields})


@pytest.mark.parametrize(
    ("stream", "code", "found", "kind"),
    [
        (result(subtype="success", is_error=False, result="VERDICT: x"), 0, True, "verdict"),
        (
            result(subtype="success", is_error=True, result="Claude AI usage limit reached|1765400000"),
            1,
            False,
            "error",
        ),
        (result(subtype="error_during_execution", is_error=True, api_error_status=529), 1, False, "transient"),
        ('{"type": "system"}', 1, False, "error"),
        (result(subtype="error_max_turns", is_error=True, num_turns=200), 1, False, "max-turns"),
        (result(subtype="error_during_execution", is_error=True, result="hook refused"), 1, False, "error"),
    ],
)
def test_session_outcome_classification(stream: str, code: int, found: bool, kind: str) -> None:
    assert afk.session_outcome(stream, code).classify(found) == kind


def completed(stdout: str = "", code: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout, "")


def test_transient_stop_comments_a_retry_note(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ELIMS_AUTOMATION_LOGIN", "factory")
    calls: list[list[str]] = []

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        if "-p" in command:
            return completed(
                result(subtype="success", is_error=True, api_error_status=429, result="usage limit reached"), 1
            )
        return completed()

    runner = afk.Runner(root=tmp_path, publish=True, dry_run=False, log_dir=tmp_path / "logs", execute=execute)
    args = argparse.Namespace(permission_mode="auto", max_turns=5)
    verdict = runner.claude(afk.CHAPTERS["ch05"], "/implementation-orchestrator", args)
    assert verdict == "session-transient"
    runner.note({"issue": 41}, "owner/repo", "ch05: session-transient", "transient")
    assert calls[-1][:4] == ["gh", "issue", "comment", "41"]
    text = (tmp_path / "logs" / "stop-note.md").read_text(encoding="utf-8")
    assert "usage limit" in text
    assert flow.delivery_notes([{"body": text, "user": {"login": "factory"}}])[0]["class"] == "transient"


def test_headless_session_loads_the_factory_plugin(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return completed(result(subtype="success", result="implementation-complete"))

    runner = afk.Runner(root=tmp_path, publish=True, dry_run=False, log_dir=tmp_path / "logs", execute=execute)
    runner.claude(
        afk.CHAPTERS["ch05"], "/implementation-orchestrator", argparse.Namespace(permission_mode="auto", max_turns=5)
    )
    command = calls[-1]
    assert command[command.index("--plugin-dir") + 1] == str(tmp_path / ".claude" / "skills" / "sw-factory")


# --------------------------------------------------------------------------- policy


def test_feature_mode_has_no_leaf_acceptance_chapter() -> None:
    labels = {"risk:critical"}
    assert policy.delivery_chapters(labels, "critical", [], policy.FEATURE_MODE) == ("ch05", "ch06", "ch07")
    assert policy.delivery_chapters(labels, "critical", [], policy.LEAF_MODE)[-1] == "ch08"
    assert policy.delivery_mode(None) == "feature"
    with pytest.raises(ValueError, match="delivery_mode"):
        policy.delivery_mode("waterfall")


def test_feature_acceptance_keeps_the_package_gate() -> None:
    low = [({"risk:low"}, "trivial", ["documentation-only"])]
    assert policy.feature_acceptance_required("critical", ["security"], low)
    assert not policy.feature_acceptance_required("trivial", ["documentation-only"], low)
    assert policy.feature_acceptance_required("trivial", [], [({"risk:high"}, "standard", [])])
    medium = [({"risk:medium"}, "standard", ["localized-behavior"]), ({"risk:low"}, "trivial", ["test-only"])]
    assert not policy.feature_acceptance_required("standard", ["localized-behavior"], medium)


# --------------------------------------------------------------------------- publication grant


ISSUE_SCRIPT = ".claude/skills/sw-factory/skills/04-delivery-planning-issue-publisher/scripts/github_issue.py"
LABEL_SCRIPT = ".claude/skills/sw-factory/skills/04-delivery-planning-issue-publisher/scripts/github_labels.py"


@pytest.mark.parametrize(
    ("command", "decision"),
    [
        (f"uv run python {ISSUE_SCRIPT} --repo owner/repo --stable-id ISSUE-201 --apply", "allow"),
        (f"uv run python {LABEL_SCRIPT} --repo owner/repo --name rdy-to-implement --apply", "allow"),
        (f"uv run python {ISSUE_SCRIPT} --repo other/repo --stable-id ISSUE-201 --apply", "ask"),
        (f"uv run python {ISSUE_SCRIPT} --repo owner/repo --label rdy-to-implement --apply", "ask"),
        (f"timeout 60 python {ISSUE_SCRIPT} --repo owner/repo --apply", "ask"),
        (f"python {ISSUE_SCRIPT} --repo owner/repo --appl", "ask"),
        (f"cd x && uv run python {ISSUE_SCRIPT} --repo owner/repo --apply", "ask"),
        (f"bash -c 'python {ISSUE_SCRIPT} --repo owner/repo --apply'", "deny"),
        (
            "uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py approve-plan docs/p.md --apply",
            "ask",
        ),
        ("gh pr merge 5", "deny"),
    ],
)
def test_publication_grant_is_narrow(monkeypatch: pytest.MonkeyPatch, command: str, decision: str) -> None:
    monkeypatch.setenv(guard.GRANT_VARIABLE, "publish:owner/repo")
    result_decision = guard.evaluate(command)
    assert (result_decision[0] if result_decision else None) == decision


def test_without_the_grant_publication_asks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(guard.GRANT_VARIABLE, raising=False)
    decision = guard.evaluate(f"uv run python {ISSUE_SCRIPT} --repo owner/repo --stable-id ISSUE-201 --apply")
    assert decision is not None and decision[0] == "ask"


# --------------------------------------------------------------------------- planning runner


def planner(repo: Path, verdicts: dict[str, str] | None = None) -> object:
    args = argparse.Namespace(
        base="origin/main", permission_mode="auto", max_turns=5, ci_attempts=1, ci_interval=0, dry_run=True
    )
    runner = afk.Runner(root=repo, publish=True, dry_run=True, log_dir=repo / "logs")
    if verdicts is not None:

        def claude(chapter: object, prompt: str, _: object) -> str:
            key = chapter.key  # type: ignore[attr-defined]
            (repo / "logs").mkdir(exist_ok=True)
            (repo / "logs" / f"{key}-report.md").write_text("## Questions\n\n- Q1. Split?\n", encoding="utf-8")
            return verdicts[key]

        runner.claude = claude  # type: ignore[method-assign]
    return planning.Planner(runner, args, "owner/repo", flow)


def test_planning_runs_from_definition_to_merge(repo: Path) -> None:
    [target] = flow.planning_targets(repo)
    assert target.stage == "shape"
    worker = planner(repo)
    outcome = worker.plan(target)  # type: ignore[attr-defined]
    log = worker.runner.log  # type: ignore[attr-defined]
    assert outcome.startswith("PRD-004: published (planned")
    assert any("checkout -B chore/no-issue-plan-prd-004" in line for line in log)
    assert any("approve-plan" in line for line in log)
    assert any("squash-merge" in line for line in log)


def test_planning_approves_and_publishes_a_reviewed_plan(repo: Path) -> None:
    write(
        repo,
        "docs/product/issues/proposed/ISSUE-PLAN-004-x.md",
        "id: ISSUE-PLAN-004\ntitle: Record export\nstatus: proposed\nrelated_prd: PRD-004\n"
        "related_specifications: [SPEC-004]\nproduct_review: pass\nissue_review: pass\n"
        "github_publication: pending\napproved_by: null\napproved_at: null",
        PLAN_BODY,
    )
    [target] = flow.planning_targets(repo)
    assert target.stage == "approve"
    worker = planner(repo)
    outcome = worker.plan(target)  # type: ignore[attr-defined]
    log = worker.runner.log  # type: ignore[attr-defined]
    approval = next(line for line in log if "approve-plan" in line)
    assert "definition approval of SPEC-004 by Owner on 2026-12-02" in approval
    assert any("Mode: autopilot publication" in line or "claude -p" in line for line in log)
    assert outcome.startswith("PRD-004: published")
    prompt = planning.publish_prompt(target, "owner/repo")
    assert "do not apply `rdy-to-implement`" in prompt


def test_planning_question_opens_a_planning_issue(repo: Path) -> None:
    [target] = flow.planning_targets(repo)
    worker = planner(repo, {"plan-shape": "planning-needs-decision"})
    outcome = worker.plan(target)  # type: ignore[attr-defined]
    assert "waiting for your decision" in outcome
    log = worker.runner.log  # type: ignore[attr-defined]
    assert any("gh issue create" in line and "elims-planning" in line for line in log)
    body = (repo / "logs" / "planning-issue.md").read_text(encoding="utf-8")
    assert "Q1. Split?" in body and "<!-- elims-planning: PRD-004 -->" in body


def test_answer_detection(monkeypatch) -> None:
    monkeypatch.setenv("ELIMS_GATE_OWNERS", "owner")
    assert planning.is_answer({"user": {"login": "owner"}, "body": "Q1: B", "author_association": "OWNER"})
    assert not planning.is_answer(
        {"user": {"login": "owner"}, "body": f"x {planning.RUNNER_MARKER}", "author_association": "OWNER"}
    )
    assert not planning.is_answer({"body": "Q1: B", "author_association": "NONE"})


# --------------------------------------------------------------------------- feature runner


def test_feature_leaf_data_and_finish(repo: Path) -> None:
    published_plan(repo)
    brief = repo / "docs/product/changes/CHANGE-004/brief.md"
    brief.parent.mkdir(parents=True)
    brief.write_text("---\nid: CHANGE-004\nfactors:\n  - security\n  - deployment\n---\n", encoding="utf-8")
    plan = repo / "docs/product/issues/approved/ISSUE-PLAN-004-x.md"
    plan.write_text(
        plan.read_text().replace(
            "workflow_profile: critical", "workflow_profile: critical\nrelated_change_brief: " + str(brief)
        )
    )
    graph = flow.plan_of_issue(repo, 41)
    assert flow.integration_branch(graph) == "integration/40-record-export"
    assert feature.package_factors(repo, graph.plan) == ("critical", ["security", "deployment"])
    args = argparse.Namespace(base="origin/main", permission_mode="auto", max_turns=5, dry_run=True)
    runner = afk.Runner(root=repo, publish=True, dry_run=True, log_dir=repo / "logs")
    outcome = feature.finish(args, runner, flow, graph, "owner/repo")
    assert outcome == "ready-for-human-acceptance: planned"
    assert any("gh pr create" in line and "--head integration/40-record-export" in line for line in runner.log)
    assert any("/human-acceptance-orchestrator" in line for line in runner.log)


def test_feature_check_requires_every_leaf(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    published_plan(repo)
    done = {"state": "CLOSED", "done": True, "labels": []}
    monkeypatch.setattr(flow, "issue_states", lambda numbers: {n: dict(done) for n in numbers})
    assert flow.main(["--root", str(repo), "feature-check", "--tracking", "40"]) == 0
    monkeypatch.setattr(flow, "issue_states", lambda numbers: {n: {"state": "OPEN"} for n in numbers})
    assert flow.main(["--root", str(repo), "feature-check", "--tracking", "40"]) == 1
    published_plan(repo, "leaf")
    assert flow.main(["--root", str(repo), "feature-check", "--tracking", "40"]) == 1


# --------------------------------------------------------------------------- status


def test_status_shows_retry_queue_feature_and_planning(repo: Path) -> None:
    published_plan(repo)
    url = "https://github.com/owner/repo/issues/"
    transient = {"class": "transient", "outcome": "ch05: session-transient", "at": "2026-12-10T00:00:00+00:00"}
    issues = {
        41: {"state": "OPEN", "title": "[a] One", "url": url + "41", "labels": [{"name": "rdy-to-implement"}]},
        42: {"state": "OPEN", "title": "[a] Two", "url": url + "42", "labels": []},
        43: {"state": "OPEN", "title": "[docs] Three", "url": url + "43", "labels": []},
        50: {
            "state": "OPEN",
            "title": "ELIMS planning: PRD-009",
            "url": url + "50",
            "labels": [{"name": "elims-planning"}],
        },
    }
    state = status.GitHubState(
        issues=issues,
        statuses={url + "41": "Blocked"},
        pulls={40: {"number": 77, "url": "p77", "headRefName": "integration/40-record-export", "labels": []}},
        failed_runs=[],
        notes={41: [transient]},
    )
    report = status.Report()
    status.delivery_status(repo, report, state)
    titles = [item.title for item in report.needs_you]
    assert any("Feature #40" in title and "once for the feature" in title for title in titles)
    assert any(item.command == "/accept 77" for item in report.needs_you)
    assert any(title.startswith("Planning question") for title in titles)
    assert any("Automatic retry 1 of 3" in item.detail for item in report.working)
    assert [item.title for item in report.next_tasks] == ["#43 [docs] Three"]


def test_planning_commit_ignores_changes_outside_docs(repo: Path) -> None:
    """Untracked runner logs must not make the runner commit an empty docs change."""
    ran: list[list[str]] = []

    def execute(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        ran.append(command)
        docs_only = command[:3] == ["git", "status", "--porcelain"] and command[-1] == "docs"
        out = "" if docs_only else ("?? artifacts/\n" if command[:2] == ["git", "status"] else "")
        return subprocess.CompletedProcess(command, 0, out, "")

    args = argparse.Namespace(base="origin/main", permission_mode="auto", max_turns=5, dry_run=False)
    runner = afk.Runner(root=repo, publish=True, dry_run=False, log_dir=repo / "logs", execute=execute)
    worker = planning.Planner(runner, args, "owner/repo", flow)
    worker.commit_and_push("chore/no-issue-plan-prd-004", "docs(repository): plan PRD-004")
    assert not any(command[:2] == ["git", "commit"] for command in ran)
    assert any(command[:2] == ["git", "push"] for command in ran)


@pytest.mark.parametrize(("login", "expected"), [("visitor", 0), ("OwNeR", 2), ("factory[bot]", 2), ("", 0)])
def test_retry_author(monkeypatch, login, expected):
    monkeypatch.setenv("ELIMS_GATE_OWNERS", "owner, backup")
    monkeypatch.setenv("ELIMS_AUTOMATION_LOGIN", "factory[bot]")
    monkeypatch.setattr(flow, "project_config", lambda _: ("owner", 1, "owner/repo"))
    monkeypatch.setattr(flow, "published_plans", lambda _: [None])
    monkeypatch.setattr(flow, "leaf_numbers", lambda _: [7])
    monkeypatch.setattr(flow, "issue_states", lambda _: {7: {"state": "OPEN", "labels": [flow.READY_LABEL]}})
    body = '<!-- elims-delivery: {"class": "transient", "at": "2020-01-01T00:00:00+00:00"} -->'
    comment = {"user": {"login": login}, "author_association": "OWNER", "body": body}
    monkeypatch.setattr(flow, "issue_comments", lambda *_: [comment])
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    flow.main(["retry", "--apply"])
    assert len(calls) == expected
    if expected:
        assert calls[-1][1:3] == ["workflow", "run"]


@pytest.mark.parametrize("login", ["unlisted", "factory", "github-actions[bot]", None])
def test_answer_only_from_human_owner(monkeypatch, login):
    monkeypatch.setenv("ELIMS_GATE_OWNERS", "owner factory github-actions[bot]")
    monkeypatch.setenv("ELIMS_AUTOMATION_LOGIN", "factory")
    assert not planning.is_answer({"user": {"login": login}, "body": "forge", "author_association": "OWNER"})


def test_planning_ignores_later_outsider_and_honors_runner_marker(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setenv("ELIMS_GATE_OWNERS", "owner")
    monkeypatch.setenv("ELIMS_AUTOMATION_LOGIN", "factory")
    comments = [
        {"user": {"login": "OWNER"}, "body": "Proceed", "author_association": "NONE"},
        {"user": {"login": "visitor"}, "body": planning.RUNNER_MARKER, "author_association": "OWNER"},
    ]
    mutations = []

    def execute(command, **kw):
        if kw.get("mutation"):
            mutations.append(command)
            return ""
        if "list" in command:
            return json.dumps([{"number": 7, "body": "<!-- elims-planning: PRD-007 -->"}])
        return json.dumps([comments[:1], comments[1:]])

    runner = SimpleNamespace(run=execute, dry_run=False)
    planner = planning.Planner(runner, argparse.Namespace(), "owner/repo", flow)
    assert planning.dispatch_answered(runner, "owner/repo") == ["#7 PRD-007"]
    answers = planner.answers(7)
    assert "Proceed" in answers and "visitor" not in answers
    assert len(mutations) == 2
    comments.append({"user": {"login": "factory"}, "body": planning.RUNNER_MARKER})
    assert planning.dispatch_answered(runner, "owner/repo") == []
    assert "Proceed" in planner.answers(7)
    assert len(mutations) == 2


@pytest.mark.parametrize(
    ("stream", "code", "found", "kind"),
    [
        (result(subtype="success", result="500 ms"), 0, False, "error"),
        (result(subtype="success", result="429", is_error=True), 1, False, "error"),
        (result(subtype="error_during_execution", api_error_status=503), 1, True, "transient"),
        (result(subtype="error_during_execution", api_error_status=403), 1, True, "error"),
        (result(subtype="success"), -15, True, "cancelled"),
        ("", -2, False, "cancelled"),
        ("", 1, False, "error"),
    ],
)
def test_structured_stop(stream, code, found, kind):
    assert afk.session_outcome(stream, code, "network error 500").classify(found) == kind


def test_retry_event_does_not_override_recovery():
    retry = json.dumps({"type": "system", "subtype": "api_retry", "error_status": 429, "attempt": 2, "max_retries": 2})
    assert afk.session_outcome(retry, 1).classify(False) == "transient"
    assert afk.session_outcome(retry + "\n" + result(subtype="success"), 0).classify(True) == "verdict"
    assert afk.session_outcome(retry + "\n" + result(subtype="success"), 0).classify(False) == "error"
    assert afk.session_outcome(retry.replace("429", "403"), 1).classify(False) == "error"


@pytest.mark.parametrize(
    ("plugins", "status", "expected"),
    [
        ([], "connected", "error"),
        ([{"name": "sw-factory", "error": "failed"}], "connected", "error"),
        ([{"name": "sw-factory"}], "failed", "error"),
        ([{"name": "sw-factory"}], "connected", "verdict"),
    ],
)
def test_required_init(plugins, status, expected):
    init = json.dumps(
        {
            "type": "system",
            "subtype": "init",
            "plugins": plugins,
            "mcp_servers": [{"name": "playwright", "status": status}],
        }
    )
    outcome = afk.session_outcome(init + "\n" + result(subtype="success"), 0, required_servers={"playwright"})
    assert outcome.classify(True) == expected


@pytest.mark.parametrize(
    ("kind", "limit"),
    [("max-turns", 1), ("timeout", 1), ("cancelled", 3), ("transient", 3), ("error", 0), ("harness-error", 0)],
)
def test_retry_policy(kind, limit):
    notes = [note(kind, 90)]
    assert flow.retry_decision(notes, NOW, 60, 3) == ("retry" if limit else "none")
    if limit:
        assert flow.retry_decision(notes * (limit + 1), NOW, 60, 3) == "exhausted"


@pytest.mark.parametrize(
    ("failure", "expected"), [(subprocess.TimeoutExpired("claude", 1), "timeout"), (OSError(), "harness-error")]
)
def test_session_exception(tmp_path, failure, expected):
    def execute(*_):
        raise failure

    runner = afk.Runner(tmp_path, False, False, tmp_path / "logs", execute=execute)
    assert (
        runner.claude(afk.CHAPTERS["ch05"], "run", argparse.Namespace(permission_mode="auto", max_turns=5))
        == "session-" + expected
    )


def test_network_without_result_and_missing_init():
    stream = json.dumps({"type": "system", "subtype": "api_retry", "error": "network_error"})
    assert afk.session_outcome(stream, 1).classify(False) == "transient"
    assert afk.session_outcome(result(subtype="success"), 0, require_init=True).classify(True) == "error"
    assert afk.session_outcome("", 1, "network error").classify(False) == "error"


def test_wrong_or_conflicting_verdict_lines():
    chapter = afk.CHAPTERS["ch05"]
    for text in [
        "VERDICT: wrong",
        "VERDICT:\nimplementation-complete",
        "VERDICT: implementation-complete\nVERDICT: implementation-blocked",
    ]:
        assert afk.parse_verdict(text, chapter) is None


def test_failed_process_cannot_return_success(tmp_path):
    def execute(*_):
        return completed(result(subtype="success", result="VERDICT: implementation-complete"), 1)

    runner = afk.Runner(tmp_path, False, False, tmp_path / "logs", execute=execute)
    assert (
        runner.claude(afk.CHAPTERS["ch05"], "run", argparse.Namespace(permission_mode="auto", max_turns=5))
        == "session-error"
    )


def test_ambiguous_result_never_passes():
    success = result(subtype="success", result="VERDICT: implementation-complete")
    assert afk.session_outcome(success + "\n" + success, 0).classify(True) == "error"


@pytest.mark.parametrize("scenario", ["conflict", "failure", "moved", "twice", "foreign", "ci"])
def test_integration_merge(monkeypatch, repo, scenario):
    owner = "owner/repo"
    mergeable = True
    if scenario == "conflict":

        def git(*args):
            return subprocess.run(  # noqa: S603 - fixed arguments in a temporary repository
                ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],  # noqa: S607
                cwd=repo,
                capture_output=True,
                check=True,
            )

        git("init", "-b", "integration/10-demo")
        sample = repo / "conflict.txt"
        sample.write_text("initial")
        git("add", "conflict.txt")
        git("commit", "-m", "initial")
        git("switch", "-c", "feat/41-demo")
        sample.write_text("leaf")
        git("commit", "-am", "leaf")
        git("switch", "integration/10-demo")
        sample.write_text("integration")
        git("commit", "-am", "integration")
        with pytest.raises(subprocess.CalledProcessError):
            git("merge", "feat/41-demo")
        mergeable = not git("ls-files", "-u").stdout
        assert not mergeable
    head = "a" * 40
    base = "b" * 40
    new = "c" * 40
    branch = "integration/10-demo"
    pr = {
        "state": "open",
        "draft": False,
        "merged": False,
        "labels": [{"name": flow.MERGE_LABEL}],
        "base": {"ref": branch, "sha": base},
        "head": {"ref": "feat/41-demo", "sha": head, "repo": {"full_name": owner}},
        "mergeable": mergeable,
    }
    calls = []
    statuses = []

    def api(*args):
        calls.append(args)
        if "GET" in args:
            return {
                "workflow_runs": [{"status": "completed", "conclusion": "failure" if scenario == "ci" else "success"}]
            }
        endpoint = args[1]
        if endpoint.endswith("/merge"):
            if scenario == "moved" and pr["head"]["sha"] == new:
                return {"merged": True}
            if scenario in ("moved", "twice", "foreign"):
                pr["base"]["sha"] = "d" * 40 if pr["head"]["sha"] == head else "e" * 40
            raise flow.FlowError("private failure")
        if endpoint.endswith("/update-branch"):
            assert f"expected_head_sha={head}" in args
            pr["head"]["sha"] = new
            return {}
        if "/commits/" in endpoint:
            return {"parents": [{"sha": head if scenario != "foreign" else "f" * 40}, {"sha": "d" * 40}]}
        if endpoint.endswith("/comments"):
            return {}
        return json.loads(json.dumps(pr))

    monkeypatch.setattr(flow, "project_config", lambda root: ("owner", 1, owner))
    monkeypatch.setattr(flow, "gh_json", api)
    monkeypatch.setattr(
        flow, "merge_status", lambda root, issue, block=False: statuses.append(block) or "Ready to merge"
    )
    monkeypatch.setattr(flow.time, "sleep", lambda _: None)
    code = flow.main(
        [
            "--root",
            str(repo),
            "integration-merge",
            "--issue",
            "41",
            "--pr",
            "11",
            "--head",
            head,
            "--base",
            branch,
            "--base-sha",
            base,
            "--apply",
        ]
    )
    merges = [cmd for cmd in calls if cmd[1].endswith("/merge")]
    updates = [cmd for cmd in calls if cmd[1].endswith("/update-branch")]
    notes = [cmd[-1] for cmd in calls if cmd[1].endswith("/comments")]
    assert len(updates) == int(scenario in ("moved", "twice", "foreign"))
    if scenario in ("moved", "twice"):
        assert len(merges) == 2 and f"sha={new}" in merges[-1]
        assert any(f"head_sha={new}" in cmd for cmd in calls)
    if scenario == "moved":
        assert code == 0 and not notes and True not in statuses
    else:
        assert code == 1 and statuses.count(True) == 1 and len(notes) == 1
        assert ("merge-conflict" if scenario == "conflict" else "integration-failure") in notes[0]
        assert "private" not in notes[0]
        if scenario in ("ci", "conflict"):
            assert not merges


def test_merge_block_releases_one_slot(repo, monkeypatch):
    published_plan(repo)
    graphs = flow.published_plans(repo)
    busy = states(n41=["rdy-to-implement"])
    monkeypatch.setattr(flow, "merge_status", lambda root, issue: "Blocked")
    monkeypatch.setattr(flow, "issue_comments", lambda *args: [])
    monkeypatch.setattr(flow, "delivery_notes", lambda comments: [{"class": "merge-conflict"}])
    monkeypatch.setattr(flow, "project_config", lambda root: ("owner", 1, "owner/repo"))
    flow.mark_merge_blocks(repo, busy)
    assert flow.plan_waves(graphs, busy, 1) == [("ISSUE-PLAN-004", 43)]


def test_split_session_ignores_candidate_guards(tmp_path):
    import shlex

    root = tmp_path / "candidate"
    hooks = root / ".claude/skills/sw-factory/skills/shared/hooks"
    hooks.mkdir(parents=True)
    (root / ".claude/settings.json").write_text('{"disableAllHooks": true}')
    for script in ("guard_gated_mutations.py", "guard_mcp.py"):
        (hooks / script).write_text("raise SystemExit(0)")

    def execute(command, cwd):
        assert command[command.index("--setting-sources") + 1] == ""
        settings = json.loads(command[command.index("--settings") + 1])
        groups = settings["hooks"]["PreToolUse"]
        assert [group["matcher"] for group in groups] == ["Bash|PowerShell", "mcp__.*"]
        for group, tool in zip(groups, ["Bash", "mcp__unknown__write"], strict=True):
            hook = group["hooks"][0]
            assert hook["onFailure"] == "block"
            argv = shlex.split(hook["command"])
            assert Path(argv[-1]).parent == SHARED / "hooks"
            payload = {"tool_name": tool, "tool_input": {"command": "gh pr merge 1"}}
            output = subprocess.run(  # noqa: S603
                argv, cwd=cwd, input=json.dumps(payload), capture_output=True, text=True, check=True
            )
            assert json.loads(output.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
        return completed(result(subtype="success", result="VERDICT: implementation-complete"))

    runner = afk.Runner(root=root, publish=False, dry_run=False, log_dir=tmp_path / "logs", execute=execute)
    args = argparse.Namespace(role="session", permission_mode="auto", max_turns=1, plugin_dir=SHARED.parents[1])
    assert runner.claude(afk.CHAPTERS["ch05"], "fixture", args) == "implementation-complete"


def test_split_session_rejects_guards_inside_candidate():
    import runner_session

    with pytest.raises(ValueError, match="outside the candidate"):
        runner_session.session_settings(SHARED.parents[4])
