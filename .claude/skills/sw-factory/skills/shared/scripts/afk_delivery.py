"""Run one labelled ELIMS leaf from Chapter 5 to the human gate without stopping.

The runner starts each chapter orchestrator in its own headless Claude Code
session (a fresh context), checks its verdict, and continues only on success:

    Ch.05 implementation -> Ch.06 verification and validation
    -> Ch.07 technical documentation
    -> policy-approved waiver: ready to merge (the merge workflow merges after CI)
    -> acceptance required: Ch.08 preparation, stop at ready-for-human-acceptance

Agents never push, open or mark pull requests, or change Project status. With
``--publish``, the runner does those steps itself between chapters. The human
authorizes them upfront: the ``rdy-to-implement`` label is the implementation
gate, and ``--publish`` is an explicit choice when the runner starts. Without
``--publish``, the runner keeps all work local and prints the planned GitHub
operations.

In feature mode (the default for a plan), the leaf branches from the plan's
integration branch, its pull request targets that branch, and Chapter 8 moves
to the feature pull request: after Chapter 7 the leaf goes to ``Ready to merge``
and the merge workflow merges it into the integration branch after CI.

The runner stops at the first blocked or failed chapter and moves the issue to
``Blocked`` (with ``--publish``). It also comments on the leaf with the reason
and a machine-readable note. A transient stop (usage limit, API error, a
session that ended without a result) is retried by ``flow.py retry``; any other
stop waits for a person.

When Chapter 6 passes except for declared limitations (``medium/escalate``), the
runner commits and pushes the verified work before it stops. A person accepts
the limitations with ``/accept-limitations``, and the next run continues at
Chapter 7. Without that decision, the next run stops again before any session.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any

SCRIPTS = Path(__file__).resolve().parent
SHARED = SCRIPTS.parent
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import assess_documentation as documentation_assessment  # noqa: E402
import assess_verification as verification_assessment  # noqa: E402
import autonomy_audit  # noqa: E402
import external_tools  # noqa: E402
import follow_ups  # noqa: E402
import learn  # noqa: E402
import redact  # noqa: E402
import runner_checkpoint  # noqa: E402
import usage_metrics  # noqa: E402
from merge_readiness import limitation_decision_problem  # noqa: E402
from review_anchor import anchored_tree_id, session_changes  # noqa: E402
from run_manifest import RunManifest as RunManifest  # noqa: E402
from runner_gates import (  # noqa: E402
    CHAPTERS,
    ESCALATED,
    ESCALATION_STOP,
    ChapterRun,
    acceptance_plan_path,
    changed_paths,
    component_docs,
    scope_violations,
    verification_verdict,
)
from runner_gates import (  # noqa: E402
    parse_verdict as parse_verdict,
)
from runner_publication import (  # noqa: E402
    GITHUB_PR,
    SESSION_CONTROLS,
    TRANSITIONS,
    PublicationRunner,
    inspect_chapter,
    rebuild_red,
    resume_status,
)
from session_stream import redact_stream as redact_stream  # noqa: E402

if TYPE_CHECKING:
    from runner_session import Runner

from workflow_policy import (  # noqa: E402
    CONVENTIONAL_TYPE,
    FEATURE_MODE,
    MERGE_LABEL,
    POLICY_VERSION,
    PROTECTED_FILES,
    PROTECTED_ROOTS,
    SESSION_PROFILES,
    delivery_chapters,
    effective_policy,
    evidence_contract,
    human_acceptance_required,
    risk_policy,
)

AUTONOMY = """
Run this chapter autonomously. No human is present, and permission prompts are refused.

The AFK delivery runner owns every Git remote and GitHub operation of this chapter: commits, pushes,
draft pull requests, the pull-request ready state, and Project status transitions. Do not run them
and do not ask for authorization for them. Plan them without --apply where the chapter requires a
plan, and record the plan in your report. The runner applies them after your verdict.

Do not merge, deploy, publish, close issues, change secrets, access production, or bypass a failed or
blocked gate. Do not switch branches or edit files outside this checkout. Preserve unrelated work.

Read .claude/learning/lessons.md and apply its lessons. Decide implementation choices that are not
risky under the autonomous-decisions rule with the recommended choice and record them; stop with a
blocked verdict and your recommendation at a risky one.

Good enough is the goal. Apply the review-convergence rule strictly: correct only blocking findings,
in at most five correction rounds.
Report every non-blocking finding in an `elims-follow-up` block instead of another correction cycle;
the runner opens a GitHub follow-up issue for each. Copy the `elims-follow-up` and `elims-observation`
blocks of your reviewers into your final response unchanged.

