"""Tests for the ELIMS flow automation: approvals, handoffs, label waves, and AFK delivery."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
HOOKS = Path(__file__).resolve().parents[1] / "hooks"


def load(name: str, folder: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"test_{name}", folder / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


flow = load("flow", SCRIPTS)
afk = load("afk_delivery", SCRIPTS)
guard = load("guard_gated_mutations", HOOKS)


def write(root: Path, relative: str, front: str, body: str = "## Summary\n") -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{front.strip()}\n---\n\n{body}", encoding="utf-8")
    return path


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    for folder in (
        "docs/product/requirements/draft",
        "docs/product/requirements/approved",
        "docs/specifications/proposed",
        "docs/specifications/approved",
        "docs/decisions/proposed",
        "docs/decisions/accepted",
        "docs/decisions/assessments",
        "docs/product/issues/proposed",
        "docs/product/issues/approved",
    ):
        (tmp_path / folder).mkdir(parents=True)
    write(
        tmp_path,
        "docs/product/requirements/draft/PRD-007-x.md",
        "id: PRD-007\nstatus: draft\nowner: Owner\nupdated: 2026-11-01\napproved_by: null\napproved_at: null",
    )
    return tmp_path


def prd(repo: Path) -> Path:
    return next(repo.glob("docs/product/requirements/*/PRD-007-x.md"))


def add_definition(repo: Path) -> tuple[Path, Path]:
    spec = write(
        repo,
        "docs/specifications/proposed/SPEC-009-x.md",
        "id: SPEC-009\nstatus: proposed\nowner: Owner\nrelated_prd: PRD-007\nrelated_decisions: []\n"
        "approved_by: null\napproved_at: null",
    )
    assessment = write(
        repo,
        "docs/decisions/assessments/SPEC-009-assessment.md",
        "specification: SPEC-009\nstatus: proposed\napproved_by: null\napproved_at: null\nresult: adr-not-required",
    )
    return spec, assessment


def approve(repo: Path, *paths: Path) -> None:
    changes = flow.plan_approval(list(paths), repo, "Owner", "2026-12-01")
    flow.apply_approval(changes, repo)


def test_prd_approval_sets_fields_and_moves(repo: Path) -> None:
    assert flow.next_step(repo).gate == "PRD approval"
    approve(repo, prd(repo))
    approved = repo / "docs/product/requirements/approved/PRD-007-x.md"
    meta = flow.read_meta(approved)
    assert (meta["status"], meta["approved_by"], meta["approved_at"]) == ("approved", "Owner", "2026-12-01")
    assert flow.next_step(repo).command.startswith("/specification-shaper docs/product/requirements/approved/")


def test_specification_needs_architecture_result(repo: Path) -> None:
    approve(repo, prd(repo))
    spec, assessment = add_definition(repo)
    assessment.unlink()
    with pytest.raises(flow.FlowError, match="architecture-shaper"):
        flow.plan_approval([spec], repo, "Owner", "2026-12-01")
    assert flow.next_step(repo).command.startswith("/architecture-shaper")


def test_definition_approval_is_one_gate(repo: Path) -> None:
    approve(repo, prd(repo))
    spec, assessment = add_definition(repo)
    with pytest.raises(flow.FlowError, match="together"):
        flow.plan_approval([spec], repo, "Owner", "2026-12-01")
    with pytest.raises(flow.FlowError, match="together"):
        flow.plan_approval([assessment], repo, "Owner", "2026-12-01")
    step = flow.next_step(repo)
    assert step.gate == "definition approval"
    assert "SPEC-009-x.md" in step.command and "SPEC-009-assessment.md" in step.command
    approve(repo, spec, assessment)
    assert (repo / "docs/specifications/approved/SPEC-009-x.md").is_file()
    assert flow.read_meta(assessment)["status"] == "approved"
    step = flow.next_step(repo)
    assert step.gate is None and "elims-planning.yml -f prd=PRD-007" in step.command


def test_specification_needs_approved_prd(repo: Path) -> None:
    spec, assessment = add_definition(repo)
    with pytest.raises(flow.FlowError, match="approve PRD-007 first"):
        flow.plan_approval([spec, assessment], repo, "Owner", "2026-12-01")


def test_adr_is_accepted_and_moved(repo: Path) -> None:
    approve(repo, prd(repo))
    spec, assessment = add_definition(repo)
    assessment.unlink()
    adr = write(
        repo,
        "docs/decisions/proposed/ADR-011-x.md",
        "id: ADR-011\nstatus: proposed\ndecision_makers: []\nrelated_prd: PRD-007\nrelated_specifications: [SPEC-009]",
    )
    approve(repo, spec, adr)
    meta = flow.read_meta(repo / "docs/decisions/accepted/ADR-011-x.md")
    assert meta["status"] == "accepted"
    assert meta["decision_makers"] == ["Owner"]


def test_already_approved_is_rejected(repo: Path) -> None:
    approve(repo, prd(repo))
    with pytest.raises(flow.FlowError, match="already approved"):
        flow.plan_approval([prd(repo)], repo, "Owner", "2026-12-01")


def test_moving_updates_references(repo: Path) -> None:
    note = repo / "docs/notes.md"
    note.write_text("See docs/product/requirements/draft/PRD-007-x.md.\n", encoding="utf-8")
    approve(repo, prd(repo))
    assert "requirements/approved/PRD-007-x.md" in note.read_text(encoding="utf-8")


def test_approval_writes_lf_line_endings(repo: Path) -> None:
    draft = prd(repo)
    draft.write_bytes(draft.read_bytes().replace(b"\r\n", b"\n"))
    note = repo / "docs/notes.md"
    note.write_bytes(b"See docs/product/requirements/draft/PRD-007-x.md.\n")
    approve(repo, draft)
    written = (repo / "docs/product/requirements/approved/PRD-007-x.md", note)
    assert [path.name for path in written if b"\r\n" in path.read_bytes()] == []


PLAN_BODY = """## Dependency order

