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
    runs = gh(
        "run",
        "list",
        "--repo",
        repo,
        "--workflow",
        "elims-delivery.yml",
        "--limit",
        "20",
        "--json",
        "conclusion,displayTitle,url,createdAt",
    )
    by_issue = {}
    for pull in pulls:
        match = re.match(r"^[a-z]+/(\d+)-", pull["headRefName"])
        if match:
            by_issue[int(match.group(1))] = pull
    return GitHubState(
        issues={issue["number"]: issue for issue in issues},
        statuses={
            str(item.get("content", {}).get("url")): str(item.get("status") or item.get("Status") or "")
            for item in items
        },
        pulls=by_issue,
        failed_runs=[run for run in runs if run.get("conclusion") == "failure"][:5],
    )


def label_names(issue: dict[str, Any]) -> list[str]:
    return [label["name"] for label in issue.get("labels", [])]


def delivery_status(root: Path, report: Report, state: GitHubState) -> None:
    for graph in flow.published_plans(root):
        states = {
            n: {
                "state": state.issues.get(n, {}).get("state"),
                "done": state.issues.get(n, {}).get("stateReason") == "COMPLETED",
                "labels": label_names(state.issues.get(n, {})),
            }
            for n in graph.numbers.values()
        }
        eligible = set(flow.eligible_wave(graph, states))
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
                link = pull["url"] if pull else str(issue.get("url", ""))
                report.needs_you.append(
                    Item(f"{title}: blocked", "Read the chapter report in the delivery run and decide.", "", link)
                )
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
            elif number in eligible:
                report.needs_you.append(
                    Item(
                        f"{title}: dependencies done, label missing",
                        "The label-wave workflow did not run. Start it by hand.",
                        "gh workflow run elims-label-waves.yml",
                    )
                )
    for run in state.failed_runs:
        report.needs_you.append(Item(f"Failed delivery run: {run['displayTitle']}", run["createdAt"], "", run["url"]))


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
    product_status(root, report)
    if not offline:
        try:
            delivery_status(root, report, fetch_github(root))
        except (RuntimeError, OSError, json.JSONDecodeError) as error:
            report.notes.append(f"GitHub state unavailable: {error}")
            report.needs_you.append(Item("GitHub state unavailable", str(error)[:200], "gh auth status"))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = build(args.root.resolve(), args.offline)
    if args.json:
        print(json.dumps(asdict(report), indent=2))
    else:
        generated = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M UTC")
        print(render(report, generated))
    return 0


if __name__ == "__main__":
    sys.exit(main())