Before the verdict, add one line with the number of correction rounds you used: ROUNDS: <n>
End your final response with exactly one line: VERDICT: <verdict>
""".strip()

EVIDENCE_DIRECTORY = "docs/product/traceability"
METRICS_MARKER = "<!-- elims-metrics -->"


def __getattr__(name: str) -> Any:
    """Keep the original Python API without importing a model client in publication jobs."""
    if name in {"Runner", "SessionOutcome", "chapter_model", "result_text", "session_metrics", "session_outcome"}:
        import runner_session

        return getattr(runner_session, name)
    raise AttributeError(name)


def load_flow() -> ModuleType:
    spec = importlib.util.spec_from_file_location("elims_flow", SCRIPTS / "flow.py")
    if spec is None or spec.loader is None:
        raise ImportError("flow.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def pr_title(leaf: dict[str, Any]) -> str:
    description = re.sub(r"^\[[^\]]*\]\s*", "", leaf["title"]).strip()
    description = description[:1].lower() + description[1:]
    return f"{CONVENTIONAL_TYPE.get(leaf['type'], 'feat')}({leaf['scope']}): {description}"


def chapter_prompt(chapter: ChapterRun, leaf: dict[str, Any], reports: dict[str, Path], base: str) -> str:
    package = f'"{leaf["url"]}" "{leaf["prd"]}" "{leaf["specification"]}" "{leaf["architecture"]}"'
    matrix = f"docs/product/traceability/{leaf['local_id']}.md"
    extra = {
        "ch05": f"Use commit {base} as the review-anchor base and record it as base_commit in the matrix. "
        "Before any phase, confirm through a read-only query that the issue still has rdy-to-implement.",
        "ch06": f'Chapter 5 report: "{reports.get("ch05", "")}". Traceability matrix: "{matrix}".',
        "ch07": f'Chapter 6 report: "{reports.get("ch06", "")}". Traceability matrix: "{matrix}". '
        "The runner opened or will open the draft pull request for this branch."
        + (
            " Chapter 6 ended with declared limitations, and the human accepted them in "
            f'"{leaf["limitation_decision"]}": treat Chapter 6 as passed, and document each accepted limitation '
            "that a reader needs to know. Do not change that file."
            if leaf.get("limitation_decision")
            else ""
        ),
        "ch08": f'Chapter 7 report: "{reports.get("ch07", "")}". Traceability matrix: "{matrix}". '
        f"Write the human E2E plan only to {acceptance_plan_path(leaf['issue'])} "
        "and stop at ready-for-human-acceptance. Never simulate the human.",
    }[chapter.key]
    if chapter.key == "ch05":
        extra += f' Use this exact traceability matrix for the current leaf: "{matrix}".'
    if chapter.key == "ch06":
        if evidence_contract(leaf["workflow_profile"], leaf.get("change_factors", [])).security_review:
            extra += f' Write the security receipt to "{EVIDENCE_DIRECTORY}/ISSUE-{leaf["issue"]}-security.json".'
        extra += (
            f' Write the machine-readable evidence receipt to "{leaf["verification_receipt"]}". '
            f"Use policy {leaf['policy_version']}, approved profile {leaf['workflow_profile']}, "
            f"approved factors {leaf.get('change_factors', [])}, and the exact review-anchor tree."
        )
    elif chapter.key == "ch07":
        roots = sorted(component_docs(leaf.get("ownership", [])))
        extra += (
            f" Additional component documentation roots (.md files only): {roots}. "
            "Do not edit root mkdocs.yml or CHANGELOG.md."
        )
        extra += (
            f' Write the documentation receipt to "{leaf["documentation_receipt"]}". '
            f"Use policy {leaf['policy_version']}, approved profile {leaf['workflow_profile']}, "
            f"approved factors {leaf.get('change_factors', [])}, implementation anchor "
            f"{leaf['implementation_anchor']}, and implementation files {leaf['implementation_files']}."
        )
    if chapter.key in {"ch05", "ch06"} and leaf.get("red_base"):
        extra += (
            f" For Red evidence only, use --base {leaf['red_base']} --leaf ISSUE-{leaf['issue']}. "
            "This is the Chapter 5 starting commit, including any earlier candidate. "
            "Keep the review anchor separate. Stop if no new failing test can be recorded or verified."
        )
    previous = {"ch06": "ch05", "ch07": "ch06", "ch08": "ch07"}.get(chapter.key)
    args = package if previous is None else f'{package} "{reports.get(previous, "")}" "{matrix}"'
    return f"{chapter.command} {args}\n\nBranch: {leaf['branch']}. {extra}\n\n{AUTONOMY}"


def deliver(args: argparse.Namespace, runner: Runner, leaf: dict[str, Any], config: tuple[str, int, str]) -> str:
    """Deliver the leaf, then open its follow-up issues and record the run metrics on the leaf."""
    started = time.time()
    outcome = deliver_chapters(args, runner, leaf, config)
    follow_up_urls = file_follow_ups(runner, leaf, config[2])
    report_metrics(runner, leaf, config[2], outcome, round(time.time() - started), len(follow_up_urls))
    runner.finish_uploads()
    return outcome


def leaf_scope(leaf: dict[str, Any]) -> str:
    """Return the scope of a leaf from its canonical title, such as ``database`` for ``[database] ...``."""
    match = re.match(r"\s*\[([a-z][a-z-]*)\]", str(leaf.get("title") or ""))
    return match.group(1) if match else "unknown"


def report_metrics(
    runner: Runner, leaf: dict[str, Any], repo: str, outcome: str, duration_s: int, follow_ups_created: int
) -> dict[str, Any]:
    """Write the run metrics and post them on the leaf for the weekly factory report."""
    record = {
        "issue": leaf["issue"],
        "risk": leaf.get("risk"),
        "workflow_profile": leaf.get("workflow_profile"),
        "scope": leaf_scope(leaf),
        "change_factors": sorted(leaf.get("change_factors") or []),
        "outcome": outcome,
        "duration_s": duration_s,
        "follow_ups": follow_ups_created,
        "external_tools": external_tools.labels(),
        "chapters": runner.metrics,
        "finished": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "run": os.environ.get("GITHUB_RUN_ID", "local"),
        "schema": usage_metrics.SCHEMA,
        "billing": usage_metrics.billing_mode(),
    }
    record = redact.data(record)
    if runner.dry_run or not runner.metrics:
        return record
    runner.log_dir.mkdir(parents=True, exist_ok=True)
    path = runner.log_dir / "metrics.md"
    path.write_text(
        f"{METRICS_MARKER}\n<details><summary>ELIMS run metrics: {record['outcome']}</summary>\n\n"
        f"```json\n{json.dumps(record, indent=2)}\n```\n\n</details>\n",
        encoding="utf-8",
    )
    command = ["gh", "issue", "comment", str(leaf["issue"]), "--repo", repo, "--body-file", str(path)]
    runner.run(command, mutation=True)
    return record


def audit_chapter(runner: Runner, key: str, start: str) -> autonomy_audit.Violation | None:
    """Return the first rule violation of a successful chapter: a risky or incomplete agent decision, a
    required finding filed as a follow-up, or more than five correction rounds."""
    added = [
        line[1:]
        for line in runner.run(["git", "diff", "-U0", start], check=False).splitlines()
        if line.startswith("+") and not line.startswith("+++")
    ]
    for name in runner.run(["git", "ls-files", "--others", "--exclude-standard"], check=False).splitlines():
        path = runner.root / name
        if path.suffix == ".md" and path.is_file():
            added.append(path.read_text(encoding="utf-8", errors="ignore"))
    report = runner.log_dir / f"{key}-report.md"
    if report.is_file():
        added.append(report.read_text(encoding="utf-8"))
    log = runner.log_dir / f"{key}.jsonl"
    items = follow_ups.extract_stream(log.read_text(encoding="utf-8")) if log.is_file() else []
    rounds = runner.metrics[-1].get("rounds") if runner.metrics and runner.metrics[-1].get("chapter") == key else None
    violations = autonomy_audit.audit("\n".join(added), [item.__dict__ for item in items], rounds)
    return violations[0] if violations else None


def changed_decisions(runner: Runner, start: str) -> list[str]:
    """Return the limitation decisions that changed since ``start``: only a human adds them, between two runs."""
    pattern = f"{EVIDENCE_DIRECTORY}/*-limitations.json"
    tracked = runner.run(["git", "diff", "--name-only", start, "--", pattern])
    untracked = runner.run(["git", "ls-files", "--others", "--", pattern])
    return sorted({*tracked.splitlines(), *untracked.splitlines()})


@dataclass(frozen=True)
class SavedEscalation:
    """A verified candidate that an earlier run saved because only its limitations stopped it."""

    escalations: tuple[str, ...]
    decision: dict[str, Any] | None


def saved_escalation(runner: Runner, leaf: dict[str, Any], head: str, directory: Path) -> SavedEscalation | None:
    """Return the saved escalation for exactly this code, and the human decision when it is valid.

    Only the pushed leaf branch counts. Agents cannot push, so a local commit or file is no decision.
    """
    if runner.dry_run:
        return None
    pushed = runner.run(["git", "rev-parse", "--verify", "--quiet", f"origin/{leaf['branch']}"], check=False).strip()
    if pushed != head or runner.run(["git", "status", "--porcelain", "--ignored", "--", EVIDENCE_DIRECTORY]).strip():
        return None

    def committed(name: str) -> Any:
        try:
            return json.loads((directory / f"ISSUE-{leaf['issue']}-{name}").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    receipt = committed("ch06.json")
    if not isinstance(receipt, dict) or not (directory / f"ISSUE-{leaf['issue']}-ch06-report.txt").is_file():
        return None
    try:
        assessment = verification_assessment.assess(
            receipt,
            expected_profile=leaf["workflow_profile"],
            expected_anchor=anchored_tree_id(runner.root, "HEAD", include_working_tree=True),
            expected_factors=leaf.get("change_factors") or None,
        )
    except verification_assessment.VerificationReceiptError:
        return None
    if assessment.action != "escalate":
        return None
    decision = committed("limitations.json")
    problem = limitation_decision_problem(decision, leaf["issue"], receipt, assessment.escalations)
    if problem:
        runner.log.append(f"saved escalation: {problem}")
    return SavedEscalation(assessment.escalations, None if problem else decision)


def record_observations(runner: Runner, leaf: dict[str, Any], key: str) -> int:
    """Store the learning observations of a chapter session so that the chapter commit carries them."""
    log = runner.log_dir / f"{key}.jsonl"
    if runner.dry_run or not log.is_file():
        return 0
    found = [
        learn.Observation(
            redact.text(item.pattern),
            redact.text(item.lesson),
            item.kind,
            redact.text(item.phase or key),
            tuple(redact.data(item.components)),
        )
        for item in learn.extract_stream(log.read_text(encoding="utf-8"))
    ]
    target = runner.root / learn.LEARNING / "observations" / f"ISSUE-{leaf['issue']}.jsonl"
    if found and any(path.is_symlink() for path in (target, *target.parents[:3])):
        raise ValueError("unsafe learning observation path")
    return learn.record(target, found)


def file_follow_ups(runner: Runner, leaf: dict[str, Any], repo: str) -> list[str]:
    """Open the follow-ups of every chapter session log of this leaf, once each, and list them on the leaf."""
    logs = sorted(runner.log_dir.glob("ch0*.jsonl")) if runner.log_dir.is_dir() else []
    items = [item for log in logs for item in follow_ups.extract_stream(log.read_text(encoding="utf-8"))]
    source = f"#{leaf['issue']}"
    items = follow_ups.unique(items, source)
    if not items:
        return []
    if runner.dry_run or not runner.publish:
        runner.log.extend(redact.text(f"planned: follow-up '{item.title}'") for item in items)
        return []

    def gh(command: list[str]) -> str:
        mutation = command[:3] in (["gh", "issue", "create"], ["gh", "label", "create"])
        return runner.run(command, mutation=mutation)

    filed = follow_ups.file_issues(gh, repo, source, items)
    if filed.created:
        comment = runner.log_dir / "follow-ups.md"
        comment.write_text(redact.text(follow_ups.summary(filed)), encoding="utf-8")
        command = ["gh", "issue", "comment", str(leaf["issue"]), "--repo", repo, "--body-file", str(comment)]
        runner.run(command, mutation=True)
    return filed.created


def plan_ownership(flow: ModuleType, body: str, ident: str) -> list[str]:
    rows = [row for row in flow.table_rows(body, "Parallel ownership") if len(row) > 1 and row[0] == ident]
    return [item.strip().strip("`") for item in rows[0][1].split(",")] if len(rows) == 1 else []


def bind_scope(flow: ModuleType, root: Path, leaf: dict[str, Any]) -> bool:
    """Resolve trusted grants and report whether this leaf owns protected paths."""
    path = root / leaf["plan"]
    body = path.read_text(encoding="utf-8")
    ident = leaf["local_id"]
    leaf["ownership"] = plan_ownership(flow, body, ident)
    sections = re.findall(rf"^### {re.escape(ident)}:[^\n]*\n(.*?)(?=^#|\Z)", body, re.M | re.S)
    fields = re.findall(r"^- \*\*Change factors:\*\*[ \t]*(.+)$", sections[0], re.M) if len(sections) == 1 else []
    declared = len(fields) == 1 and "infrastructure" in [s.strip().strip("`") for s in fields[0].split(",")]
    leaf["declared_infrastructure"] = declared
    leaf["approved_infrastructure"] = False
    if declared:
        plan = flow.load(path)
        record = plan.gate_record()
        leaf["approved_infrastructure"] = bool(record and record.pull_request > 0 and plan.status == "approved")
        if "infrastructure" not in leaf["change_factors"]:
            leaf["change_factors"].append("infrastructure")
    return ident in flow.protected_leaves(body)


def preflight_scope(flow: ModuleType, root: Path, leaf: dict[str, Any]) -> None:
    if bind_scope(flow, root, leaf):
        if not leaf["declared_infrastructure"]:
            raise ValueError(f"{leaf['local_id']}: protected ownership requires the infrastructure change factor")
        if not leaf["approved_infrastructure"]:
            raise ValueError(f"{leaf['local_id']}: obtain an authenticated owner review of the plan PR before delivery")


def project_metadata_only(root: Path, reference: str) -> bool:
    """A pure project metadata edit cannot alter tool configuration."""
    import tomllib

    target = root / "pyproject.toml"
    if target.is_symlink():
        return False
    try:
        before = tomllib.loads(
            subprocess.check_output(["git", "show", f"{reference}:pyproject.toml"], cwd=root, text=True)  # noqa: S603, S607
        )
        after = tomllib.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError, subprocess.CalledProcessError):
        return False
    before.pop("project", None)
    after.pop("project", None)
    return before == after


def check_session(runner: Runner, leaf: dict[str, Any], key: str, reference: str) -> str | None:
    started = time.monotonic()
    paths = session_changes(runner.root, reference)
    profile = SESSION_PROFILES[key]
    denied = scope_violations(
        profile,
        paths,
        leaf.get("ownership", []),
        leaf.get("declared_infrastructure", False),
        leaf.get("approved_infrastructure", False),
        f"{EVIDENCE_DIRECTORY}/ISSUE-{leaf['issue']}-{key}.json",
        local_id=leaf.get("local_id", ""),
        issue=leaf["issue"],
        chapter=key,
        security_review=key == "ch06"
        and evidence_contract(leaf["workflow_profile"], leaf.get("change_factors", [])).security_review,
        protected_files=PROTECTED_FILES,
        protected_roots=PROTECTED_ROOTS,
        project_only="pyproject.toml" in paths and project_metadata_only(runner.root, reference),
    )
    if key == "ch08" and (plan := acceptance_plan_path(leaf["issue"])) in paths:
        target = runner.root / plan
        if target.is_symlink() or not target.is_file() or not target.read_text(encoding="utf-8").strip():
            denied.append(plan)
    stale = False
    if not denied:
        previous = leaf["workflow_profile"], sorted(leaf.get("change_factors", []))
        effective = effective_policy(leaf["workflow_profile"], leaf.get("change_factors", []), paths)
        stale = key != "ch05" and effective != previous
        leaf["workflow_profile"], leaf["change_factors"] = effective
    elapsed = time.monotonic() - started
    runner.manifest.append(
        "session-scope",
        {
            "chapter": key,
            "profile": profile,
            "reference": reference,
            "changed_paths": len(paths),
            "denied": redact.data(denied),
            "elapsed_seconds": elapsed,
            "interval": "before Git diff through scope decision",
            "budget_seconds": 120,
        },
    )
    if denied:
        reason = "review-invalid" if profile == "reviewer" else "write-scope-blocked"
        return reason + ": " + json.dumps(denied)
    if stale:
        return "verification-blocked: changed factors require fresh Chapter 6 evidence"
    if elapsed > 120:
        return "write-scope-blocked: post-session check exceeded 120 seconds"
    return None


def update_policy(runner: Runner, leaf: dict[str, Any], base: str) -> None:
    paths = runner.run(["git", "diff", "--no-renames", "--name-only", "-z", base, "HEAD", "--"]).split("\0")
    paths = learn.candidate_paths(runner.root, paths, [leaf["issue"]], base)
    leaf["workflow_profile"], leaf["change_factors"] = effective_policy(
        leaf["workflow_profile"], leaf.get("change_factors", []), paths
    )


RETRYABLE_STOPS = {"session-transient", "session-timeout", "session-cancelled", "session-max-turns"}


def deliver_chapters(
    args: argparse.Namespace, runner: Runner, leaf: dict[str, Any], config: tuple[str, int, str]
) -> str:
    owner, project, repo = config
    if leaf["state"] != "OPEN" or not leaf["ready"]:
        raise RuntimeError(f"#{leaf['issue']} must be open and carry rdy-to-implement")
    title = redact.text(pr_title(leaf))
    base = runner.run(["git", "merge-base", "HEAD", args.base]).strip() or args.base
    head = runner.run(["git", "rev-parse", "HEAD"]).strip() or "dry-run"
    single = getattr(args, "role", None) == "publish"
    durable = single and runner_checkpoint.enabled()
    runner.manifest = runner_checkpoint.open_checkpoint(runner.root, runner.log_dir, leaf, base, durable=durable)
    checkpoint = runner.manifest.snapshot()
    published = durable and runner.manifest.published(args.chapter, head)
    retry_id = ""
    if durable and checkpoint["last_head"] == head and args.chapter in checkpoint["completed_chapters"]:
        runner.manifest.remote_tip = None
        return checkpoint["outcome"] or "chapter-complete"
    if published and getattr(args, "session_result", None) == "cancelled":
        raise ValueError("session cancelled after publication")
    if durable and not published:
        blocker = checkpoint["blocker"]
        if blocker and blocker["chapter"] == args.chapter and blocker["verdict"] in RETRYABLE_STOPS:
            runner.manifest.append("chapter-retry", {"chapter": args.chapter})
        if not runner.manifest.snapshot()["blocker"] and (retry_id := os.environ.get("ELIMS_RETRY_ID", "")):
            flow = load_flow()
            notes = flow.delivery_notes(flow.issue_comments(repo, leaf["issue"]))
            if not notes or notes[-1].get("class") != "retrying" or notes[-1].get("retry_id") != retry_id:
                raise ValueError("retry dispatch does not match the latest delivery note")
        if getattr(args, "session_result", None) == "cancelled":
            runner.manifest.assert_resumable(head)
            pending = next((key for key in CHAPTERS if key not in checkpoint["completed_chapters"]), None)
            if checkpoint["outcome"] or pending != args.chapter:
                raise ValueError("unexpected cancelled chapter")
            runner.manifest.start_chapter(pending, int(leaf.get("retry_budget", 3)), retry_id=retry_id)
            runner.manifest.block_chapter(pending, "session-cancelled")
            return "session-cancelled"
    if not runner.dry_run:
        update_policy(runner, leaf, base)
    if single and args.chapter != "ch05":
        # The preceding trusted job, never the session, supplies the exact published commit.
        if head != os.environ.get("EXPECTED_HEAD"):
            raise ValueError("previous publication head changed")
        for earlier in () if durable else CHAPTERS:
            if earlier == args.chapter:
                break
            runner.manifest.complete_chapter(earlier, head, str(runner.log_dir / f"{earlier}-report.md"))
    evidence_directory = runner.root / "docs" / "product" / "traceability"
    evidence_stem = f"ISSUE-{leaf['issue']}"
    leaf["verification_receipt"] = str(evidence_directory / f"{evidence_stem}-ch06.json")
    leaf["documentation_receipt"] = str(evidence_directory / f"{evidence_stem}-ch07.json")
    saved = (
        None
        if "ch06" in runner.manifest.snapshot()["completed_chapters"]
        else saved_escalation(runner, leaf, head, evidence_directory)
    )
    if saved and saved.decision is None:
        outcome = f"ch06: {ESCALATION_STOP}"
        runner.stop(leaf, config, outcome, "escalated", saved.escalations)
        return outcome
    saved_report = evidence_directory / f"{evidence_stem}-ch06-report.txt"
    if single and args.chapter in {"ch05", "ch06"} and (args.artifact / "resume.json").exists():
        marker = args.artifact / "resume.json"
        if (
            not saved
            or marker.is_symlink()
            or not marker.is_file()
            or marker.stat().st_size > 256
            or json.loads(marker.read_text(encoding="utf-8")) != {"chapter": args.chapter, "head": head}
        ):
            raise ValueError("unverified resume marker")
    if single and saved and args.chapter == "ch05":
        # The trusted job independently verified the pushed decision. Chapter 6 will reopen the draft.
        return "chapter-complete"
    if saved and saved.decision:
        # The recorded decision is the human resolution of the stop, and it moved the head by one commit.
        if runner.manifest.snapshot()["blocker"]:
            runner.manifest.resolve_blocker(saved.decision["accepted_by"], saved.decision["reason"])
        runner.manifest.complete_chapter("ch05", head, str(saved_report))
        leaf["limitation_decision"] = f"{EVIDENCE_DIRECTORY}/{evidence_stem}-limitations.json"
        runner.log.append("resumed: ch05 and ch06 with the limitations that the human accepted")
    runner.manifest.assert_resumable(head)
    state = runner.manifest.snapshot()
    if state["outcome"]:
        runner.log.append(f"resumed terminal outcome: {state['outcome']}")
        return str(state["outcome"])
    completed = set(state["completed_chapters"])
    reports = {key: Path(path) for key, path in state["evidence"].items()}
    policy = risk_policy({f"risk:{leaf['risk']}"})
    labels = {f"risk:{leaf['risk']}"}
    factors = leaf.get("change_factors", [])
    mode = str(leaf.get("delivery_mode") or "leaf")
    plan = list(delivery_chapters(labels, leaf["workflow_profile"], factors, mode))
    pending = next((key for key in plan if key not in completed), None)
    budget = int(leaf.get("retry_budget", 3))
    if pending:
        if single and pending != args.chapter:
            raise ValueError("unexpected delivery chapter")
        runner.manifest.start_chapter(pending, budget, retry_id=retry_id)
    current = resume_status(completed)

    def move(to: str) -> None:
        nonlocal current
        if durable and current == "Blocked":
            runner.status(leaf, owner, project, current, to, reconcile=True)
        else:
            runner.status(leaf, owner, project, current, to)
        current = to

    if published:
        # Re-establish the last journaled Project state after the failure handler blocked the leaf.
        current = "Implementation" if pending == "ch05" else current
        for target in (*TRANSITIONS.get(pending, ()), *TRANSITIONS["automatic"]):
            if runner.manifest.operation_completed(f"status:{current}->{target}"):
                current = target
        actual = runner.project_status(leaf, owner, project)
        if actual == "Blocked":
            runner.status(leaf, owner, project, actual, current, reconcile=True)
        elif actual != current:
            raise ValueError("Project status differs from the publication checkpoint")
        current = "Implementation" if pending == "ch05" else resume_status(completed)
    elif durable and completed and not saved:
        actual = runner.project_status(leaf, owner, project)
        if actual == "Blocked":
            runner.status(leaf, owner, project, actual, current, reconcile=True)
        elif actual != current:
            raise ValueError("Project status differs from the chapter checkpoint")
    if not published and (not completed or saved):
        # A re-run after a stop starts from the real Project status (Blocked, or a later chapter).
        actual = runner.project_status(leaf, owner, project)
        if actual == "Backlog":
            current = actual
            move("Ready to implement")
        elif actual:
            current = actual
        if not (saved and actual == "Blocked"):
            move("Implementation")
        if saved:
            move("Technical verification")
    for key in plan:
        if key in completed:
            runner.log.append(f"resumed: {key} already completed")
            continue
        if single and key != args.chapter:
            raise ValueError("unexpected delivery chapter")
        chapter = CHAPTERS[key]
        resumed = published or (key == "ch06" and saved is not None)
        if key != pending:
            runner.manifest.start_chapter(key, budget)
        phase_start_head = runner.run(["git", "rev-parse", "HEAD"]).strip() or "dry-run"
        if key == "ch07" and not runner.dry_run:
            leaf["implementation_anchor"] = anchored_tree_id(runner.root, phase_start_head, include_working_tree=False)
            changed = runner.run(["git", "diff", "--name-only", base, phase_start_head])
            leaf["implementation_files"] = sorted(
                learn.candidate_paths(runner.root, changed.splitlines(), [leaf["issue"]], base, phase_start_head)
            )
        elif key == "ch07":
            leaf["implementation_anchor"] = "dry-run"
            leaf["implementation_files"] = []
        diagnostic = ""
        escalations: tuple[str, ...] = ()
        if resumed:
            verdict = chapter.success
            reports[key] = runner.log_dir / f"{key}-report.md" if published else saved_report
        elif single:
            result = inspect_chapter(runner.root, args.artifact, phase_start_head, leaf["issue"], key)
            diagnostic = result.diagnostic
            if result.patch:
                patch = runner.log_dir / "approved-input.patch"
                patch.write_bytes(result.patch)
                runner.run(["git", "apply", "--index", "--", str(patch)])
            reports[key] = runner.log_dir / f"{key}-report.md"
            reports[key].write_text(result.report, encoding="utf-8")
            (runner.log_dir / f"{key}.jsonl").write_text(result.stream, encoding="utf-8")
            rounds = re.findall(r"^\s*ROUNDS:\s*(\d+)\s*$", result.report, re.MULTILINE)
            runner.metrics.append(
                {
                    "chapter": key,
                    "rounds": int(rounds[-1]) if rounds else None,
                    **usage_metrics.session_usage(result.stream, command=chapter.command),
                }
            )
            verdict = result.verdict
        else:
            try:
                verdict = runner.claude(chapter, chapter_prompt(chapter, leaf, reports, base), args)
            finally:
                # Receipts are produced by the session, including when a chapter stops.
                if not runner.dry_run:
                    redact.receipts(evidence_directory, evidence_stem, leaf["local_id"])
            reports[key] = runner.log_dir / f"{key}-report.md"
        if not resumed and runner.metrics and runner.metrics[-1].get("chapter") == key:
            runner.manifest.record_usage(runner.metrics[-1])
        scope_error = None
        if not (resumed or runner.dry_run):
            scope_error = check_session(runner, leaf, key, phase_start_head)
            if not scope_error:
                factors = leaf.get("change_factors", [])
                if key == "ch05":
                    plan[:] = delivery_chapters(labels, leaf["workflow_profile"], factors, mode)
                    runner.manifest.append(
                        "effective-policy", {"profile": leaf["workflow_profile"], "factors": factors}
                    )
        if scope_error:
            verdict = scope_error
        elif resumed or runner.dry_run:
            pass
        elif changed_decisions(runner, phase_start_head):
            verdict = "limitation-decision-written-by-agent"
        elif key == "ch06" and verdict in {chapter.success, ESCALATED}:
            candidate_tree = anchored_tree_id(runner.root, "HEAD", include_working_tree=True)
            try:
                assessment = verification_assessment.load_and_assess(
                    Path(leaf["verification_receipt"]),
                    expected_profile=leaf["workflow_profile"],
                    expected_anchor=candidate_tree,
                    expected_factors=leaf.get("change_factors") or None,
                )
            except verification_assessment.VerificationReceiptError as error:
                verdict = f"verification-evidence-invalid: {error}"
            else:
                (evidence_directory / f"{evidence_stem}-ch06-assessment.json").write_text(
                    json.dumps(redact.data(assessment.__dict__), indent=2, sort_keys=True) + "\n", encoding="utf-8"
                )
                verdict = verification_verdict(verdict, assessment.action)
                if assessment.action == "escalate":
                    escalations = assessment.escalations
        elif key == "ch07" and verdict == chapter.success:
            tracked = runner.run(["git", "diff", "--name-only", phase_start_head])
            untracked = runner.run(["git", "ls-files", "--others", "--exclude-standard"])
            documentation_files = changed_paths(tracked, untracked)
            documentation_anchor = anchored_tree_id(runner.root, "HEAD", include_working_tree=True)
            try:
                assessment = documentation_assessment.load_and_assess(
                    Path(leaf["documentation_receipt"]),
                    expected_profile=leaf["workflow_profile"],
                    expected_factors=leaf.get("change_factors") or None,
                    expected_implementation_anchor=leaf["implementation_anchor"],
                    expected_documentation_anchor=documentation_anchor,
                    expected_documentation_files=documentation_files,
                )
            except documentation_assessment.DocumentationReceiptError as error:
                verdict = f"documentation-evidence-invalid: {error}"
            else:
                (evidence_directory / f"{evidence_stem}-ch07-assessment.json").write_text(
                    json.dumps(redact.data(assessment.__dict__), indent=2, sort_keys=True) + "\n", encoding="utf-8"
                )
                if assessment.action != "pass":
                    verdict = "documentation-drift-blocked"
        if (verdict == chapter.success or escalations) and not (runner.dry_run or resumed):
            violation = audit_chapter(runner, key, phase_start_head)
            if violation is not None:
                verdict = violation.verdict()
                escalations = ()
        if not (resumed or runner.dry_run) and (verdict == chapter.success or escalations):
            record_observations(runner, leaf, key)
        verdict = redact.text(verdict)
        if runner.metrics and runner.metrics[-1].get("chapter") == key:
            runner.metrics[-1]["verdict"] = verdict
        if escalations:
            # Only a human may accept a limitation: save the verified work so that the decision can name it.
            text = "\n".join(line.rstrip() for line in reports[key].read_text(encoding="utf-8").strip().splitlines())
            saved_report.write_text(text + "\n", encoding="utf-8", newline="\n")
            runner.commit(f"{title} ({key} evidence, #{leaf['issue']})")
            runner.run(["git", "push", "-u", "origin", leaf["branch"]], mutation=True)
        if verdict != chapter.success:
            runner.manifest.block_chapter(key, verdict)
            outcome = f"{key}: {verdict}" + (f" ({diagnostic})" if diagnostic else "")
            kind = verdict.removeprefix("session-") if verdict.startswith("session-") else "blocked"
            runner.stop(leaf, config, outcome, "escalated" if escalations else kind, escalations, current=current)
            return outcome
        if not published:
            runner.commit(f"{title} ({key} evidence, #{leaf['issue']})")
        if key == "ch05":
            if single and not published:
                candidate = runner.run(["git", "rev-parse", "HEAD"]).strip()
                if candidate == phase_start_head:
                    runner.run(["git", "commit", "--allow-empty", "-m", "Bind retried Red evidence"])
                    candidate = runner.run(["git", "rev-parse", "HEAD"]).strip()
                red_commit = rebuild_red(runner.root, phase_start_head, result)
                remote = f"refs/elims/red/ISSUE-{leaf['issue']}-{candidate}"
                runner.run(
                    ["git", "push", "--atomic", "-u", "origin", leaf["branch"], f"{red_commit}:{remote}"],
                    mutation=True,
                    mutation_key="push:ch05",
                )
            move(TRANSITIONS["ch05"][0])
        elif key == "ch06":
            runner.run(
                ["git", "push", "-u", "origin", leaf["branch"]],
                mutation=True,
                mutation_key="push:ch06",
            )
            body = runner.log_dir / "pr-body.md"
            if not runner.dry_run:
                body.parent.mkdir(parents=True, exist_ok=True)
                if mode == FEATURE_MODE:
                    link = (
                        f"Delivers #{leaf['issue']} into `{leaf['integration_branch']}` (feature "
                        f"#{leaf['tracking_issue']}). The merge workflow closes the issue after the merge."
                    )
                else:
                    link = f"Closes #{leaf['issue']}"
                content = (
                    f"{link}\n\nDelivered by the ELIMS AFK delivery runner.\n\n"
                    f"- Plan: `{leaf['plan']}`\n- Risk: `risk:{leaf['risk']}`\n"
                    f"- Workflow profile: `{leaf['workflow_profile']}`\n- Policy: `{leaf['policy_version']}`\n"
                    f"- Delivery mode: `{mode}`\n"
                )
                body.write_text(redact.text(content), encoding="utf-8")
            pr = [sys.executable, str(GITHUB_PR), "--repo", repo, "--branch", leaf["branch"], "--open-draft"]
            pr += ["--title", title, "--body-file", str(body), "--base", args.base.removeprefix("origin/"), "--apply"]
            runner.run(pr, mutation=True, mutation_key="pull-request:open-draft")
            for target in TRANSITIONS["ch06"]:
                move(target)
        elif key == "ch07":
            runner.run(
                ["git", "push", "origin", leaf["branch"]],
                mutation=True,
                mutation_key="push:ch07",
            )
            ready = [sys.executable, str(GITHUB_PR), "--repo", repo, "--branch", leaf["branch"], "--ready", "--apply"]
            runner.run(ready, mutation=True, mutation_key="pull-request:ready")
            move(TRANSITIONS["ch07"][0])
            acceptance_required = human_acceptance_required(labels, leaf["workflow_profile"], factors)
            if mode == FEATURE_MODE or (not acceptance_required and policy.automatic_merge):
                move(TRANSITIONS["automatic"][0])
                label = ["gh", "pr", "edit", leaf["branch"], "--repo", repo, "--add-label", MERGE_LABEL]
                runner.run(label, mutation=True, mutation_key="pull-request:auto-merge-label")
                outcome = (
                    f"ready-to-merge (into {leaf['integration_branch']}; acceptance on the feature pull request)"
                    if mode == FEATURE_MODE
                    else "ready-to-merge (policy permits human-acceptance waiver)"
                )
                final_head = runner.run(["git", "rev-parse", "HEAD"]).strip() or "dry-run"
                runner.manifest.complete_chapter(key, final_head, str(reports[key]))
                runner.manifest.finish(outcome)
                return outcome
        elif key == "ch08":
            runner.run(
                ["git", "push", "origin", leaf["branch"]],
                mutation=True,
                mutation_key="push:ch08",
            )
            outcome = "ready-for-human-acceptance"
            final_head = runner.run(["git", "rev-parse", "HEAD"]).strip() or "dry-run"
            runner.manifest.complete_chapter(key, final_head, str(reports[key]))
            runner.manifest.finish(outcome)
            return outcome
        final_head = runner.run(["git", "rev-parse", "HEAD"]).strip() or "dry-run"
        runner.manifest.complete_chapter(key, final_head, str(reports[key]))
        if single:
            return "chapter-complete"
    return "unknown"


def prepare_checkout(args: argparse.Namespace, runner: Runner, leaf: dict[str, Any]) -> Path:
    branch = leaf["branch"]
    heads = runner.run(["git", "ls-remote", "--heads", "origin"]).split()
    pattern = re.compile(rf"^refs/heads/([a-z]+/{leaf['issue']}-[a-z0-9-]+)$")
    existing = next((m.group(1) for ref in heads if (m := pattern.match(ref))), None)
    if existing:
        branch = leaf["branch"] = existing
        runner.run(["git", "fetch", "origin", branch])
    if args.in_place:
        exists = runner.run(["git", "rev-parse", "--verify", "--quiet", branch], check=False).strip()
        source = branch if exists else (f"origin/{branch}" if existing else args.base)
        runner.run(["git", "checkout", "-B", branch, source])
        return runner.root
    worktree_root = Path(args.worktree_root or runner.root.parent / f"{runner.root.name}-worktrees")
    path: Path = worktree_root / branch.replace("/", "-")
    if not path.exists():
        source = f"origin/{branch}" if existing else args.base
        runner.run(["git", "worktree", "add", "-B", branch, str(path), source])
    elif existing:
        # Take a limitation decision that the human added on the remote; a diverged worktree stays as it is.
        runner.run(["git", "-C", str(path), "merge", "--ff-only", f"origin/{branch}"], check=False)
    return path


def ensure_integration_branch(runner: Runner, branch: str, base: str) -> str:
    """Create the plan's integration branch from ``base`` when it does not exist; return it as the new base."""
    heads = runner.run(["git", "ls-remote", "--heads", "origin", branch]).strip()
    if not heads:
        source = base if base.startswith("origin/") else f"origin/{base}"
        runner.run(
            ["git", "push", "origin", f"{source}:refs/heads/{branch}"],
            mutation=True,
        )
    if not runner.dry_run and (heads or runner.publish):
        runner.run(["git", "fetch", "--quiet", "origin", branch])
        return f"origin/{branch}"
    return base if not runner.dry_run else f"origin/{branch}"