| Issue | Depends on | Reason |
| --- | --- | --- |
| ISSUE-002 | None | first |
| ISSUE-003 | ISSUE-002 | second |
| ISSUE-004 | ISSUE-002 to ISSUE-003 | last |

## GitHub publication

| Local identifier | GitHub issue | URL | Parent | Labels | Verification |
| --- | --- | --- | --- | --- | --- |
| ISSUE-001 | #10 | u | None | `type:tracking` | ok |
| ISSUE-002 | #11 | u | ISSUE-001 (#10) | `type:feature`, `rdy-to-implement` | ok |
| ISSUE-003 | #12 | u | ISSUE-001 (#10) | `type:feature` | ok |
| ISSUE-004 | #13 | u | ISSUE-001 (#10) | `type:feature` | ok |
"""


def add_plan(
    repo: Path, status: str = "approved", review: str = "pass", published: str = "published", delivery: str = ""
) -> Path:
    mode = f"\ndelivery_mode: {delivery}" if delivery else ""
    folder = "approved" if status == "approved" else "proposed"
    return write(
        repo,
        f"docs/product/issues/{folder}/ISSUE-PLAN-005-x.md",
        f"id: ISSUE-PLAN-005\ntitle: Write events to standard output\nstatus: {status}\nowner: Owner\n"
        f"related_prd: PRD-007\nrelated_specifications: [SPEC-009]\nproduct_review: pass\n"
        f"issue_review: {review}\ngithub_publication: {published}\n"
        f"github_repository: owner/repo\napproved_by: null\napproved_at: null{mode}",
        PLAN_BODY,
    )


def test_planning_after_definition_approval_needs_no_human_gate(repo: Path) -> None:
    approve(repo, prd(repo))
    approve(repo, *add_definition(repo))
    assert [t.stage for t in flow.planning_targets(repo)] == ["shape"]
    plan = add_plan(repo, status="proposed", review="pending", published="pending")
    assert flow.next_step(repo).gate is None
    plan.write_text(plan.read_text().replace("issue_review: pending", "issue_review: pass"), encoding="utf-8")
    assert flow.next_step(repo).gate is None
    assert [t.stage for t in flow.planning_targets(repo)] == ["approve"]
    flow.apply_approval([flow.plan_policy_approval(plan, repo, "2026-12-02")], repo)
    approved = repo / "docs/product/issues/approved/ISSUE-PLAN-005-x.md"
    meta = flow.read_meta(approved)
    assert meta["status"] == "approved" and meta["approved_by"] == flow.AUTOPILOT
    assert meta["approval_basis"] == "definition approval of SPEC-009 by Owner on 2026-12-01"
    assert meta["delivery_mode"] == "feature"
    assert [t.stage for t in flow.planning_targets(repo)] == ["publish"]
    approved.write_text(approved.read_text().replace("github_publication: pending", "github_publication: published"))
    assert flow.planning_targets(repo) == []


def test_policy_plan_approval_needs_human_definition_and_reviews(repo: Path) -> None:
    approve(repo, prd(repo))
    spec, assessment = add_definition(repo)
    plan = add_plan(repo, status="proposed", review="pass", published="pending")
    with pytest.raises(flow.FlowError, match="human definition approval"):
        flow.plan_policy_approval(plan, repo, "2026-12-02")
    approve(repo, spec, assessment)
    plan.write_text(plan.read_text().replace("product_review: pass", "product_review: pending"), encoding="utf-8")
    with pytest.raises(flow.FlowError, match="product review"):
        flow.plan_policy_approval(plan, repo, "2026-12-02")
    plan.write_text(plan.read_text().replace("product_review: pending", "product_review: pass"), encoding="utf-8")
    approved_spec = repo / "docs/specifications/approved/SPEC-009-x.md"
    approved_spec.write_text(approved_spec.read_text().replace("approved_by: Owner", f"approved_by: {flow.AUTOPILOT}"))
    with pytest.raises(flow.FlowError, match="human definition approval"):
        flow.plan_policy_approval(plan, repo, "2026-12-02")


def test_consolidated_approval_records_the_bundle_in_one_call(repo: Path) -> None:
    approve(repo, prd(repo))
    spec, assessment = add_definition(repo)
    plan = add_plan(repo, status="proposed", review="pass", published="pending")
    approve(repo, spec, assessment, plan)
    assert (repo / "docs/specifications/approved/SPEC-009-x.md").is_file()
    assert flow.read_meta(assessment)["status"] == "approved"
    assert flow.read_meta(repo / "docs/product/issues/approved/ISSUE-PLAN-005-x.md")["status"] == "approved"
    assert [t.stage for t in flow.planning_targets(repo)] == ["publish"]


def test_waves_follow_completed_dependencies(repo: Path) -> None:
    graph = flow.plan_graph(flow.load(add_plan(repo)))
    assert graph.tracking == {"ISSUE-001"}
    assert graph.depends["ISSUE-004"] == ["ISSUE-002", "ISSUE-003"]
    states = {
        10: {"state": "OPEN", "labels": []},
        11: {"state": "CLOSED", "done": True, "labels": ["rdy-to-implement"]},
        12: {"state": "OPEN", "labels": []},
        13: {"state": "OPEN", "labels": []},
    }
    assert flow.eligible_wave(graph, states) == [12]
    states[11]["done"] = False
    assert flow.eligible_wave(graph, states) == []


def leaf(repo: Path, risk: str, delivery: str = "") -> dict[str, object]:
    approve(repo, prd(repo))
    approve(repo, *add_definition(repo))
    add_plan(repo, delivery=delivery)
    issue = {
        "title": "[utils] Write the events to standard output",
        "url": "https://github.com/owner/repo/issues/12",
        "state": "OPEN",
        "body": "- **Change factors:** `internal-reversible`\n- **Retry budget:** 4",
        "labels": [
            {"name": "type:feature"},
            {"name": f"risk:{risk}"},
            {"name": "workflow:standard"},
            {"name": "rdy-to-implement"},
        ],
    }
    return flow.resolve_leaf(repo, 12, issue)


def test_resolve_leaf(repo: Path) -> None:
    data = leaf(repo, "medium")
    assert data["branch"] == "feat/12-utils-write-events-standard-output"
    assert data["architecture"] == "docs/decisions/assessments/SPEC-009-assessment.md"
    assert data["local_id"] == "ISSUE-003"
    assert data["change_factors"] == ["internal-reversible"]
    assert data["retry_budget"] == 4
    assert data["delivery_mode"] == "feature"
    assert data["tracking_issue"] == 10
    assert data["integration_branch"] == "integration/10-write-events-standard-output"
    with pytest.raises(flow.FlowError, match="tracking"):
        flow.resolve_leaf(repo, 10, {"title": "x", "url": "u", "labels": []})


@pytest.mark.parametrize(
    ("risk", "outcome", "chapters"),
    [("low", "ready-to-merge", 3), ("high", "ready-for-human-acceptance", 4)],
)
def test_leaf_mode_delivery_plan(repo: Path, risk: str, outcome: str, chapters: int) -> None:
    runner = afk.Runner(root=repo, publish=True, dry_run=True, log_dir=repo / "logs")
    args = argparse.Namespace(base="origin/main", permission_mode="auto", max_turns=10)
    result = afk.deliver(args, runner, leaf(repo, risk, "leaf"), ("owner", 14, "owner/repo"))
    assert result.startswith(outcome)
    assert sum("claude -p" in line for line in runner.log) == chapters
    assert any("auto-merge" in line for line in runner.log) is (risk == "low")


@pytest.mark.parametrize("risk", ["low", "critical"])
def test_feature_mode_merges_every_leaf_into_the_integration_branch(repo: Path, risk: str) -> None:
    runner = afk.Runner(root=repo, publish=True, dry_run=True, log_dir=repo / "logs")
    data = leaf(repo, risk)
    args = argparse.Namespace(base="origin/main", permission_mode="auto", max_turns=10)
    args.base = afk.ensure_integration_branch(runner, str(data["integration_branch"]), args.base)
    assert args.base == "origin/integration/10-write-events-standard-output"
    assert any("refs/heads/integration/10-" in line for line in runner.log)
    result = afk.deliver(args, runner, data, ("owner", 14, "owner/repo"))
    assert result.startswith("ready-to-merge (into integration/10-write-events-standard-output")
    assert sum("claude -p" in line for line in runner.log) == 3
    assert any("auto-merge" in line for line in runner.log)
    assert any("--base integration/10-write-events-standard-output" in line for line in runner.log)


def test_recorded_acceptance_requires_structured_exact_commit_receipt(repo: Path) -> None:
    directory = repo / "docs/product/traceability"
    directory.mkdir(parents=True, exist_ok=True)
    receipt = {
        "policy_version": flow.POLICY_VERSION,
        "source": "human-supplied",
        "issue": 12,
        "candidate_commit": "head-1",
        "executor": "release owner",
        "executed_at": "2026-12-04T12:00:00Z",
        "environment": "preview-12",
        "outcome": "human-accepted",
        "scenarios": [{"id": "H01", "result": "pass", "evidence": "capture"}],
        "evidence": "acceptance/run-12",
    }
    path = directory / "ISSUE-12-acceptance.json"
    path.write_text(json.dumps(receipt), encoding="utf-8")
    assert flow.recorded_acceptance(repo, 12, "head-1") == path
    assert flow.recorded_acceptance(repo, 12, "head-2") is None

    (directory / "legacy.md").write_text("#12 human-accepted", encoding="utf-8")
    path.unlink()
    assert flow.recorded_acceptance(repo, 12, "head-1") is None


def test_delivery_stops_on_blocked_chapter(repo: Path) -> None:
    runner = afk.Runner(root=repo, publish=True, dry_run=True, log_dir=repo / "logs")
    runner.claude = lambda chapter, prompt, args: "implementation-blocked"  # type: ignore[method-assign]
    args = argparse.Namespace(base="origin/main", permission_mode="auto", max_turns=10)
    result = afk.deliver(args, runner, leaf(repo, "low"), ("owner", 14, "owner/repo"))
    assert result == "ch05: implementation-blocked"
    assert "Blocked" in runner.log[-1]
    assert "gh issue comment 12" in runner.log[-2]


def test_unlabelled_leaf_is_refused(repo: Path) -> None:
    data = leaf(repo, "low")
    data["ready"] = False
    runner = afk.Runner(root=repo, publish=True, dry_run=True, log_dir=repo / "logs")
    with pytest.raises(RuntimeError, match="rdy-to-implement"):
        afk.deliver(argparse.Namespace(base="origin/main"), runner, data, ("o", 1, "o/r"))


@pytest.mark.parametrize(
    ("text", "verdict"),
    [
        ("All done.\nVERDICT: implementation-complete", "implementation-complete"),
        ("Result: `implementation-blocked` because ...", None),
        ("Mentions implementation-complete and implementation-blocked", None),
    ],
)
def test_parse_verdict(text: str, verdict: str | None) -> None:
    assert afk.parse_verdict(text, afk.CHAPTERS["ch05"]) == verdict


def test_pr_title() -> None:
    data = {"title": "[backend] Reject duplicate identifiers", "type": "security", "scope": "backend"}
    assert afk.pr_title(data) == "fix(backend): reject duplicate identifiers"


@pytest.mark.parametrize(
    ("command", "decision"),
    [
        ("gh pr edit 5 --add-label auto-merge", "deny"),
        ("gh api repos/o/r/issues/5/labels -f labels[]=auto-merge", "deny"),
        ("uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py approve docs/x.md --apply", "ask"),
        ("uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py accept --pr 5 --apply", "ask"),
        (
            "uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py"
            " accept-limitations --issue 5 --apply",
            "ask",
        ),
        ("uv run python .claude/skills/sw-factory/skills/shared/scripts/afk_delivery.py --issue 5 --publish", "ask"),
        ("uv run python .claude/skills/sw-factory/skills/shared/scripts/flow.py next", None),
    ],
)
def test_guard_covers_flow_commands(command: str, decision: str | None) -> None:
    result = guard.evaluate(command)
    assert (result[0] if result else None) == decision


status = load("status", SCRIPTS)


def test_open_questions_only_unresolved(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        "docs/product/requirements/draft/PRD-001-x.md",
        "id: PRD-001\nstatus: draft",
        "## Open questions\n\n- OQ1. Which users need export?\n- OQ2. Resolved: CSV only.\n- OQ3. Retention [OPEN]\n",
    )
    assert status.open_questions(path) == ["OQ1. Which users need export?", "OQ3. Retention [OPEN]"]


def test_status_lists_gate_question_and_board(repo: Path) -> None:
    approve(repo, prd(repo))
    spec, _ = add_definition(repo)
    spec.write_text(spec.read_text() + "\n## Open questions\n\n- OQ1. Keep files for how long?\n", encoding="utf-8")
    report = status.Report()
    status.product_status(repo, report)
    titles = [item.title for item in report.needs_you]
    assert "Question in SPEC-009" in titles
    assert any("definition approval" in title for title in titles)

    add_plan(repo)
    url = "https://github.com/owner/repo/issues/"
    issues = {
        11: {"state": "OPEN", "title": "[utils] A", "url": url + "11", "labels": [{"name": "rdy-to-implement"}]},
        12: {"state": "OPEN", "title": "[utils] B", "url": url + "12", "labels": [{"name": "rdy-to-implement"}]},
        13: {"state": "OPEN", "title": "[utils] C", "url": url + "13", "labels": []},
    }
    state = status.GitHubState(
        issues=issues,
        statuses={url + "11": "Human acceptance", url + "12": "Implementation"},
        pulls={11: {"number": 40, "url": "https://github.com/owner/repo/pull/40", "labels": []}},
        failed_runs=[],
    )
    report = status.Report()
    status.delivery_status(repo, report, state)
    assert report.needs_you[0].command == "/accept 40"
    assert [item.title for item in report.working] == ["#12 [utils] B"]
    assert [row["issue"] for row in report.board] == ["#11", "#12", "#13"]
    text = status.render(report, "now")
    assert text.index("Needs you") < text.index("Agents working") < text.index("Board")


def write_config(root: Path, text: str) -> None:
    (root / ".github").mkdir(exist_ok=True)
    (root / ".github" / "elims-project.yml").write_text(text, encoding="utf-8")


def test_project_config_from_yaml(tmp_path: Path) -> None:
    write_config(
        tmp_path,
        "schema-version: 1\n\n# comment\nrepository: Owner/app\nproject:\n  owner: Owner  # user\n  number: 7\n"
        "  views:\n    - name: All\n      number: 99\n",
    )
    config = flow.read_project_config(tmp_path)
    assert (config.repository, config.owner, config.number) == ("Owner/app", "Owner", 7)
    assert flow.project_config(tmp_path) == ("Owner", 7, "Owner/app")
    assert config.enabled_for("owner/APP")
    assert not config.enabled_for("fork/app")
    assert not config.enabled_for(None)


@pytest.mark.parametrize(
    "text",
    ["project:\n  owner: O\n  number: 7\n", "repository: O/a\nproject:\n  number: 7\n", "repository: O/a\n"],
)
def test_project_config_requires_every_key(tmp_path: Path, text: str) -> None:
    write_config(tmp_path, text)
    with pytest.raises(flow.FlowError, match="needs"):
        flow.read_project_config(tmp_path)


def test_config_command_writes_github_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_config(tmp_path, "repository: O/a\nproject:\n  owner: O\n  number: 3\n")
    output = tmp_path / "out.txt"
    monkeypatch.setenv("GITHUB_REPOSITORY", "O/a")
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    assert flow.main(["--root", str(tmp_path), "config", "--github-output"]) == 0
    assert '"enabled": true' in capsys.readouterr().out
    assert output.read_text().splitlines() == ["repository=O/a", "owner=O", "project=3", "enabled=true"]


def test_plan_risk_is_a_floor(repo):
    data = leaf(repo, "low")
    path = repo / data["plan"]
    with path.open("a") as out:
        out.write("\n### ISSUE-003: Write events\n- **Risk:** `critical`\n")
    issue = {
        "title": "[utils] Write events",
        "url": "u",
        "state": "OPEN",
        "labels": [{"name": "risk:low"}, {"name": "type:feature"}, {"name": "workflow:standard"}],
    }
    assert flow.resolve_leaf(repo, 12, issue)["risk"] == "critical"


def test_merge_rechecks_policy_and_head(repo, monkeypatch):
    leaf(repo, "low", "leaf")
    head = "a" * 40
    pull = {
        "head": {"ref": "feat/12-test", "sha": head, "repo": {"full_name": "owner/repo"}},
        "base": {"ref": "main"},
        "state": "open",
        "draft": False,
        "changed_files": 1,
    }
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setattr(flow, "project_config", lambda *_: ("owner", 1, "owner/repo"))
    monkeypatch.setattr(
        flow,
        "resolve_leaf",
        lambda *_: dict(
            issue=12,
            delivery_mode="leaf",
            workflow_profile="standard",
            risk="low",
            change_factors=["internal-reversible"],
        ),
    )
    files = [{"filename": "backend/app/x.py"}]
    monkeypatch.setattr(flow, "github_gate_data", lambda path: files if path.endswith("/files") else pull)
    monkeypatch.setattr(flow, "check_assessments", lambda *_: None)
    monkeypatch.setattr(flow, "issue_comments", lambda *_: [])
    flow.merge_check(repo, 7, 12, head)
    files[0]["previous_filename"] = "backend/alembic/version.py"
    with pytest.raises(flow.FlowError, match="acceptance"):
        flow.merge_check(repo, 7, 12, head)
    with pytest.raises(flow.FlowError, match="head"):
        flow.merge_check(repo, 7, 12, "b" * 40)
    monkeypatch.setenv("ELIMS_GATE_OWNERS", "owner")
    receipt = dict(
        executor="owner",
        executed_at="2026-01-01",
        environment="local",
        evidence="report",
        source="human-supplied",
        outcome="human-accepted",
        policy_version=flow.POLICY_VERSION,
        issue=12,
        candidate_commit=head,
        scenarios=[{"result": "pass"}],
    )
    author = {"login": "outsider", "type": "User"}
    monkeypatch.setattr(
        flow, "issue_comments", lambda *_: [{"user": author, "body": "<!-- elims-acceptance -->" + json.dumps(receipt)}]
    )
    monkeypatch.setitem(
        flow.valid_human_acceptance.__globals__, "authenticated_gate", lambda *a, **kw: {"owner": "owner"}
    )
    monkeypatch.setattr(flow, "authenticated_gate", lambda *a, **kw: {"owner": "owner"})
    with pytest.raises(flow.FlowError, match="acceptance"):
        flow.merge_check(repo, 7, 12, head)
    author["login"] = "owner"
    flow.merge_check(repo, 7, 12, head)
    receipt["candidate_commit"] = "b" * 40
    with pytest.raises(flow.FlowError, match="acceptance"):
        flow.merge_check(repo, 7, 12, head)
    files.clear()
    with pytest.raises(flow.FlowError, match="diff"):
        flow.merge_check(repo, 7, 12, head)


def test_feature_needs_a_merged_leaf(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setattr(flow, "gh_json", lambda *_: [[]])
    monkeypatch.setattr(flow, "github_gate_data", lambda *_: [])
    with pytest.raises(flow.FlowError, match="merged"):
        flow.verify_merged_leaves("integration/10-feature", [12], "a" * 40)


def test_learning_files_are_data_only_for_their_leaf(tmp_path, monkeypatch):
    path = afk.learn.observation_path(12)
    target = tmp_path / path
    item = afk.learn.Observation("missing-check", "Check input", "required", "ch05")

    def git(*args):
        return flow.git(tmp_path, *args)

    git("init", "-q")
    git("config", "user.email", "test@example.org")
    git("config", "user.name", "Tester")
    git("commit", "--allow-empty", "-m", "base")
    afk.learn.record(target, [item])
    git("add", ".")
    git("commit", "-m", "observation")
    paths = [path, ".claude/settings.json"]
    assert afk.learn.candidate_paths(tmp_path, paths, [12], "HEAD^") == paths[1:]
    assert afk.learn.candidate_paths(tmp_path, paths, [13], "HEAD^") == paths
    assert afk.learn.candidate_paths(tmp_path, paths, [12], "HEAD") == paths
    entry = {"path": path, "sha": "abc", "mode": "100644"}
    blob = {"type": "file", "sha": "abc", "encoding": "base64", "content": flow.base64.b64encode(target.read_bytes())}
    monkeypatch.setattr(
        flow, "github_gate_data", lambda url: {"tree": [entry], "truncated": False} if url.startswith("git/") else blob
    )
    files = [{"filename": path, "status": "added", "sha": "abc"}]
    assert flow.policy_paths(files, [12], "head") == []
    assert flow.policy_paths(files, [13], "head") == [path]
    entry["mode"] = "120000"
    assert flow.policy_paths(files, [12], "head") == [path]
    entry["mode"] = "100644"
    blob["content"] = flow.base64.b64encode(b'{"unexpected":true}\n')
    assert flow.policy_paths(files, [12], "head") == [path]
    target.write_bytes(b'{"unexpected":true}\n')
    git("commit", "-am", "invalid")
    assert afk.learn.candidate_paths(tmp_path, paths, [12], "HEAD~2") == paths


@pytest.mark.parametrize("flag", ["--a", "--ap", "--app", "--appl"])
def test_accept_rejects_abbreviated_apply(flag, capsys, monkeypatch):
    def stop_dispatch(*args, **kwargs):
        pytest.fail("abbreviated flag reached dispatch")

    monkeypatch.setattr(flow, "accept", stop_dispatch)
    with pytest.raises(SystemExit) as error:
        flow.main(["accept", "--pr", "42", flag])
    assert error.value.code == 2
    assert f"unrecognized arguments: {flag}" in capsys.readouterr().err


@pytest.mark.parametrize("path", [".github/workflows/build.yml", "scripts/**", "backend/pytest.ini"])
def test_protected_leaf_requires_owner_even_without_strict_gates(repo, monkeypatch, path):
    monkeypatch.delenv("ELIMS_AUTHENTICATED_GATES", raising=False)
    approve(repo, prd(repo))
    approve(repo, *add_definition(repo))
    plan = add_plan(repo, status="proposed", published="pending")
    plan.write_text(
        plan.read_text() + "\n## Parallel ownership\n| Leaf | Paths |\n| --- | --- |\n"
        f"| ISSUE-002 | src/a.py, `{path}` |\n| ISSUE-003 | src/b.py |\n"
        "### ISSUE-002: Update tooling\n- **Change factors:** infrastructure\n"
    )
    assert flow.protected_leaves(plan.read_text()) == {"ISSUE-002"}
    assert flow.next_step(repo).gate == "owner plan approval"
    with pytest.raises(flow.FlowError, match="authenticated owner"):
        flow.plan_policy_approval(plan, repo, "2026-12-02")
    with pytest.raises(flow.FlowError, match="--gate-pr"):
        flow.plan_approval([plan], repo, "Owner", "2026-12-02")
    assert flow.plan_approval([plan], repo, "Owner", "2026-12-02", gate_pr=42)[0].fields["gate_pr"] == "42"


@pytest.mark.parametrize("feature", [False, True])
def test_accept_reads_assessments_at_pr_head(tmp_path, monkeypatch, feature):
    import base64
    from types import SimpleNamespace

    head = "a" * 40
    branch = "integration/10-demo" if feature else "feat/11-demo"
    pr = {"headRefName": branch, "headRefOid": head, "state": "OPEN"}
    graph = SimpleNamespace(numbers={"parent": 10, "first": 11, "second": 12}, tracking={"parent"})
    monkeypatch.setattr(flow, "project_config", lambda _: ("owner", 1, "owner/repo"))
    monkeypatch.setattr(flow, "plan_by_tracking", lambda *_: graph)
    monkeypatch.setattr(flow, "recorded_acceptance", lambda *a, **kw: tmp_path / "acceptance.json")
    directory = tmp_path / "docs/product/traceability"
    directory.mkdir(parents=True)
    files = {}
    for issue in (11, 12):
        for chapter in ("ch06", "ch07"):
            name = f"ISSUE-{issue}-{chapter}-assessment.json"
            files[name] = {"action": "pass", "confidence": "high"}
            (directory / name).write_text(json.dumps(files[name]))
    target = "ISSUE-12-ch07-assessment.json" if feature else "ISSUE-11-ch07-assessment.json"
    files[target]["action"] = "block"
    seen = []

    def github(*args):
        if args[0] == "pr":
            return pr
        if args[0] == "issue":
            return {"url": "https://example.org/11"}
        assert args[:3] == ("api", "--hostname", "github.com")
        assert args[3].startswith("repos/owner/repo/contents/docs/product/traceability/")
        assert args[3].endswith("?ref=" + head)
        name = args[3].split("?")[0].split("/")[-1]
        seen.append(name)
        content = base64.b64encode(json.dumps(files[name]).encode()).decode()
        return {"type": "file", "encoding": "base64", "content": content}

    monkeypatch.setattr(flow, "gh_json", github)
    monkeypatch.setattr(flow.subprocess, "run", lambda *a, **kw: pytest.fail("unexpected mutation"))
    with pytest.raises(flow.FlowError, match="Chapter 7"):
        flow.accept(tmp_path, 7, True)
    assert len(seen) == (4 if feature else 2)
    files[target]["action"] = "pass"
    (directory / target).write_text("invalid local assessment")
    assert flow.accept(tmp_path, 7, False)[-1].startswith("planned:")
    monkeypatch.setattr(
        flow,
        "gh_json",
        lambda *args: {"state": "OPEN", "headRefOid": "b" * 40} if args[-1] == "headRefOid,state" else github(*args),
    )
    with pytest.raises(flow.FlowError, match="changed during acceptance"):
        flow.accept(tmp_path, 7, True)
