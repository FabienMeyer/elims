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
    "elims-planning": "2767a81ff4a9c2d443908d10e2689cf646700b7b9229fab1015ff33858d09d08",
    "elims-feature": "c308fc5808ed4f86a3fa8f75e6621cc788cbdce53abc5a664d007e08bdeaca83",
    "elims-label-waves": "182c033a4357b77c7cc051aabd2b5567b6d68ea1e96950e8db2a3e9084898cd8",
    "elims-learn": "a4d1d4024f86f9771baddcf6474f5950fac9eb607cabea5c8162db7cfd55553f",
    "elims-main-guard": "25571f7f9e3729d325aac2360ca0811405f395cab960420008d637611b679c4b",
    "elims-merge": "0de14d0907c673722293bc3ee3bff3ee4c89dbd87d6ea36999a7623fd8c723df",
    "elims-report": "351aac3f0ec33931e759b4b552ece8f21df663b4a1a628c4a3cb106904ac8987",
    "elims-status": "0880a662b8d2e31fe11cce05267c624dfee33aeb2a1ed87a4384cfae1d15943f",
}
DELIVERY = {
    "publish_ch05": "1412fd830519ae0b2a87923d3166844ecd1a4a18b67f77a5d1ea7f045555bfa1",
    "publish_ch06": "446c7e17fc14fe80e4e314abe8535e8ecaacb3be40c20d1df644b2ebbb9643f1",
    "publish_ch07": "27cab74e85907fed0fbe8e55d0c06d462d4aa60642fb04a3f9f1d197e1af3623",
    "publish_ch08": "55821d7f8c49a85010ed57ed8d973563ee42d0da4d34e062acfc38d7177e20f1",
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
    "elims-delivery": "ac078b4e28ea3761ae254bd92177179cb4282a6ef4ed0290e8e5be5ad745db90",
    "elims-planning": "ac078b4e28ea3761ae254bd92177179cb4282a6ef4ed0290e8e5be5ad745db90",
    "elims-feature": "9f9beea41e3e19843332654d2f136bb4f5425cf8f43ca647f31bcf1366b388e6",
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
