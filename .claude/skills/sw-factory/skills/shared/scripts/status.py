"""Build the ELIMS status report: what needs the human, what agents are doing, and what comes next.

Usage:

    status.py [--offline] [--json]

The report has four parts, most urgent first:

1. Needs you: pending human gates and open questions, each with the exact command.
2. Agents working: leaves inside the delivery run or waiting for CI.
3. Next tasks: the next command for each product package that is not published yet.
4. Board: every leaf of every published plan with its Project status and pull request.

Product artifacts come from the repository. Leaves, pull requests, Project status,
and failed delivery runs come from GitHub through the GitHub CLI (read-only).
``--offline`` skips GitHub.

An open question is a list item in an "Open questions" or "Open planning
questions" section of a draft or proposed artifact that ends with ``?`` or
contains ``[OPEN]``, ``TBD``, or ``[UNVERIFIED]``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
QUESTION_SECTIONS = ("Open questions", "Open planning questions")
OPEN_MARKERS = re.compile(r"\?\s*$|\[OPEN\]|\bTBD\b|\[UNVERIFIED\]", re.IGNORECASE)
RUN_FIELDS = "conclusion,displayTitle,url,createdAt"
PLANNING_LABEL = "elims-planning"
WORKING = (
    "Ready to implement",
    "Implementation",
    "Technical verification",
    "Agent system validation",
    "Technical documentation",
)


def load_flow() -> ModuleType:
    spec = importlib.util.spec_from_file_location("elims_flow_status", SCRIPTS / "flow.py")
    if spec is None or spec.loader is None:
        raise ImportError("flow.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


flow = load_flow()

import redact  # noqa: E402
from merge_readiness import GATE_OFFLINE, comment_pages, strict_gates  # noqa: E402


@dataclass
class Item:
    title: str
    detail: str = ""
    command: str = ""
    link: str = ""


@dataclass
class Report:
    needs_you: list[Item] = field(default_factory=list)
    working: list[Item] = field(default_factory=list)
    next_tasks: list[Item] = field(default_factory=list)
    board: list[dict[str, str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- product side


def open_questions(path: Path) -> list[str]:
    body = path.read_text(encoding="utf-8")
    found = []
    for heading in QUESTION_SECTIONS:
        match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", body, re.DOTALL | re.MULTILINE)
        if not match:
            continue
        for line in match.group(1).splitlines():
            item = re.match(r"^\s*(?:[-*]|\d+\.)\s+(.*)$", line)
            if item and OPEN_MARKERS.search(item.group(1)):
                found.append(item.group(1).strip())
    return found


def product_status(root: Path, report: Report) -> None:
    artifacts = flow.discover(root)
    for artifact in artifacts:
        if artifact.status in {"approved", "accepted", "frozen"} and not artifact.gate_record():
            detail = f"{artifact.ident}: owner authentication missing or stale"
            if strict_gates():
                report.needs_you.append(
                    Item(detail, "Verify the current revision on GitHub.", "", flow.rel(root, artifact))
                )
            else:
                report.notes.append(f"Warning: {detail}")
        if artifact.approved:
            continue
        relative = flow.rel(root, artifact)
        for question in open_questions(artifact.path):
            report.needs_you.append(Item(f"Question in {artifact.ident}", question[:200], "", relative))

    for prd in (a for a in artifacts if a.kind == "prd"):
        step = flow.next_step(root, prd.ident)
        if step.command.startswith("Leaves run on their own"):
            continue
        title = str(prd.meta.get("title") or prd.ident)
        if step.gate:
            report.needs_you.append(Item(f"{prd.ident}: {step.gate}", title, step.command))
        else:
            report.next_tasks.append(Item(f"{prd.ident}: {title}", "", step.command))
    if not any(a.kind == "prd" for a in artifacts):
        report.next_tasks.append(Item("Start a product idea", "", "/idea <idea in one or two sentences>"))


# --------------------------------------------------------------------------- delivery side


def gh(*args: str) -> Any:
    result = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)  # noqa: S603, S607
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "gh failed")
    return json.loads(result.stdout or "null")


@dataclass
class GitHubState:
    issues: dict[int, dict[str, Any]]
    statuses: dict[str, str]
    pulls: dict[int, dict[str, Any]]
    failed_runs: list[dict[str, Any]]
    notes: dict[int, list[dict[str, Any]]] = field(default_factory=dict)


def fetch_github(root: Path) -> GitHubState:
    owner, project, repo = flow.project_config(root)
    issues = gh(
        "issue",
        "list",
        "--repo",
        repo,
        "--state",
        "all",
        "--limit",
        "500",
        "--json",
        "number,state,stateReason,labels,title,url",
    )
    items = gh("project", "item-list", str(project), "--owner", owner, "--limit", "1000", "--format", "json")
    items = items if isinstance(items, list) else items.get("items", [])
    pulls = gh("pr", "list", "--repo", repo, "--state", "open", "--json", "number,url,headRefName,isDraft,labels")
    runs = []
    for workflow in ("elims-delivery.yml", "elims-planning.yml", "elims-feature.yml"):
        found = gh("run", "list", "--repo", repo, "--workflow", workflow, "--limit", "10", "--json", RUN_FIELDS)
        runs += [dict(run, workflow=workflow) for run in found or []]
    runs.sort(key=lambda run: str(run.get("createdAt")), reverse=True)
    by_issue = {}
    for pull in pulls:
        match = re.match(r"^[a-z]+/(\d+)-", pull["headRefName"])
        if match:
            by_issue[int(match.group(1))] = pull
    statuses = {
        str(item.get("content", {}).get("url")): str(item.get("status") or item.get("Status") or "") for item in items
    }
    notes = {}
    for issue in issues:
        if issue.get("state") == "OPEN" and statuses.get(str(issue.get("url"))) == "Blocked":
            comments = gh(
                "api", "--paginate", "--slurp", f"repos/{repo}/issues/{issue['number']}/comments?per_page=100"
            )
            notes[int(issue["number"])] = flow.delivery_notes(comment_pages(comments or []))
    return GitHubState(
        issues={issue["number"]: issue for issue in issues},
        statuses=statuses,
        pulls=by_issue,
        failed_runs=[run for run in runs if run.get("conclusion") == "failure"][:5],
        notes=notes,
    )


def label_names(issue: dict[str, Any]) -> list[str]:
    return [label["name"] for label in issue.get("labels", [])]


def blocked_item(title: str, link: str, notes: list[dict[str, Any]], report: Report) -> None:
    """Report a blocked leaf: an automatic retry is agents' work, any other stop needs the owner."""
    last = notes[-1] if notes else {}
    now = dt.datetime.now(dt.UTC)
    decision = flow.retry_decision(notes, now, 60, flow.DEFAULT_TRANSIENT_RETRIES)
    reason = str(next((n.get("outcome") for n in reversed(notes) if n.get("outcome")), "") or "")
    if decision == "started":
        report.working.append(Item(title, f"Automatic retry started after: {reason}.", "", link))
        return
    if decision in {"retry", "wait"}:
        attempt = sum(1 for note in notes if note.get("class") == "transient")
        detail = f"Stopped for a transient reason ({reason}). Automatic retry {attempt} of "
        report.working.append(Item(title, detail + f"{flow.DEFAULT_TRANSIENT_RETRIES}.", "", link))
        return
    if last.get("class") == "escalated" and link:
        detail = "The work is verified except for the limitations listed on the issue. Accept them, or reject the work."
        command = f"/accept-limitations {link.rsplit('/', 1)[-1]} <reason>"
        report.needs_you.append(Item(f"{title}: limitations need your decision", detail, command, link))
        return
    detail = f"Stopped: {reason}. " if reason else ""
    if decision == "exhausted":
        detail += "The automatic retries are used up. "
    detail += "Read the comment on the issue, fix the cause, then re-run the delivery."
    command = f"gh workflow run elims-delivery.yml -f issue={link.rsplit('/', 1)[-1]}" if link else ""
    report.needs_you.append(Item(f"{title}: blocked", detail, command, str(last.get("run") or link)))


