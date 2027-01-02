"""Post-session checks on real Git trees and trusted scope inputs."""

import subprocess
import sys
import time
from functools import partial
from pathlib import Path

import pytest

SHARED = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SHARED), str(SHARED / "scripts")]
from review_anchor import session_changes  # noqa: E402
from runner_gates import scope_violations as evaluate_scope  # noqa: E402
from workflow_policy import PROTECTED_FILES, PROTECTED_ROOTS  # noqa: E402

scope_violations = partial(evaluate_scope, protected_files=PROTECTED_FILES, protected_roots=PROTECTED_ROOTS)


@pytest.mark.parametrize(
    "path", [".claude/hooks/guard_gated_mutations.py", ".claude/new", ".github/workflows/x.yml", "scripts/check_ci.py"]
)
def test_protected_requires_both(path):
    for declared, approved in [(False, True), (True, False), (False, False)]:
        assert scope_violations("implementer", [path], [path], declared, approved) == [path]
    assert not scope_violations("implementer", [path], [path], True, True)
    assert scope_violations("implementer", [path], [], True, True) == [path]


@pytest.mark.parametrize(
    ("role", "allowed", "denied"),
    [
        ("analyst", "docs/product/a", "docs/other"),
        ("implementer", "tests/test_a.py", "src/other"),
        ("electronics", "hardware/a", "hardware2/a"),
        ("documentation", "pkg/README.md", "src/a"),
        ("verification", "receipt.json", "other.json"),
        ("security", "receipt.json", "other.json"),
        ("validation", "receipt.json", "other.json"),
    ],
)
def test_profiles(role, allowed, denied):
    assert scope_violations(role, [allowed, denied], [], False, False, "receipt.json") == [denied]


def test_review_invalid_even_for_excluded_evidence(tmp_path):
    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)  # noqa: S603, S607

    git("init")
    (tmp_path / "old").write_text("old")
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "base")
    git("mv", "old", "new")
    evidence = tmp_path / "docs/product/traceability"
    evidence.mkdir(parents=True)
    (evidence / "a").write_text("new")
    for i in range(100):
        (tmp_path / f"file {i}").write_text("example")
    start = time.monotonic()
    paths = session_changes(tmp_path, "HEAD")
    assert len(paths) == 103
    assert {"old", "new", "docs/product/traceability/a"} <= set(paths)
    assert scope_violations("reviewer", paths, paths, True, True) == paths
    assert time.monotonic() - start < 120


@pytest.mark.parametrize(("declared", "pr", "granted"), [(True, 0, False), (False, 42, False), (True, 42, True)])
def test_plan_grant_is_independent_of_issue(tmp_path, declared, pr, granted):
    from types import SimpleNamespace

    import afk_delivery as delivery
    from workflow_policy import human_acceptance_required

    flow = delivery.load_flow()
    plan = tmp_path / "plan.md"
    factor = "infrastructure" if declared else "security"
    plan.write_text(
        "## Parallel ownership\n| Leaf | Paths |\n| --- | --- |\n| ISSUE-1 | .claude/a |\n"
        f"### ISSUE-1: Title\n- **Change factors:** {factor}\n### ISSUE-2: B\n- **Change factors:** infrastructure\n"
    )
    flow.load = lambda _: SimpleNamespace(status="approved", gate_record=lambda: SimpleNamespace(pull_request=pr))
    leaf = {"local_id": "ISSUE-1", "plan": "plan.md", "change_factors": [] if declared else ["infrastructure"]}
    delivery.bind_scope(flow, tmp_path, leaf)
    assert leaf["ownership"] == [".claude/a"]
    assert leaf["approved_infrastructure"] is granted
    if not granted:
        with pytest.raises(ValueError, match=r"infrastructure change factor|owner review"):
            delivery.preflight_scope(flow, tmp_path, leaf)
    else:
        delivery.preflight_scope(flow, tmp_path, leaf)
    if granted:
        assert human_acceptance_required({"risk:low"}, "trivial", leaf["change_factors"])