def split_checkout(args: argparse.Namespace, runner: PublicationRunner, leaf: dict[str, Any]) -> str:
    """Resolve local remote-tracking refs from the full, pinned checkout. No session fetch or push."""
    if leaf["state"] != "OPEN" or not leaf["ready"]:
        raise ValueError("delivery requires a ready, open leaf")
    refs = runner.run(["git", "for-each-ref", "--format=%(refname:strip=3)", "refs/remotes/origin/"]).splitlines()
    pattern = re.compile(rf"[a-z]+/{leaf['issue']}-[a-z0-9-]+")
    branches = [ref for ref in refs if pattern.fullmatch(ref)]
    if len(branches) > 1:
        raise ValueError("ambiguous leaf branch")
    if branches:
        leaf["branch"] = branches[0]
    if not pattern.fullmatch(leaf["branch"]):
        raise ValueError("invalid leaf branch")
    base = runner.run(["git", "rev-parse", "HEAD"]).strip()
    args.base = "origin/main"
    if runner.run(["git", "rev-parse", args.base]).strip() != base:
        raise ValueError("main moved since the event")
    if leaf.get("delivery_mode") == FEATURE_MODE:
        integration = leaf["integration_branch"]
        if not re.fullmatch(r"integration/[0-9]+-[a-z0-9-]+", integration):
            raise ValueError("invalid integration branch")
        if integration not in refs and runner.publish:
            runner.run(["git", "push", "origin", f"{base}:refs/heads/{integration}"], mutation=True)
        if integration in refs or runner.publish:
            args.base = f"origin/{integration}"
    source = f"origin/{leaf['branch']}" if branches else args.base
    head = runner.run(["git", "rev-parse", source]).strip()
    if args.chapter != "ch05" and (not branches or head != os.environ.get("EXPECTED_HEAD")):
        raise ValueError("publication head mismatch")
    # A candidate must never replace plugin or project hooks used by the next session.
    if runner.run(
        ["git", "diff", "--no-renames", "--name-only", "--merge-base", base, head, "--", *SESSION_CONTROLS]
    ).strip():
        raise ValueError("candidate changes session control files")
    candidate = runner.log_dir.parent / "candidate"
    runner.run(["git", "worktree", "add", "-b", leaf["branch"], str(candidate), head])
    if runner_checkpoint.enabled() and runner_checkpoint.approved_hashes(
        runner.root, leaf
    ) != runner_checkpoint.approved_hashes(candidate, leaf):
        raise ValueError("candidate approved artifacts differ from trusted main")
    runner.root = candidate
    return head


