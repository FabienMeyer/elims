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
import datetime as dt
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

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
import usage_metrics  # noqa: E402
from merge_readiness import limitation_decision_problem  # noqa: E402
from review_anchor import anchored_tree_id  # noqa: E402
from run_manifest import RunManifest, artifact_hashes  # noqa: E402
from session_stream import redact_stream  # noqa: E402
from workflow_policy import (  # noqa: E402
    CONVENTIONAL_TYPE,
    FEATURE_MODE,
    MERGE_LABEL,
    POLICY_VERSION,
    delivery_chapters,
    human_acceptance_required,
    risk_policy,
)

SKILLS = SCRIPTS.parents[1]
PLUGIN_DIR = Path(".claude", "skills", "sw-factory")
GITHUB_PR = SKILLS / "06-verification-and-validation-orchestrator" / "scripts" / "github_pr.py"
GITHUB_PROJECT = SKILLS / "06-verification-and-validation-orchestrator" / "scripts" / "github_project.py"


@dataclass(frozen=True)
class ChapterRun:
    key: str
    command: str
    success: str
    verdicts: tuple[str, ...]
    # Load the project MCP servers (Playwright) only in sessions whose skills drive the local app.
    browser: bool = False
    # Verification and acceptance evidence is never reused from an earlier check run (run_check.py).
    fresh_evidence: bool = False


ESCALATED = "verification-and-validation-escalated"
ESCALATION_STOP = "verification-confidence-escalate"

CHAPTERS = {
    "ch05": ChapterRun(
        "ch05",
        "/implementation-orchestrator",
        "implementation-complete",
        ("implementation-complete", "implementation-blocked"),
    ),
    "ch06": ChapterRun(
        "ch06",
        "/verification-and-validation-orchestrator",
        "verified-and-agent-validated",
        ("verified-and-agent-validated", ESCALATED, "verification-and-validation-blocked"),
        browser=True,
        fresh_evidence=True,
    ),
    "ch07": ChapterRun(
        "ch07",
        "/technical-documentation-orchestrator",
        "documentation-complete",
        ("documentation-complete", "documentation-blocked"),
    ),
    "ch08": ChapterRun(
        "ch08",
        "/human-acceptance-orchestrator",
        "ready-for-human-acceptance",
        ("ready-for-human-acceptance", "human-acceptance-blocked", "human-accepted", "human-rejected"),
        browser=True,
        fresh_evidence=True,
    ),
}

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


def chapter_model(key: str, default: str | None) -> str | None:
    """Return the model of a chapter: ELIMS_AFK_MODEL_<KEY>, else the run default, else Claude Code's."""
    return os.environ.get(f"ELIMS_AFK_MODEL_{key.upper()}") or default or None


# The reviewer whose repeated invocation marks a correction round in each chapter.
CHAPTER_REVIEWERS = {"ch05": "code-reviewer", "ch06": "technical-verifier", "ch07": "documentation-reviewer"}


def session_metrics(
    stream: str, key: str, model: str | None, *, command: str = "", attempt: int | None = None
) -> dict[str, Any]:
    """Summarize one chapter session from its ``stream-json`` log (see ``usage_metrics``)."""
    metrics: dict[str, Any] = {"chapter": key, "model": model or "default"}
    if command:
        declared = usage_metrics.skill_settings(SKILLS, command.lstrip("/"))
        metrics["orchestrator_model"] = declared["model"]
        metrics["effort"] = usage_metrics.effective_effort(declared["effort"])
    if attempt is not None:
        metrics["attempt"] = attempt
    metrics |= usage_metrics.session_usage(stream)
    rounds = re.findall(r"^\s*ROUNDS:\s*(\d+)\s*$", result_text(stream), re.MULTILINE)
    if rounds:
        metrics["rounds"] = int(rounds[-1])
    reviewer = CHAPTER_REVIEWERS.get(key)
    reviews = (metrics.get("ai_calls") or {}).get(f"skill:{reviewer}", 0) if reviewer else 0
    if reviews:
        # Counted from the log, so it does not depend on the orchestrator's own ROUNDS line.
        metrics["rounds_observed"] = reviews - 1
    return metrics