def test_manifest_and_verdict(monkeypatch):
    from types import SimpleNamespace

    import afk_delivery as delivery

    events = []
    runner = SimpleNamespace(root=None, manifest=SimpleNamespace(append=lambda kind, data: events.append((kind, data))))
    paths = [".claude/hooks/guard_gated_mutations.py", "outside"]
    monkeypatch.setattr(delivery, "session_changes", lambda *_: paths)
    leaf = {"issue": 7, "change_factors": ["infrastructure"], "ownership": [paths[0]]}
    result = delivery.check_session(runner, leaf, "ch05", "base")
    assert result.startswith("write-scope-blocked") and all(p in result for p in paths)
    assert delivery.check_session(runner, leaf, "ch08", "base").startswith("review-invalid")
    event = events[0][1]
    assert event["reference"] == "base" and event["changed_paths"] == 2 and event["interval"]
    assert 0 <= event["elapsed_seconds"] < 120


def test_coverage_is_protected():
    assert scope_violations("implementer", ["pyproject.toml"], ["pyproject.toml"], False, False)
    assert not scope_violations("implementer", ["pyproject.toml"], ["pyproject.toml"], False, False, project_only=True)


def test_migration_strengthens_delivery_and_feature(monkeypatch):
    from types import SimpleNamespace

    import afk_delivery as delivery
    from workflow_policy import delivery_chapters, feature_acceptance_required

    paths = ["backend/app/alembic/versions/new.py"]
    monkeypatch.setattr(delivery, "session_changes", lambda *_: paths)
    runner = SimpleNamespace(root=None, manifest=SimpleNamespace(append=lambda *_: None))
    leaf = {"issue": 7, "change_factors": ["documentation-only"], "workflow_profile": "trivial", "ownership": paths}
    assert delivery.check_session(runner, leaf, "ch05", "base") is None
    assert leaf["workflow_profile"] == "critical"
    assert leaf["change_factors"] == ["documentation-only", "migration"]
    assert "ch08" in delivery_chapters({"risk:low"}, leaf["workflow_profile"], leaf["change_factors"])
    assert feature_acceptance_required(
        "trivial", [], [({"risk:low"}, leaf["workflow_profile"], leaf["change_factors"])]
    )


def test_late_frontend_change_cannot_reuse_trivial_evidence(monkeypatch):
    from types import SimpleNamespace

    import afk_delivery as delivery

    monkeypatch.setattr(delivery, "session_changes", lambda *_: ["frontend/README.md"])
    runner = SimpleNamespace(root=None, manifest=SimpleNamespace(append=lambda *_: None))
    leaf = {"issue": 7, "change_factors": ["documentation-only"], "workflow_profile": "trivial"}
    assert "fresh Chapter 6" in delivery.check_session(runner, leaf, "ch07", "base")


@pytest.mark.parametrize("chapter", ["ch05", "ch06"])
def test_plan_matrix_and_conditional_security_receipt(monkeypatch, chapter):
    from types import SimpleNamespace

    import afk_delivery as delivery

    runner = SimpleNamespace(root=None, manifest=SimpleNamespace(append=lambda *_: None))
    leaf = dict(issue=42, local_id="ISSUE-207", workflow_profile="critical", change_factors=[], ownership=["docs"])
    prefix = "docs/product/traceability/"
    paths = [prefix + "ISSUE-207.md"]
    monkeypatch.setattr(delivery, "session_changes", lambda *_: paths)
    assert delivery.check_session(runner, leaf, chapter, "base") is None
    paths.append(prefix + "ISSUE-42.md")
    assert "write-scope-blocked" in delivery.check_session(runner, leaf, chapter, "base")
    paths[-1] = prefix + "ISSUE-42-security.json"
    assert (delivery.check_session(runner, leaf, chapter, "base") is None) == (chapter == "ch06")
    paths[-1] = prefix + "ISSUE-207-security.json"
    assert "write-scope-blocked" in delivery.check_session(runner, leaf, chapter, "base")
    paths[-1] = prefix + "ISSUE-42-security.json"
    leaf.update(workflow_profile="standard", change_factors=[])
    assert "write-scope-blocked" in delivery.check_session(runner, leaf, chapter, "base")