def session_one(args: argparse.Namespace, root: Path, leaf: dict[str, Any], work: Path) -> int:
    from runner_session import Runner, export_chapter

    runner = Runner(root, False, False, work / "logs")
    key = args.chapter
    head = split_checkout(args, runner, leaf)
    base = runner.run(["git", "merge-base", "HEAD", args.base]).strip()
    update_policy(runner, leaf, base)
    directory = runner.root / EVIDENCE_DIRECTORY
    stem = f"ISSUE-{leaf['issue']}"
    leaf["verification_receipt"] = str(directory / f"{stem}-ch06.json")
    leaf["documentation_receipt"] = str(directory / f"{stem}-ch07.json")
    args.artifact.parent.mkdir(parents=True, exist_ok=True)
    if args.artifact.parent.is_symlink():
        raise ValueError("unsafe handoff directory")
    if runner_checkpoint.enabled() and runner_checkpoint.restore(root, runner.log_dir, leaf["issue"]):
        prior = RunManifest.load(runner.log_dir)
        state = prior.snapshot()
        if any(
            prior.identity[k] != v
            for k, v in {
                "issue": leaf["issue"],
                "branch": leaf["branch"],
                "base": base,
                "artifacts": runner_checkpoint.approved_hashes(root, leaf),
            }.items()
        ):
            raise ValueError("checkpoint identity changed")
        if state["last_head"] == head and (key in state["completed_chapters"] or prior.published(key, head)):
            args.artifact.mkdir()
            (args.artifact / "report.md").write_text(
                f"Previously verified {key} at {head}. Review committed evidence.\n", encoding="utf-8"
            )
            return release_handoff()
        if not state["blocker"] or state["blocker"]["verdict"] in RETRYABLE_STOPS:
            if state["last_head"] and state["last_head"] != head:
                raise ValueError("checkpoint head changed")
        elif key == "ch08" or not saved_escalation(runner, leaf, head, directory):
            raise ValueError("checkpoint requires human resolution")
    saved = saved_escalation(runner, leaf, head, directory) if key != "ch08" else None
    if saved and key in {"ch05", "ch06"}:
        # A marker is only a hint. Publication checks the receipt, decision and remote commit again.
        args.artifact.mkdir()
        marker = args.artifact / "resume.json"
        marker.write_text(json.dumps({"head": head, "chapter": key}), encoding="utf-8")
        return release_handoff()
    previous = {"ch06": "ch05", "ch07": "ch06", "ch08": "ch07"}.get(key)
    reports = {}
    if saved and saved.decision and key == "ch07":
        reports["ch06"] = directory / f"{stem}-ch06-report.txt"
        leaf["limitation_decision"] = f"{EVIDENCE_DIRECTORY}/{stem}-limitations.json"
    elif previous:
        report = Path(os.environ.get("RUNNER_TEMP", args.artifact.parent)) / "previous" / "report.md"
        if report.is_symlink() or not report.is_file():
            raise ValueError("previous report missing")
        reports[previous] = report
    if key == "ch07":
        leaf["implementation_anchor"] = anchored_tree_id(runner.root, head, include_working_tree=False)
        leaf["implementation_files"] = sorted(
            learn.candidate_paths(
                runner.root,
                runner.run(["git", "diff", "--name-only", base, head]).splitlines(),
                [leaf["issue"]],
                base,
                head,
            )
        )
    args.plugin_dir = root / ".claude" / "skills" / "sw-factory"
    if key == "ch05":
        leaf["red_base"] = head
    elif key == "ch06":
        ref = f"refs/elims/red/ISSUE-{leaf['issue']}"
        runner.run(["git", "fetch", "--no-tags", "origin", f"{ref}-{head}:{ref}"])
        leaf["red_base"] = runner.run(["git", "rev-parse", head + "^"]).strip()
        if runner.run(["git", "rev-list", "--parents", "-1", ref]).split()[1:] != [leaf["red_base"]]:
            raise ValueError("Red evidence parent mismatch")
    chapter = CHAPTERS[key]
    verdict = runner.claude(chapter, chapter_prompt(chapter, leaf, reports, base), args)
    redact.receipts(directory, stem, leaf["local_id"])
    export_chapter(
        runner.root,
        args.artifact,
        head,
        leaf["issue"],
        key,
        verdict,
        runner.handoff_stream(key),
        (runner.log_dir / f"{key}-report.md").read_text(encoding="utf-8"),
        outcome=runner.last_session,
    )
    return release_handoff()


