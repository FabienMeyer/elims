"""OC-1, OC-2 and AC-3. Inspect workflow definitions without executing them."""

import hashlib
import json
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[6] / ".github/workflows"
BASE = "${{ github.event.pull_request.base.ref == 'main' && github.event.pull_request.base.sha || 'refs/heads/main' }}"
CREDENTIALS = ("ELIMS_AUTOMATION_TOKEN", "ELIMS_APP_PRIVATE_KEY", "ELIMS_BOT_TOKEN")
MAINTENANCE = {"elims-learn", "elims-report", "elims-status", "elims-main-guard"}
TRUSTED = {
    "elims-planning": "publish",
    "elims-feature": "publish",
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
    "elims-planning": "ce938a0be2bdcfb182824eee389690a0f8a300982664f21d524e21cda8bc9492",
    "elims-feature": "9ffc7ebf8b14b21623ad7fe75be6538952b7f815b5579032ade492119b704c8d",
    "elims-label-waves": "3eb649695d3d038b312d0a2a39345d9c07cec6b7def6fd454466efcb440be24d",
    "elims-learn": "a13f2d2a496d7eba5086fb655763bbd67fd010e28dee3f210cfa88753fd3c0a5",
    "elims-main-guard": "c1eea9e2ae5f56500100afd89264b8bd405214a98aa04f510164dd83a55efeae",
    "elims-merge": "d9358b1e0aedea405cd9e878a8b2dd8c6617715de89ef83437994c7790f26ee5",
    "elims-report": "78241d9c423304f6c8ed7841b7e522b1f061b87ffe4f222841095d216b8fe806",
    "elims-status": "fca78b80eeb57d1c821247e2b6abec9ce866bba77ebccb625b2cdb1902efc094",
}
DELIVERY = {
    "publish_ch05": "306f5d29502637b70514b9458a6423c32f6a593651447c3ad861aa25f867e6b1",
    "publish_ch06": "c3d46a01f0f91708359e263789652a4e8e4b03340c3065943a6603abfe890233",
    "publish_ch07": "725190b385acd00b9f921799ba6969832ba1a45a5a4e406fdfaf1282b01f4505",
    "publish_ch08": "37edb7e53499566abd2ae891317c45779f8c551b43d08e7c54110a7e50176b25",
}


def lint(name: str, job_id: str, job: dict) -> set[str]:
    errors = set()
    steps = job.get("steps", [])
    checkouts = []
    setup = False
    publication = name == "elims-delivery" and job_id in DELIVERY
    publication |= name in {"elims-planning", "elims-feature"} and job_id == "publish"
    for step in steps:
        action = step.get("uses", "").partition("@")[0].lower()
        inputs = step.get("with", {})
        if action == "actions/checkout":
            checkouts.append(step)
            expected = BASE if name == "elims-merge" else "main"
            if name in MAINTENANCE:
                expected = "refs/heads/main"
                if inputs.get("persist-credentials") is not False or "token" in inputs:
                    errors.add("persistent checkout credential")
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
        if publication and step.get("uses") == "actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333":
            if inputs.get("path") != "${{ runner.temp }}/handoff":
                errors.add("artifact in trusted checkout")
            continue
        if (
            name in {*TRUSTED, "elims-delivery"}
            and step.get("uses") == "actions/create-github-app-token@fee1f7d63c2ff003460e3d139729b119787bc349"
        ):
            if not checkouts or "permission-workflows" in inputs or "owner" in inputs or "repositories" in inputs:
                errors.add("unsafe installation token")
            continue
        if action and action not in {"actions/checkout", "astral-sh/setup-uv"}:
            errors.add("unreviewed action")
        script = step.get("run", "")
        if "@anthropic-ai/claude-code" in str(step):
            errors.add("uncontrolled Claude install")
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


PREFLIGHT = {
    "elims-delivery": "7b6919040ac30ec875a4560ff68c619359beeeaa6c2c1ffa1c96ffb662c7e7e0",
    "elims-planning": "feacdfeb7a1eb4f5850e00d260c0b22496db64d24cfabd83f837886b89d249a7",
    "elims-feature": "22e7c696fe05a186b33dd4f59ad2b2e52dcff8da2f0071a35872f60bd95e92ed",
}


def test_inventory() -> None:
    found = set()
    for path in sorted(WORKFLOWS.glob("*.y*ml")):
        workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert all(name not in str(workflow.get("env", {})) for name in CREDENTIALS), path
        for key, job in workflow["jobs"].items():
            assert "uncontrolled Claude install" not in lint(path.stem, key, job)
            if any(name in str(job) for name in CREDENTIALS):
                found.add((path.stem, key))
    assert found == {(name, "authorize") for name in PREFLIGHT} | set(TRUSTED.items()) | {
        ("elims-delivery", key) for key in DELIVERY
    }