def test_component_documentation_boundaries():
    ownership = ["backend/app/config.py", "packages/db/**", "frontend/src", "packages/*"]
    allowed = ["backend/docs/config.md", "frontend/docs/ui/index.md", "packages/db/docs/query.md"]
    denied = [
        "backend/docs/config.py",
        "frontend/docs/../src/x.md",
        "packages/db2/docs/query.md",
        "packages/other/docs/page.md",
        "packages/other/docs/README.md",
        "mkdocs.yml",
        "CHANGELOG.md",
        "backend/docs2/page.md",
    ]
    assert scope_violations("documentation", allowed + denied, ownership, False, False) == sorted(denied)
    assert scope_violations("documentation", allowed, [], False, False) == sorted(allowed)
    assert scope_violations("reviewer", allowed, ownership, False, False) == sorted(allowed)


def test_duplicate_plan_rows_grant_no_component():
    import afk_delivery as delivery

    table = "## Parallel ownership\n| Issue | Resources |\n| --- | --- |\n"
    row = "| ISSUE-207 | `backend/app/config.py` |\n"
    flow = delivery.load_flow()
    assert delivery.plan_ownership(flow, table + row, "ISSUE-207") == ["backend/app/config.py"]
    assert delivery.plan_ownership(flow, table + row + row, "ISSUE-207") == []


def test_documentation_cannot_rewrite_gates_or_foreign_evidence():
    prefix = "docs/product/traceability/"
    own = prefix + "ISSUE-42-ch07.json"
    forbidden = [
        prefix + "ISSUE-42-ch06.json",
        prefix + "ISSUE-43-ch07.json",
        prefix + "ISSUE-42.md",
        prefix + "ISSUE-42-security.json",
        "docs/product/issues/approved/plan.md",
        "docs/product/requirements/approved/prd.md",
        "docs/specifications/approved/spec.md",
        "docs/decisions/accepted/adr.md",
        "docs/decisions/assessments/assessment.md",
        "docs/product/changes/CHANGE-003/brief.md",
    ]
    assert scope_violations(
        "documentation", [own, "docs/operations/guide.md", *forbidden], ["docs"], True, True, own
    ) == sorted(forbidden)


@pytest.mark.parametrize(
    "path",
    [
        "frontend/tsconfig.app.json",
        "frontend/tsconfig.json",
        "frontend/biome.json",
        "frontend/playwright.config.ts",
        "frontend/vite.config.ts",
        "mkdocs.yml",
        ".yamllint.yml",
        ".markdownlint-cli2.jsonc",
        "docs/hooks.py",
    ],
)
def test_checker_policy_agrees_across_layers(tmp_path, path):
    from hooks import protect_config
    from workflow_policy import derived_factors

    target = tmp_path / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("original")
    assert protect_config.violation(target, "Write", {"content": "changed"})
    assert "infrastructure" in derived_factors([path])
    assert scope_violations("implementer", [path], [path], True, False) == [path]
    assert not scope_violations("implementer", [path], [path], True, True)


def test_plan_publication_record_is_runner_only():
    path = "docs/product/issues/approved/ISSUE-PLAN-004.publication.json"
    for profile in ("analyst", "implementer", "documentation"):
        assert scope_violations(profile, [path], ["docs"], True, True) == [path]


def test_acceptance_plan_is_specific_to_the_chapter_and_issue():
    plan = "docs/product/traceability/ISSUE-7-e2e-plan.md"
    other = [plan.replace("7", "8"), plan.replace("e2e-plan.md", "acceptance.json"), "sample.py"]
    assert scope_violations("reviewer", [plan, *other], [], False, False, issue=7, chapter="ch08") == sorted(other)
    assert scope_violations("reviewer", [plan], [], False, False, issue=7) == [plan]