def release_handoff() -> int:
    if output := os.environ.get("GITHUB_OUTPUT"):
        with Path(output).open("a", encoding="utf-8") as handle:
            handle.write("artifacts_safe=true\n")
    return 0


def publish_one(
    args: argparse.Namespace,
    runner: PublicationRunner,
    leaf: dict[str, Any],
    config: tuple[str, int, str],
) -> int:
    """Only the publication job can mutate GitHub. Missing or failed handoffs fail closed."""
    repo = config[2]
    stage = "session failed or handoff missing"
    key = args.chapter
    started = time.monotonic()
    try:
        cancelled = args.session_result == "cancelled" and runner_checkpoint.enabled()
        if not cancelled and (
            args.session_result != "success" or args.artifact.is_symlink() or not args.artifact.is_dir()
        ):
            raise ValueError("no successful session")
        stage = "candidate checkout failed"
        split_checkout(args, runner, leaf)
        stage = "chapter validation or publication failed"
        outcome = deliver_chapters(args, runner, leaf, config)
        if runner.manifest is not None:
            runner_checkpoint.save_checkpoint(runner.root, runner.manifest)
        if cancelled:
            runner.failure(leaf, config, key, stage, cancelled=True)
            return 1
        if not outcome.startswith(("chapter-complete", "ready-to-merge", "ready-for-human-acceptance")):
            if not runner.stop_attempted:
                runner.failure(leaf, config, key, "unexpected chapter outcome")
            return 1
        stage = "publication output failed"
        if outcome == "chapter-complete":
            head = runner.run(["git", "rev-parse", "HEAD"]).strip()
            next_key = {"ch05": "ch06", "ch06": "ch07", "ch07": "ch08"}[key]
            if not re.fullmatch("[0-9a-f]{40}", head):
                raise ValueError("invalid published head")
            with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
                output.write(f"head={head}\nnext={next_key}\n")
        # The published outcome and next head are final. Do not replay remote writes for telemetry.
        urls = []
        try:
            urls = file_follow_ups(runner, leaf, repo)
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError):
            print("::warning::Follow-up publication failed after delivery")
        try:
            report_metrics(runner, leaf, repo, outcome, round(time.monotonic() - started), len(urls))
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError):
            print("::warning::Metrics publication failed after delivery")
        return 0
    except (Exception, KeyboardInterrupt) as error:
        if runner.stop_attempted:
            raise
        runner.failure(
            leaf,
            config,
            key,
            stage,
            cancelled=args.session_result == "cancelled" or isinstance(error, KeyboardInterrupt),
        )
        return 1