@pytest.mark.parametrize(("name", "key"), list(TRUSTED.items()))
def test_credential_job(name: str, key: str) -> None:
    job = read(name)["jobs"][key]
    assert not lint(name, key, job)
    if name in REVIEWED:
        assert hashlib.sha256(json.dumps(job, sort_keys=True).encode()).hexdigest() == REVIEWED[name]


@pytest.mark.parametrize(("name", "script"), [("elims-merge", "flow.py"), ("elims-status", "status.py")])
def test_script_origin(name: str, script: str) -> None:
    job = read(name)["jobs"][TRUSTED[name]]
    calls = [step["run"] for step in job["steps"] if script in step.get("run", "")]
    assert len(calls) == (2 if name == "elims-merge" else 1)
    assert all(f"python .claude/skills/sw-factory/skills/shared/scripts/{script}" in call for call in calls)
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


@pytest.mark.parametrize(
    "ref",
    [
        None,
        "${{ github.event.pull_request.base.sha }}",
        "${{ github.sha }}",
        "${{ github.event.pull_request.head.sha }}",
    ],
)
def test_reject_wrong_merge_ref(ref: str | None) -> None:
    job = read("elims-merge")["jobs"]["merge"]
    job["steps"][0]["with"] = {"ref": ref}
    assert "untrusted checkout" in lint("elims-merge", "merge", job)


def test_new_job_is_not_exempt() -> None:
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


@pytest.mark.parametrize("name", ["elims-planning", "elims-feature", "elims-delivery"])
def test_session_client_policy(name):
    jobs = read(name)["jobs"]
    sessions = [job for key, job in jobs.items() if key.startswith("session")]
    assert sessions
    for job in sessions:
        assert "claude_runtime.py install" in str(job)
        assert "CLAUDE_CODE_VERSION" not in str(job)
        job["steps"].append({"run": "npm install -g @anthropic-ai/claude-code@latest"})
        assert "uncontrolled Claude install" in lint(name, "session", job)


@pytest.mark.parametrize("name", PREFLIGHT)
def test_preflight_before_paid_session(name: str) -> None:
    jobs = read(name)["jobs"]
    job = jobs["authorize"]
    assert hashlib.sha256(json.dumps(job, sort_keys=True).encode()).hexdigest() == PREFLIGHT[name]
    assert "refs/heads/main" in job["if"]
    assert "automation_identity.py" in job["steps"][-1]["run"]
    for key, session in jobs.items():
        if key.startswith("session"):
            assert "authorize" in session["needs"]
            assert "always()" not in session.get("if", "")


def test_gate_consumers_inherit_trusted_variables():
    consumers = set()
    for path in WORKFLOWS.glob("elims-*.yml"):
        workflow = read(path.stem)
        for job_id, job in workflow["jobs"].items():
            for step in job.get("steps", []):
                script = step.get("run", "")
                if not any(
                    name in script
                    for name in ("afk_planning.py", "afk_delivery.py", "afk_feature.py", "flow.py", "status.py")
                ):
                    continue
                if path.stem == "elims-config" and "flow.py config" in script:
                    continue
                consumers.add(path.stem)
                env = {**workflow.get("env", {}), **job.get("env", {}), **step.get("env", {})}
                for key in ("ELIMS_AUTHENTICATED_GATES", "ELIMS_GATE_OWNERS", "ELIMS_AUTOMATION_LOGIN"):
                    assert env.get(key) == "${{ vars." + key + " }}", (path, job_id, key)
    assert consumers == {
        "elims-" + name for name in ("planning", "delivery", "feature", "label-waves", "merge", "status")
    }


def test_sparse_config_entrypoint(tmp_path):
    import shutil
    import subprocess
    import sys

    steps = next(iter(read("elims-config")["jobs"].values()))["steps"]
    files = steps[0]["with"]["sparse-checkout"].splitlines()
    for name in files:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(WORKFLOWS.parents[1] / name, target)
    script = next(name for name in files if name.endswith("/flow.py"))
    subprocess.run([sys.executable, "-I", "-S", script, "config"], cwd=tmp_path, check=True)  # noqa: S603


@pytest.mark.parametrize("workflow", ["docs", "release"])
def test_builds_do_not_restore_session_caches(workflow):
    steps = [step for job in read(workflow)["jobs"].values() for step in job.get("steps", [])]
    setup = [step for step in steps if step.get("uses", "").startswith("astral-sh/setup-uv@")]
    assert setup and all(step["with"]["enable-cache"] is False for step in setup)
    assert not any(step.get("uses", "").lower().startswith("actions/cache") for step in steps)