def load_flow() -> ModuleType:
    spec = importlib.util.spec_from_file_location("elims_flow", SCRIPTS / "flow.py")
    if spec is None or spec.loader is None:
        raise ImportError("flow.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def parse_verdict(text: str, chapter: ChapterRun) -> str | None:
    lines: list[str] = re.findall(r"^\s*VERDICT:\s*`?([a-z-]+)`?\s*$", text, re.MULTILINE)
    if lines:
        return lines[-1]
    found = [verdict for verdict in chapter.verdicts if re.search(rf"`?{re.escape(verdict)}`?", text)]
    return found[0] if len(found) == 1 else None


TRANSIENT_PATTERNS = re.compile(
    r"usage limit|rate[ _-]?limit|limit (?:reached|will reset|resets)|\b429\b|overloaded|\b529\b|"
    r"\b50[0234]\b|api error|connection (?:error|reset|refused)|econnreset|etimedout|socket hang up|"
    r"network error|timed? ?out",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SessionOutcome:
    """How a headless Claude Code session ended, for the leaf comment and the retry decision."""

    returncode: int
    subtype: str
    is_error: bool
    turns: int | None
    detail: str

    def classify(self, verdict_found: bool) -> str:
        """Return ``verdict``, ``transient``, ``max-turns``, or ``error``."""
        if verdict_found and self.returncode == 0 and not self.is_error:
            return "verdict"
        if self.subtype == "error_max_turns":
            return "max-turns"
        if self.subtype in {"", "missing"} or TRANSIENT_PATTERNS.search(self.detail):
            return "transient"
        return "error"


def session_outcome(stream: str, returncode: int, stderr: str = "") -> SessionOutcome:
    """Read the result event of a ``stream-json`` log; a missing event means the session did not finish."""
    result: dict[str, Any] | None = None
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            result = event
    if result is None:
        tail = (stderr or stream).strip().splitlines()[-5:]
        return SessionOutcome(returncode, "missing", True, None, " ".join(tail)[-600:])
    turns = result.get("num_turns")
    detail = " ".join(
        str(part)
        for part in (result.get("subtype"), result.get("api_error_status"), result.get("result"), stderr.strip())
        if part
    )
    return SessionOutcome(
        returncode,
        str(result.get("subtype") or ""),
        bool(result.get("is_error")),
        int(turns) if isinstance(turns, int) else None,
        detail[-600:],
    )


def result_text(stream: str) -> str:
    """Return the final result text of a ``--output-format stream-json`` log."""
    text = ""
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            text = str(event.get("result") or "")
    return text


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
        "Prepare the human E2E plan and stop at ready-for-human-acceptance. Never simulate the human.",
    }[chapter.key]
    if chapter.key == "ch06":
        extra += (
            f' Write the machine-readable evidence receipt to "{leaf["verification_receipt"]}". '
            f"Use policy {leaf['policy_version']}, approved profile {leaf['workflow_profile']}, "
            f"approved factors {leaf.get('change_factors', [])}, and the exact review-anchor tree."
        )
    elif chapter.key == "ch07":
        extra += (
            f' Write the documentation receipt to "{leaf["documentation_receipt"]}". '
            f"Use policy {leaf['policy_version']}, approved profile {leaf['workflow_profile']}, "
            f"approved factors {leaf.get('change_factors', [])}, implementation anchor "
            f"{leaf['implementation_anchor']}, and implementation files {leaf['implementation_files']}."
        )
    previous = {"ch06": "ch05", "ch07": "ch06", "ch08": "ch07"}.get(chapter.key)
    args = package if previous is None else f'{package} "{reports.get(previous, "")}" "{matrix}"'
    return f"{chapter.command} {args}\n\nBranch: {leaf['branch']}. {extra}\n\n{AUTONOMY}"


@dataclass
class Runner:
    root: Path
    publish: bool
    dry_run: bool
    log_dir: Path
    log: list[str] = field(default_factory=list)
    execute: Callable[[list[str], Path], subprocess.CompletedProcess[str]] | None = None
    manifest: RunManifest | None = None
    metrics: list[dict[str, Any]] = field(default_factory=list)
    last_session: SessionOutcome | None = None
    last_stderr: str = ""
    last_returncode: int = 0

    def run(
        self,
        command: list[str],
        *,
        mutation: bool = False,
        mutation_key: str | None = None,
        check: bool = True,
    ) -> str:
        shown = redact.text(" ".join(command))
        if mutation_key and self.manifest and self.manifest.operation_completed(mutation_key):
            self.log.append(redact.text(f"resumed: {mutation_key} already completed"))
            return ""
        if self.dry_run or (mutation and not self.publish):
            self.log.append(f"planned: {shown}")
            return ""
        # Keep operational inputs (paths, refs and prompts) intact. Only these arguments are public text.
        if mutation:
            command = [
                redact.text(arg) if i and command[i - 1] in {"--body", "--title", "--comment"} else arg
                for i, arg in enumerate(command)
            ]
        if self.execute:
            result = self.execute(command, self.root)
        else:
            # Only the runner writes step summaries and the upload approval.
            env = {k: v for k, v in os.environ.items() if k not in {"GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"}}
            result = subprocess.run(command, cwd=self.root, env=env, capture_output=True, text=True, check=False)  # noqa: S603
        self.last_stderr = redact.text(result.stderr or "")
        self.last_returncode = result.returncode
        self.log.append(f"ran: {shown} -> {result.returncode}")
        if check and result.returncode != 0:
            raise RuntimeError(f"{shown} failed: {self.last_stderr.strip() or redact.text(result.stdout.strip())}")
        if result.returncode == 0 and mutation_key and self.manifest:
            self.manifest.complete_operation(mutation_key)
        return result.stdout

    def finish_uploads(self) -> None:
        """Allow the workflow to collect even a blocked chapter's logs only after a complete scan."""
        if self.dry_run:
            return
        redact.uploads(self.log_dir)
        if output := os.environ.get("GITHUB_OUTPUT"):
            with Path(output).open("a", encoding="utf-8") as handle:
                handle.write("artifacts_safe=true\n")

    def status(self, leaf: dict[str, Any], owner: str, project: int, from_status: str, to: str) -> None:
        command = [sys.executable, str(GITHUB_PROJECT), "--owner", owner, "--project", str(project)]
        command += ["--url", leaf["url"], "--to", to, "--from-status", from_status, "--apply"]
        self.run(command, mutation=True, mutation_key=f"status:{from_status}->{to}")

    def project_status(self, leaf: dict[str, Any], owner: str, project: int) -> str | None:
        """Read the leaf's current Project status (``None`` in a dry or unpublished run)."""
        if self.dry_run or not self.publish:
            return None
        command = [sys.executable, str(GITHUB_PROJECT), "--owner", owner, "--project", str(project)]
        output = self.run([*command, "--url", leaf["url"]], check=False)
        try:
            return str(json.loads(output).get("current") or "") or None
        except (json.JSONDecodeError, AttributeError):
            return None

    def commit(self, message: str) -> None:
        message = redact.text(message)
        if self.dry_run:
            self.log.append(f"planned: commit '{message}'")
            return
        if not self.publish:
            return
        if self.run(["git", "status", "--porcelain"]).strip():
            self.run(["git", "add", "-A"])
            self.run(["git", "commit", "-m", message])

    def claude(self, chapter: ChapterRun, prompt: str, args: argparse.Namespace) -> str:
        if self.dry_run:
            self.log.append(redact.text(f"planned: claude -p '{prompt.splitlines()[0]} ...'"))
            return chapter.success
        binary = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude")
        command = [binary, "-p", "--permission-mode", args.permission_mode, "--max-turns", str(args.max_turns)]
        # Headless sessions skip project-enabled plugins, so load the factory plugin explicitly.
        command += ["--plugin-dir", str(self.root / PLUGIN_DIR)]
        # MCP tool definitions cost context on every turn, so start no MCP server unless the chapter needs one.
        command += ["--strict-mcp-config"]
        if chapter.browser:
            command += ["--mcp-config", str(self.root / ".mcp.json")]
        # Optional external token tools: nothing changes unless ELIMS_RTK or ELIMS_CONTEXT_MODE is on.
        command += external_tools.session_options(chapter.key, self.root, self.log_dir)
        for name, value in external_tools.session_environment(self.root).items():
            os.environ.setdefault(name, value)
        model = chapter_model(chapter.key, getattr(args, "model", None))
        if model:
            command += ["--model", model]
        command += ["--output-format", "stream-json", "--verbose", prompt]
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.last_returncode = 0
        previous = os.environ.get("ELIMS_CHECK_REUSE")
        if chapter.fresh_evidence:
            os.environ["ELIMS_CHECK_REUSE"] = "off"
        try:
            stream = redact_stream(self.run(command, check=False))
        finally:
            if previous is None:
                os.environ.pop("ELIMS_CHECK_REUSE", None)
            else:
                os.environ["ELIMS_CHECK_REUSE"] = previous
            # A session may leave files behind even if it never returns a verdict.
            redact.uploads(self.log_dir)
        returncode = self.last_returncode
        (self.log_dir / f"{chapter.key}.jsonl").write_text(stream, encoding="utf-8")
        text = result_text(stream)
        (self.log_dir / f"{chapter.key}-report.md").write_text(text, encoding="utf-8")
        attempt = self.manifest.snapshot()["attempts"].get(chapter.key) if self.manifest else None
        self.metrics.append(session_metrics(stream, chapter.key, model, command=chapter.command, attempt=attempt))
        verdict = parse_verdict(text, chapter)
        self.last_session = session_outcome(stream, returncode, self.last_stderr)
        kind = self.last_session.classify(verdict is not None)
        if kind == "verdict" and verdict is not None:
            return verdict
        return verdict if verdict and kind != "transient" else f"session-{kind}"

    def note(self, leaf: dict[str, Any], repo: str, outcome: str, kind: str, limitations: Sequence[str] = ()) -> None:
        """Comment on the leaf: the outcome, the reason, the run, and a note for ``flow.py retry``."""
        session = self.last_session
        run_url = ""
        if os.environ.get("GITHUB_RUN_ID"):
            server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
            run_url = f"{server}/{os.environ.get('GITHUB_REPOSITORY', repo)}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
        data = {
            "class": kind,
            "outcome": outcome,
            "at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            "run": run_url,
        }
        next_step = {
            "transient": "The scheduler starts the delivery again after the wait time, within the retry budget.",
            "max-turns": "The chapter used all its turns. Split the leaf or raise --max-turns, then re-run.",
            "escalated": "The verified work is saved on the leaf branch. To accept exactly these limitations, run "
            f"`/accept-limitations {leaf['issue']} <reason>`, then re-run the delivery: it continues at Chapter 7. "
            "To reject them, delete the leaf branch, fix the cause, and re-run from Chapter 5.",
        }.get(kind, "Read the chapter report in the run artifact, fix the cause, then re-run the delivery.")
        lines = [f"**ELIMS delivery stopped: `{outcome}`**", ""]
        if session is not None:
            lines.append(
                f"- Session: exit `{session.returncode}`, `{session.subtype or 'no result'}`, "
                f"turns `{session.turns if session.turns is not None else '-'}`"
            )
            if session.detail:
                lines.append(f"- Reason: {redact.text(session.detail)[:400]}")
        if run_url:
            lines.append(f"- Run: {run_url}")
        if limitations:
            # An agent wrote this text: keep it on one line and unable to open a comment marker.
            shown = [" ".join(redact.text(item).split()).replace("<!--", "&lt;!--") for item in limitations]
            lines += ["- Limitations that need your decision:", *(f"  - {item}" for item in shown)]
        lines += [f"- Next: {next_step}", "", f"<!-- elims-delivery: {json.dumps(redact.data(data))} -->"]
        body = self.log_dir / "stop-note.md"
        if not self.dry_run:
            body.parent.mkdir(parents=True, exist_ok=True)
            body.write_text(redact.text("\n".join(lines) + "\n"), encoding="utf-8")
        comment = ["gh", "issue", "comment", str(leaf["issue"]), "--repo", repo, "--body-file", str(body)]
        self.run(comment, mutation=True, check=False)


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
    runner.run(command, mutation=True, check=False)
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
        runner.run(command, mutation=True, check=False)
    return filed.created


def deliver_chapters(
    args: argparse.Namespace, runner: Runner, leaf: dict[str, Any], config: tuple[str, int, str]
) -> str:
    owner, project, repo = config
    if leaf["state"] != "OPEN" or not leaf["ready"]:
        raise RuntimeError(f"#{leaf['issue']} must be open and carry rdy-to-implement")
    title = redact.text(pr_title(leaf))
    base = runner.run(["git", "merge-base", "HEAD", args.base]).strip() or args.base
    head = runner.run(["git", "rev-parse", "HEAD"]).strip() or "dry-run"
    identity = {
        "issue": leaf["issue"],
        "branch": leaf["branch"],
        "base": base,
        "policy_version": leaf["policy_version"],
        "workflow_profile": leaf["workflow_profile"],
        "risk": leaf["risk"],
        "artifacts": artifact_hashes(
            runner.root,
            [leaf["plan"], leaf["prd"], leaf["specification"], leaf["architecture"]],
        ),
    }
    runner.manifest = RunManifest.open(runner.log_dir, identity)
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
        actual = runner.project_status(leaf, owner, project)
        if actual and actual != "Blocked":
            runner.status(leaf, owner, project, actual, "Blocked")
        outcome = f"ch06: {ESCALATION_STOP}"
        runner.note(leaf, repo, outcome, "escalated", saved.escalations)
        return outcome
    saved_report = evidence_directory / f"{evidence_stem}-ch06-report.txt"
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
    current = {
        "ch07": "Human acceptance",
        "ch06": "Technical documentation",
        "ch05": "Technical verification",
    }.get(next((key for key in ("ch07", "ch06", "ch05") if key in completed), ""), "Ready to implement")

    def move(to: str) -> None:
        nonlocal current
        runner.status(leaf, owner, project, current, to)
        current = to

    if not completed or saved:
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
    policy = risk_policy({f"risk:{leaf['risk']}"})
    labels = {f"risk:{leaf['risk']}"}
    factors = leaf.get("change_factors", [])
    mode = str(leaf.get("delivery_mode") or "leaf")
    plan = delivery_chapters(labels, leaf["workflow_profile"], factors, mode)
    for key in plan:
        if key in completed:
            runner.log.append(f"resumed: {key} already completed")
            continue
        chapter = CHAPTERS[key]
        resumed = key == "ch06" and saved is not None
        runner.manifest.start_chapter(key, int(leaf.get("retry_budget", 3)))
        phase_start_head = runner.run(["git", "rev-parse", "HEAD"]).strip() or "dry-run"
        if key == "ch07" and not runner.dry_run:
            leaf["implementation_anchor"] = anchored_tree_id(runner.root, phase_start_head, include_working_tree=False)
            changed = runner.run(["git", "diff", "--name-only", base, phase_start_head])
            leaf["implementation_files"] = sorted(filter(None, changed.splitlines()))
        elif key == "ch07":
            leaf["implementation_anchor"] = "dry-run"
            leaf["implementation_files"] = []
        escalations: tuple[str, ...] = ()
        if resumed:
            verdict = chapter.success
            reports[key] = saved_report
        else:
            try:
                verdict = runner.claude(chapter, chapter_prompt(chapter, leaf, reports, base), args)
            finally:
                # Receipts are produced by the session, including when a chapter stops.
                if not runner.dry_run:
                    redact.receipts(evidence_directory, evidence_stem, leaf["local_id"])
            reports[key] = runner.log_dir / f"{key}-report.md"
            record_observations(runner, leaf, key)
        if resumed or runner.dry_run:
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
                if assessment.action != "pass":
                    verdict = f"verification-confidence-{assessment.action}"
                    escalations = assessment.escalations if assessment.action == "escalate" else ()
                elif verdict == ESCALATED:
                    verdict = "verification-evidence-invalid: escalated without a recorded limitation"
        elif key == "ch07" and verdict == chapter.success:
            tracked = runner.run(["git", "diff", "--name-only", phase_start_head])
            untracked = runner.run(["git", "ls-files", "--others", "--exclude-standard"])
            documentation_files = sorted(set(filter(None, (*tracked.splitlines(), *untracked.splitlines()))))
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
            runner.status(leaf, owner, project, current, "Blocked")
            outcome = f"{key}: {verdict}"
            kind = verdict.removeprefix("session-") if verdict.startswith("session-") else "blocked"
            runner.note(leaf, repo, outcome, "escalated" if escalations else kind, escalations)
            return outcome
        runner.commit(f"{title} ({key} evidence, #{leaf['issue']})")
        if key == "ch05":
            move("Technical verification")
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
            move("Agent system validation")
            move("Technical documentation")
        elif key == "ch07":
            runner.run(
                ["git", "push", "origin", leaf["branch"]],
                mutation=True,
                mutation_key="push:ch07",
            )
            ready = [sys.executable, str(GITHUB_PR), "--repo", repo, "--branch", leaf["branch"], "--ready", "--apply"]
            runner.run(ready, mutation=True, mutation_key="pull-request:ready")
            move("Human acceptance")
            acceptance_required = human_acceptance_required(labels, leaf["workflow_profile"], factors)
            if mode == FEATURE_MODE or (not acceptance_required and policy.automatic_merge):
                move("Ready to merge")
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


@redact.safe_cli
def main(argv: list[str] | None = None) -> int:
    parser = redact.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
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
    args = parser.parse_args(argv)
    root = args.root.resolve()

    flow = load_flow()
    leaf = flow.resolve_leaf(root, args.issue)
    config = flow.project_config(root)
    log_dir = root / args.log_dir / str(args.issue)
    runner = Runner(root=root, publish=args.publish, dry_run=args.dry_run, log_dir=log_dir)
    if not args.dry_run:
        runner.run(["git", "fetch", "--quiet", "origin", args.base.removeprefix("origin/")])
    if leaf.get("delivery_mode") == FEATURE_MODE and leaf.get("integration_branch"):
        args.base = ensure_integration_branch(runner, str(leaf["integration_branch"]), args.base)
    runner.root = prepare_checkout(args, runner, leaf)
    if not (args.skip_sync or args.dry_run):
        sync = ["uv", "sync", "--locked", "--all-packages", "--all-extras", "--group", "dev", "--group", "quality"]
        runner.run(sync)

    try:
        outcome = deliver(args, runner, leaf, config)
    except RuntimeError as error:
        outcome = f"error: {error}"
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