@redact.safe_cli
def main(argv: list[str] | None = None) -> int:
    parser = redact.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.allow_abbrev = False
    parser.add_argument("--issue", type=int, required=True)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--publish", action="store_true", help="push, open the draft PR, and move Project status")
    parser.add_argument("--in-place", action="store_true", help="use this checkout (CI) instead of a worktree")
    parser.add_argument("--worktree-root", type=Path)
    parser.add_argument("--max-turns", type=int, default=200)
    parser.add_argument("--permission-mode", default=os.environ.get("ELIMS_AFK_PERMISSION_MODE", "auto"))
    parser.add_argument(
        "--model",
        default=os.environ.get("ELIMS_AFK_MODEL") or None,
        help="model of every chapter; ELIMS_AFK_MODEL_CH05 to _CH08 override one chapter",
    )
    parser.add_argument("--log-dir", type=Path, default=Path("artifacts/afk-delivery"))
    parser.add_argument("--skip-sync", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="print every step without running Claude or git")
    parser.add_argument("--role", choices=("session", "publish"))
    parser.add_argument("--chapter", choices=tuple(CHAPTERS))
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--session-result", default="failure")
    args = parser.parse_args(argv)
    root = args.root.resolve()

    flow = load_flow()
    if args.role != "publish":
        leaf = flow.resolve_leaf(root, args.issue)
    config = flow.project_config(root)
    log_dir = root / args.log_dir / str(args.issue)
    if args.role:
        if not args.chapter or not args.artifact or args.dry_run or args.publish or args.in_place:
            parser.error("split jobs require --chapter and --artifact and cannot use local execution flags")
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            if args.role == "publish":
                publisher = PublicationRunner(root, True, False, work / "logs")
                try:
                    leaf = flow.resolve_leaf(root, args.issue)
                    if args.session_result == "success":
                        bind_scope(flow, root, leaf)
                except (Exception, KeyboardInterrupt) as error:
                    # Never write to an unverified issue number, even during recovery.
                    if not any(args.issue in flow.leaf_numbers(graph) for graph in flow.published_plans(root)):
                        raise
                    target = {"issue": args.issue, "url": f"https://github.com/{config[2]}/issues/{args.issue}"}
                    publisher.failure(
                        target,
                        config,
                        args.chapter,
                        "trusted leaf or scope lookup failed",
                        cancelled=args.session_result == "cancelled" or isinstance(error, KeyboardInterrupt),
                    )
                    return 1
                return publish_one(args, publisher, leaf, config)
            preflight_scope(flow, root, leaf)
            return session_one(args, root, leaf, work)

    from runner_session import Runner

    runner = Runner(root=root, publish=args.publish, dry_run=args.dry_run, log_dir=log_dir)
    try:
        if not args.dry_run:
            preflight_scope(flow, root, leaf)
            runner.run(["git", "fetch", "--quiet", "origin", args.base.removeprefix("origin/")])
        if leaf.get("delivery_mode") == FEATURE_MODE and leaf.get("integration_branch"):
            args.base = ensure_integration_branch(runner, str(leaf["integration_branch"]), args.base)
        runner.root = prepare_checkout(args, runner, leaf)
        if not (args.skip_sync or args.dry_run):
            sync = ["uv", "sync", "--locked", "--all-packages", "--all-extras", "--group", "dev", "--group", "quality"]
            runner.run(sync)

        outcome = deliver(args, runner, leaf, config)
    except (Exception, KeyboardInterrupt) as error:
        if runner.stop_attempted:
            raise
        cancelled = isinstance(error, KeyboardInterrupt)
        if args.publish:
            runner.failure(leaf, config, "delivery", "local delivery failed", cancelled=cancelled)
        outcome = "cancelled" if cancelled else f"error: {error}"
    summary = {
        "issue": leaf["issue"],
        "branch": leaf["branch"],
        "risk": leaf["risk"],
        "workflow_profile": leaf["workflow_profile"],
        "policy_version": leaf.get("policy_version", POLICY_VERSION),
        "outcome": outcome,
    }
    summary["log"] = runner.log
    summary = redact.data(summary)
    print(json.dumps(summary, indent=2))
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with Path(step_summary).open("a", encoding="utf-8") as handle:
            handle.write(f"### ELIMS delivery #{leaf['issue']}\n\n`{summary['branch']}`: **{summary['outcome']}**\n")
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with Path(output).open("a", encoding="utf-8") as handle:
            for key in ("outcome", "branch", "risk"):
                value = " ".join(str(summary[key]).splitlines())
                handle.write(f"{key}={value}\n")
    success = outcome.startswith(("ready-to-merge", "ready-for-human-acceptance"))
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