@pytest.mark.parametrize("name", ["delivery", "feature", "planning", "merge"])
def test_trigger_authority_matrix(name):
    import subprocess

    workflow = read("elims-" + name)
    jobs = workflow["jobs"]
    job = jobs["merge" if name == "merge" else "authorize"]
    digest = (REVIEWED if name == "merge" else PREFLIGHT)["elims-" + name]
    assert hashlib.sha256(json.dumps(job, sort_keys=True).encode()).hexdigest() == digest
    if name in {"delivery", "merge"}:
        condition = jobs["config"]["if"]
        assert "github.event.sender.type == 'Bot'" in condition
        assert "github.event.sender.login == vars.ELIMS_AUTOMATION_LOGIN" in condition
    step = next(step for step in job["steps"] if "SENDER_TYPE" in step.get("env", {}))
    assert step["env"]["SENDER_TYPE"] == "${{ github.event.sender.type }}"
    assert any("automation_identity.py" in step.get("run", "") for step in job["steps"])
    guard, end, _ = step["run"].partition("\nfi\n")
    assert end
    script = 'gh() { printf "%s" "$PERMISSION"; }\n' + guard + end
    for sender, kind, mode, permission, allowed in [
        ("owner", "User", "app", "admin", True),
        ("service", "User", "bot", "write", True),
        ("outsider", "User", "app", "read", False),
        ("factory[bot]", "Bot", "app", "none", True),
        ("factory[bot]", "Bot", "bot", "write", False),
        ("other[bot]", "Bot", "app", "admin", False),
        ("factory[bot]", "User", "app", "write", False),
        ("owner", "Bot", "app", "admin", False),
    ]:
        env = dict(
            SENDER=sender,
            SENDER_TYPE=kind,
            TRIGGER_MODE=mode,
            PERMISSION=permission,
            ELIMS_AUTOMATION_LOGIN="factory[bot]",
            REPOSITORY="example/repo",
            PATH="",
        )
        result = subprocess.run(["/bin/bash", "-euc", script], env=env, check=False)  # noqa: S603
        assert (result.returncode == 0) == allowed, (name, sender, kind, mode)


def test_merge_uses_integration_sha_only_as_input():
    steps = read("elims-merge")["jobs"]["merge"]["steps"]
    assert steps[0]["with"]["ref"] == BASE
    merge = next(step for step in steps if "integration-merge" in step.get("run", ""))
    assert merge["env"]["BASE_SHA"] == "${{ github.event.pull_request.base.sha }}"
    assert '--base-sha "$BASE_SHA"' in merge["run"]


def test_publication_environment_is_exclusive_to_trusted_jobs():
    expected = set(TRUSTED.items()) | {(name, "authorize") for name in PREFLIGHT}
    expected.update(("elims-delivery", key) for key in DELIVERY)
    protected = set()
    for path in WORKFLOWS.glob("*.y*ml"):
        workflow = read(path.stem)
        for key, job in workflow["jobs"].items():
            environment = job.get("environment")
            if isinstance(environment, dict):
                environment = environment["name"]
            if environment == "factory-production":
                protected.add((path.stem, key))
                suffix = (
                    " && github.ref == 'refs/heads/main' && "
                    "github.workflow_ref == "
                    f"format('{{0}}/.github/workflows/{path.name}@refs/heads/main', github.repository)"
                )
                assert job["if"].endswith(suffix)
                assert " || " not in job["if"]
                assert "CLAUDE_CODE_OAUTH_TOKEN" not in str(job)
            if any(secret in str(job) for secret in CREDENTIALS):
                assert environment == "factory-production"
            if path.stem.startswith("elims-") and key.startswith("session"):
                assert environment is None
    assert protected == expected


@pytest.mark.parametrize(
    ("name", "events"),
    [("elims-merge", ["labeled"]), ("elims-status", ["opened", "closed", "ready_for_review", "labeled"])],
)
def test_privileged_pr_events_use_trusted_workflow(name, events):
    workflow = read(name)
    triggers = workflow[True]  # PyYAML resolves the unquoted on key as True.
    assert "pull_request" not in triggers
    assert triggers["pull_request_target"] == {"types": events}
    assert "github.event.pull_request.head.repo.full_name == github.repository" in workflow["jobs"]["config"]["if"]
    assert set(workflow["permissions"].values()) == {"read"}
    job = workflow["jobs"][TRUSTED[name]]
    checkout = job["steps"][0]["with"]
    assert checkout == {"ref": BASE if name == "elims-merge" else "refs/heads/main", "persist-credentials": False}
    for step in job["steps"]:
        assert "github.event.pull_request" not in step.get("run", "")
        assert "download-artifact" not in step.get("uses", "")
    if name == "elims-merge":
        assert "pull_request" in read("ci")[True]
        assert any("-f event=pull_request " in step.get("run", "") for step in job["steps"])