def delivery_status(root: Path, report: Report, state: GitHubState) -> None:
    graphs = flow.published_plans(root)
    all_states = {}
    for graph in graphs:
        for n in graph.numbers.values():
            all_states[n] = {
                "state": state.issues.get(n, {}).get("state"),
                "done": state.issues.get(n, {}).get("stateReason") == "COMPLETED",
                "labels": label_names(state.issues.get(n, {})),
            }
    to_label = {number for _, number in flow.plan_waves(graphs, all_states, flow.max_parallel())}
    for graph in graphs:
        eligible = set(flow.eligible_wave(graph, all_states))
        mode = flow.plan_mode(graph.plan)
        for local_id, number in sorted(graph.numbers.items(), key=lambda pair: pair[1]):
            if local_id in graph.tracking:
                continue
            issue = state.issues.get(number, {})
            labels = label_names(issue)
            status = state.statuses.get(str(issue.get("url")), "")
            pull = state.pulls.get(number)
            title = f"#{number} {issue.get('title', local_id)}"
            pr_text = f"#{pull['number']}" if pull else ""
            row = {"issue": f"#{number}", "id": local_id, "status": status or "-", "pr": pr_text or "-"}
            row["title"] = str(issue.get("title", ""))
            report.board.append(row)
            if issue.get("state") == "CLOSED":
                continue
            if status == "Blocked":
                link = str(issue.get("url", ""))
                blocked_item(title, link, state.notes.get(number, []), report)
            elif status == "Human acceptance":
                command = f"/accept {pull['number']}" if pull else "/accept <pull request>"
                report.needs_you.append(
                    Item(
                        f"{title}: human acceptance",
                        "Run the E2E plan, then /acceptance-result-recorder with your result.",
                        command,
                        pull["url"] if pull else str(issue.get("url", "")),
                    )
                )
            elif status == "Ready to merge":
                merging = pull and "auto-merge" in label_names(pull)
                detail = "Waiting for CI, then the merge workflow merges." if merging else "No auto-merge label yet."
                report.working.append(Item(title, detail, "", pull["url"] if pull else ""))
            elif "rdy-to-implement" in labels and status in WORKING:
                report.working.append(Item(title, f"Agents: {status}.", "", pull["url"] if pull else ""))
            elif number in to_label:
                report.needs_you.append(
                    Item(
                        f"{title}: dependencies done, label missing",
                        "The label-wave workflow did not run. Start it by hand.",
                        "gh workflow run elims-label-waves.yml",
                    )
                )
            elif number in eligible:
                report.next_tasks.append(
                    Item(title, f"Queued: at most {flow.max_parallel()} leaf in delivery at a time.", "", "")
                )
        if mode == flow.FEATURE_MODE:
            feature_status(graph, state, report)
    for issue in state.issues.values():
        if issue.get("state") == "OPEN" and PLANNING_LABEL in label_names(issue):
            report.needs_you.append(
                Item(
                    f"Planning question: {issue.get('title', '')}",
                    "Answer in a comment. The next hourly run restarts planning with it.",
                    "",
                    str(issue.get("url", "")),
                )
            )
    for run in state.failed_runs:
        name = {"elims-planning.yml": "planning", "elims-feature.yml": "feature"}.get(
            run.get("workflow", ""), "delivery"
        )
        report.needs_you.append(Item(f"Failed {name} run: {run['displayTitle']}", run["createdAt"], "", run["url"]))


