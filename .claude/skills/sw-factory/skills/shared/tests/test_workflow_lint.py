"""OC-1, OC-2 and AC-3. Inspect workflow definitions without executing them."""

import hashlib
import json
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[6] / ".github/workflows"
BASE = "${{ github.event.pull_request.base.sha }}"
AUTOMATION_NAME = "ELIMS_AUTOMATION_TOKEN"
TRUSTED = {
    "elims-merge": "merge",
    "elims-status": "update",
    "elims-label-waves": "label",
    "elims-learn": "learn",
    "elims-report": "report",
    "elims-main-guard": "guard",
}
# Shell text cannot be proven safe by substring checks. Review changed jobs
# against the trusted base before accepting a new digest, including env and actions.
REVIEWED = {
    "elims-label-waves": "d5508aa9338ce1ba07b1b2312061bf7f569afd2792719cd456e9ec11cc7393f5",
    "elims-learn": "a40d65940ad6eec8959b57ee4f11fe0844d0499aff411d8f09f7bb1f474c3596",
    "elims-main-guard": "2b53f27631c041570a5958227bb4715b83c3b611dafdef65a530ce73c54be9de",
    "elims-merge": "9b0b3d6b3748edfabcda5945b155545998883b6688c1c92be18e236d3fdd9353",
    "elims-report": "09f91a5d2276a38c7f2a543996c734de79a908ae8830bdaf284d3d2dfd89b71b",
    "elims-status": "fdf1b57d291f91de47e61fac80bd5993db9f741f0572702a30abdae6689b3fc8",
}
# Temporary mixed jobs only. Never exempt their cache settings or a new job.
PENDING = {
    ("elims-feature", "finish"): "ISSUE-305 must isolate the feature session",
    ("elims-planning", "plan"): "ISSUE-305 must isolate the planning session",
}


DELIVERY = {
    "publish_ch05": "e8d53231d185ba315eda196f4e817cfe6a769988f34c5c66fd7d5bf22c39ece8",
    "publish_ch06": "8c76e887e99aaf973083d9ad0f7017cef819a8e5991713baa920a6cbb1b18457",
    "publish_ch07": "a51b2bcd2d4700d26700f28569b739b306de4fead70d813c9eb47c20a45ff2a2",
    "publish_ch08": "849553d3a37bfa1d97e514c26c0da24d733d34613ad272488cbf06066ad68ab5",
}


def lint(name: str, job_id: str, job: dict) -> set[str]:
    errors = set()
    steps = job["steps"]
    checkouts = []
    setup = False
    publication = name == "elims-delivery" and job_id in DELIVERY
    pending = (name, job_id) in PENDING
    for step in steps:
        action = step.get("uses", "").partition("@")[0].lower()
        inputs = step.get("with", {})
        if action == "actions/checkout":
            checkouts.append(step)
            if not pending:
                expected = BASE if name == "elims-merge" else "main"
                if publication:
                    expected = "${{ github.sha }}"
                if inputs.get("ref") != expected or "repository" in inputs or "path" in inputs:
                    errors.add("untrusted checkout")
        if action == "astral-sh/setup-uv":
            setup = True
            if inputs.get("enable-cache") is not False:
                errors.add("uv cache")
        if action == "actions/setup-node" and inputs.get("package-manager-cache") is not False:
            errors.add("node cache")
        if "cache" in action or inputs.get("cache"):
            errors.add("cache action")
        if pending:
            continue
        if publication and step.get("uses") == "actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333":
            if inputs.get("path") != "${{ runner.temp }}/handoff":
                errors.add("artifact in trusted checkout")
            continue
        if action and action not in {"actions/checkout", "astral-sh/setup-uv"}:
            errors.add("unreviewed action")
        script = step.get("run", "")
        if "working-directory" in step or "git checkout" in script or "git reset" in script:
            errors.add("working tree replacement")
        if "git switch" in script and not (name == "elims-learn" and 'git switch -C "$branch"' in script):
            errors.add("working tree replacement")
        if "git revert" in script:
            errors.add("in-place revert")
        if "uv run" in script and not checkouts:
            errors.add("execution before checkout")
        if "candidate/" in script or "github.event.pull_request.head.sha" in script:
            errors.add("candidate execution")
    if len(checkouts) != 1:
        errors.add("checkout count")
    if not setup:
        errors.add("missing setup-uv")
    return errors


def read(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / f"{name}.yml").read_text(encoding="utf-8"))