def feature_status(graph: Any, state: GitHubState, report: Report) -> None:
    tracking = flow.tracking_number(graph)
    pull = state.pulls.get(tracking) if tracking else None
    if not pull or not str(pull.get("headRefName", "")).startswith(f"{flow.INTEGRATION_PREFIX}/"):
        return
    title = f"Feature #{tracking} {graph.plan.meta.get('title') or graph.plan.ident}"
    if "auto-merge" in label_names(pull):
        report.working.append(
            Item(title, "Waiting for CI, then the merge workflow merges it to main.", "", pull["url"])
        )
        return
    report.needs_you.append(
        Item(
            f"{title}: human acceptance (once for the feature)",
            "Check out the branch, run the E2E plan, then /acceptance-result-recorder with your result.",
            f"/accept {pull['number']}",
            pull["url"],
        )
    )


# --------------------------------------------------------------------------- render


def render(report: Report, generated: str) -> str:
    lines = ["# ELIMS status", "", f"_Updated {generated}._", ""]

    def section(title: str, items: list[Item], empty: str) -> None:
        lines.extend([f"## {title}", ""])
        if not items:
            lines.extend([f"{empty}", ""])
            return
        for item in items:
            text = f"- **{item.title}**"
            if item.detail:
                text += f": {item.detail}"
            if item.link:
                text += f" ([open]({item.link}))" if item.link.startswith("http") else f" (`{item.link}`)"
            lines.append(text)
            if item.command:
                lines.extend(["", "  ```text", f"  {item.command}", "  ```"])
        lines.append("")

    section("🔴 Needs you", report.needs_you, "Nothing is waiting for you.")
    section("🟡 Agents working", report.working, "No leaf is in progress.")
    section("➡️ Next tasks", report.next_tasks, "No product package is waiting for a next step.")
    if report.board:
        lines.extend(["## Board", "", "| Issue | Leaf | Status | PR | Title |", "| --- | --- | --- | --- | --- |"])
        for row in report.board:
            lines.append(f"| {row['issue']} | {row['id']} | {row['status']} | {row['pr']} | {row['title']} |")
        lines.append("")
    return "\n".join(lines)


def build(root: Path, offline: bool) -> Report:
    report = Report()
    token = GATE_OFFLINE.set(offline)
    try:
        product_status(root, report)
    finally:
        GATE_OFFLINE.reset(token)
    if not offline:
        try:
            delivery_status(root, report, fetch_github(root))
        except (RuntimeError, OSError, json.JSONDecodeError) as error:
            report.notes.append(f"GitHub state unavailable: {error}")
            report.needs_you.append(Item("GitHub state unavailable", str(error)[:200], "gh auth status"))
    return report


@redact.safe_cli
def main(argv: list[str] | None = None) -> int:
    parser = redact.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = build(args.root.resolve(), args.offline)
    if args.json:
        print(json.dumps(redact.data(asdict(report)), indent=2))
    else:
        generated = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M UTC")
        print(redact.text(render(report, generated)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