def test_inventory() -> None:
    found = set()
    for path in sorted(WORKFLOWS.glob("*.y*ml")):
        workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert AUTOMATION_NAME not in str(workflow.get("env", {})), path
        for key, job in workflow["jobs"].items():
            if AUTOMATION_NAME in str(job):
                found.add((path.stem, key))
    assert found == set(TRUSTED.items()) | set(PENDING) | {("elims-delivery", key) for key in DELIVERY}


@pytest.mark.parametrize(("name", "key"), [*TRUSTED.items(), *PENDING])
def test_credential_job(name: str, key: str) -> None:
    job = read(name)["jobs"][key]
    assert not lint(name, key, job)
    if name in REVIEWED:
        assert hashlib.sha256(json.dumps(job, sort_keys=True).encode()).hexdigest() == REVIEWED[name]


@pytest.mark.parametrize(("name", "script"), [("elims-merge", "flow.py"), ("elims-status", "status.py")])
def test_script_origin(name: str, script: str) -> None:
    job = read(name)["jobs"][TRUSTED[name]]
    calls = [step["run"] for step in job["steps"] if script in step.get("run", "")]
    assert len(calls) == 1
    assert f"python .claude/skills/sw-factory/skills/shared/scripts/{script}" in calls[0]
    assert not lint(name, TRUSTED[name], job)


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        ({"uses": "actions/cache/save@v4"}, "cache action"),
        ({"uses": "actions/cache/restore@v4"}, "cache action"),
        ({"uses": "actions/setup-node@v7"}, "node cache"),
        ({"uses": "astral-sh/setup-uv@v10"}, "uv cache"),
        ({"uses": "astral-sh/setup-uv@v10", "with": {"enable-cache": True}}, "uv cache"),
        ({"uses": "actions/checkout@v7"}, "checkout count"),
        ({"uses": "actions/download-artifact@v4"}, "unreviewed action"),
        ({"run": "git switch other"}, "working tree replacement"),
        ({"run": "git revert HEAD"}, "in-place revert"),
        ({"run": "python candidate/flow.py"}, "candidate execution"),
    ],
)
def test_reject_unsafe_steps(bad: dict, reason: str) -> None:
    steps = [
        {"uses": "actions/checkout@v7", "with": {"ref": BASE}},
        {"uses": "astral-sh/setup-uv@v10", "with": {"enable-cache": False}},
    ]
    assert not lint("elims-merge", "merge", {"steps": steps})
    assert reason in lint("elims-merge", "merge", {"steps": [*steps, bad]})


@pytest.mark.parametrize("ref", [None, "main", "${{ github.sha }}", "${{ github.event.pull_request.head.sha }}"])
def test_reject_wrong_merge_ref(ref: str | None) -> None:
    job = read("elims-merge")["jobs"]["merge"]
    job["steps"][0]["with"] = {"ref": ref}
    assert "untrusted checkout" in lint("elims-merge", "merge", job)


def test_pending_does_not_exempt_new_job() -> None:
    job = {"steps": [{"uses": "actions/checkout@v7"}, {"uses": "actions/cache@v4"}]}
    assert "cache action" in lint("elims-feature", "finish", job)
    assert "untrusted checkout" in lint("elims-feature", "trusted", job)


def test_checkout_must_precede_execution() -> None:
    job = read("elims-status")["jobs"]["update"]
    job["steps"].insert(0, {"run": "uv run python status.py"})
    assert "execution before checkout" in lint("elims-status", "update", job)


def test_main_guard_keeps_the_original_tree() -> None:
    job = read("elims-main-guard")["jobs"]["guard"]
    shell = "\n".join(step.get("run", "") for step in job["steps"])
    assert 'git worktree add -b "$revert" "$worktree" HEAD' in shell
    assert shell.count('git -C "$worktree" revert') == 2
    assert "project=(.claude/" in shell


@pytest.mark.parametrize("key", DELIVERY)
def test_trusted_delivery_job(key: str) -> None:
    job = read("elims-delivery")["jobs"][key]
    assert not lint("elims-delivery", key, job)
    assert hashlib.sha256(json.dumps(job, sort_keys=True).encode()).hexdigest() == DELIVERY[key]


def test_sessions_cannot_enable_package_cache() -> None:
    job = read("elims-delivery")["jobs"]["session_ch05"]
    node = next(s for s in job["steps"] if s.get("uses", "").startswith("actions/setup-node@"))
    node["with"]["package-manager-cache"] = True
    assert "node cache" in lint("elims-delivery", "session_ch05", job)
