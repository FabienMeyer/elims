"""Run ELIMS planning unattended: from an approved definition to published issues on main.

The human approves the PRD and then the definition (specification and ADR or
no-ADR assessment). When that package reaches ``main``, the ELIMS planning
workflow starts this runner. For each package whose plan is not published yet
(``flow.py planning_targets``) it runs these stages:

    shape    headless /delivery-planning-orchestrator in autopilot mode:
             product review, issue shaping, and independent issue review
    approve  the runner records the policy approval of the reviewed plan
             (``flow.py approve-plan``); the human definition approval is its basis
    publish  headless /delivery-planning-orchestrator in publication mode with
             the publication grant: issues, hierarchy, and the mapping in the plan

The runner commits each stage on ``chore/no-issue-plan-<prd>``, pushes it,
opens the pull request, waits for CI, and merges it. The plan on ``main`` then
starts the label-wave workflow, which labels the first leaf.

When a session needs a human decision, the runner opens or updates one issue
labelled ``elims-planning`` with the questions and stops. A maintainer answers
in a comment. The hourly label-wave run calls ``--dispatch-answered``, which
starts the planning workflow again for every planning issue whose last comment
is a maintainer's answer; the runner gives every answer to the next session.

Agents never approve, push, open pull requests, or merge. ``--publish`` is the
runner's authorization for those steps; without it every remote step is only
printed.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import redact  # noqa: E402
from afk_delivery import load_flow  # noqa: E402
from runner_gates import ChapterRun  # noqa: E402
from runner_session import Runner  # noqa: E402

PLANNING_LABEL = "elims-planning"
RUNNER_MARKER = "<!-- elims-planning-runner -->"
TARGET_MARKER = re.compile(r"<!-- elims-planning: (PRD-[\w-]+) -->")
GRANT_VARIABLE = "ELIMS_AUTOPILOT_GRANT"

SHAPE = ChapterRun(
    "plan-shape",
    "/delivery-planning-orchestrator",
    "issue-plan-reviewed",
    ("issue-plan-reviewed", "planning-needs-decision", "delivery-planning-blocked"),
)
PUBLISH = ChapterRun(
    "plan-publish",
    "/delivery-planning-orchestrator",
    "delivery-planning-complete",
    ("delivery-planning-complete", "planning-needs-decision", "delivery-planning-blocked"),
)

AUTONOMY = """
Run autonomously. No human is present, and permission prompts are refused.

The planning runner owns every Git remote and GitHub operation except the issue publication that this
prompt grants: commits, pushes, pull requests, merges, approvals, and labels. Do not run them. Do not
run flow.py approve or approve-plan. Do not switch branches or edit files outside this checkout.

Take the recommended option yourself for every decision that is reversible and stays inside the approved
PRD, specification, and architecture result. Record each such decision, its options, and its reason in the
plan's "Agent decisions" section. Stop with `planning-needs-decision` only for a decision that changes
approved scope or behavior, accepts a new risk, needs a fact that is not in the repository, or would
lower a profile. Then list each question under a "## Questions" heading in your final response, with the
options, their consequences, and your recommendation.

Read .claude/learning/lessons.md and apply its lessons. A question that is risky under
.claude/skills/sw-factory/skills/shared/rules/autonomous-decisions.md is a `planning-needs-decision`
question; record every other decision as [AGENT-DECISION]. Review loops follow the five-round limit;
report follow-ups and observations in their blocks (review-convergence rule) and do not loop on them.

End your final response with exactly one line: VERDICT: <verdict>
""".strip()


def shape_prompt(target: Any, repo: str, answers: str) -> str:
    package = f'"{target.prd.path}" "{target.spec.path}" "{target.architecture.path}" {repo}'
    text = f"""{SHAPE.command} {package}

Mode: autopilot. The human definition approval of this package authorizes its issue plan once Product
Reviewer and Issue Reviewer pass. There is no separate human plan approval and no consolidated gate.

1. If no passing product-review report covers the exact current revisions of the PRD, specification, and
   architecture result, invoke /product-reviewer in a fresh context first. The package is approved: a
   required finding that changes approved behavior is a `planning-needs-decision` question, not a rework.
   Optional findings become deferred-work candidates in the plan, never another loop.
2. Shape the plan with /issue-shaper in autopilot mode. Give each leaf only the change factors that its own
   scope touches, and derive its workflow profile and risk from them.
3. Review it with /issue-reviewer in a fresh context and apply the review-convergence rule.
4. Stop when the plan under docs/product/issues/proposed/ has `product_review: pass` and
   `issue_review: pass`. Do not approve it, publish it, or run a script with --apply.

Verdicts: issue-plan-reviewed, planning-needs-decision, delivery-planning-blocked."""
    if answers:
        text += f"\n\nHuman answers from the planning issue, oldest first:\n\n{answers}"
    return f"{text}\n\n{AUTONOMY}"


def publish_prompt(target: Any, repo: str) -> str:
    if target.plan is None:
        raise RuntimeError(f"{target.prd.ident}: no issue plan to publish")
    package = f'"{target.prd.path}" "{target.spec.path}" "{target.architecture.path}" {repo}'
    return f"""{PUBLISH.command} {package}

Mode: autopilot publication. The issue plan "{target.plan.path}" is approved by policy: its front matter
names the human definition approval in `approval_basis`. This session has the publication grant:
github_issue.py and github_labels.py from /github-issue-publisher run with --apply against {repo} without a
prompt. No other mutation is granted.

1. Run /github-issue-publisher with the approved plan, its passing issue-review report, and {repo}.
   Create or reconcile every issue and the native hierarchy. Ensure that the `rdy-to-implement` and
   `workflow:*` label definitions exist, but do not apply `rdy-to-implement` to any issue: the
   label-wave workflow applies it, one leaf at a time.
2. Give the publisher's mapping to /issue-shaper so it records the GitHub publication table and
   `github_publication: published` in the approved plan. Change nothing else in the plan.

Verdicts: delivery-planning-complete, planning-needs-decision, delivery-planning-blocked.

{AUTONOMY}"""


def branch_for(target: Any) -> str:
    return f"chore/no-issue-plan-{target.prd.ident.lower()}"


@dataclasses.dataclass
class Planner:
    runner: Runner
    args: argparse.Namespace
    repo: str
    flow: Any
    log: list[str] = dataclasses.field(default_factory=list)

    @property
    def root(self) -> Path:
        return self.runner.root

    def git(self, *command: str, check: bool = True) -> str:
        return self.runner.run(["git", *command], check=check)

    def checkout(self, branch: str) -> None:
        base = self.args.base
        exists = self.git("ls-remote", "--heads", "origin", branch).strip()
        if exists:
            self.git("fetch", "--quiet", "origin", branch)
            self.git("checkout", "-B", branch, f"origin/{branch}")
            merged = self.runner.run(["git", "merge", "--no-edit", base], check=False)
            if self.runner.dry_run or self.runner.last_returncode == 0:
                return
            self.git("merge", "--abort", check=False)
            raise RuntimeError(f"{branch} conflicts with {base}: {merged.strip()[:300]}")
        self.git("checkout", "-B", branch, base)

    def commit_and_push(self, branch: str, message: str) -> None:
        if self.runner.dry_run:
            self.runner.log.append(f"planned: commit '{message}' and push {branch}")
            return
        # Only docs are committed; runner logs under artifacts/ must not count as a change.
        if self.git("status", "--porcelain", "--", "docs").strip():
            self.git("add", "-A", "--", "docs")
            self.git("commit", "-m", message)
        self.runner.run(["git", "push", "-u", "origin", branch], mutation=True)

    def session(self, chapter: ChapterRun, prompt: str, grant: bool = False) -> str:
        previous = os.environ.get(GRANT_VARIABLE)
        if grant:
            os.environ[GRANT_VARIABLE] = f"publish:{self.repo}"
        try:
            return self.runner.claude(chapter, prompt, self.args)
        finally:
            if previous is None:
                os.environ.pop(GRANT_VARIABLE, None)
            else:
                os.environ[GRANT_VARIABLE] = previous

    def refresh(self, prd_id: str) -> Any:
        target = next((t for t in self.flow.planning_targets(self.root) if t.prd.ident == prd_id), None)
        return target

    # ------------------------------------------------------------------ planning issue

    def planning_issue(self, prd_id: str) -> dict[str, Any] | None:
        if self.runner.dry_run:
            return None
        listing = ["gh", "issue", "list", "--repo", self.repo, "--label", PLANNING_LABEL, "--state", "open"]
        output = self.runner.run([*listing, "--json", "number,body,url", "--limit", "50"], check=False)
        try:
            issues = json.loads(output or "[]")
        except json.JSONDecodeError:
            return None
        return next((i for i in issues if f"<!-- elims-planning: {prd_id} -->" in str(i.get("body"))), None)

    def answers(self, number: int) -> str:
        """Return the maintainers' answers and record that this run took them."""
        if self.runner.dry_run:
            return ""
        comments = issue_comments(self.runner, self.repo, number)
        kept = [
            f"- {c.get('user', {}).get('login', 'human')} ({c.get('created_at', '')}): {str(c.get('body')).strip()}"
            for c in comments
            if is_answer(c)
        ]
        if kept and comments and is_answer(comments[-1]):
            run = os.environ.get("GITHUB_RUN_ID")
            text = "Planning restarted with your answers" + (f" (run {run})" if run else "") + f".\n\n{RUNNER_MARKER}"
            note = ["gh", "issue", "comment", str(number), "--repo", self.repo, "--body", text]
            self.runner.run(note, mutation=True, check=False)
        return "\n".join(kept)

    def ask(self, target: Any, report: str) -> str:
        """Open or update the planning issue with the session's questions."""
        match = re.search(r"^## Questions\s*\n(.*?)(?=^## |^VERDICT:|\Z)", report, re.DOTALL | re.MULTILINE)
        questions = redact.text((match.group(1) if match else report).strip())[:50000]
        body = (
            f"Planning of **{target.prd.ident}** stopped for a decision that the agents may not take alone.\n\n"
            f"## Questions\n\n{questions}\n\n"
            "Answer in a comment (for example `Q1: option B`). Your comment starts the planning workflow "
            f"again.\n\n<!-- elims-planning: {target.prd.ident} -->\n{RUNNER_MARKER}\n"
        )
        path = self.runner.log_dir / "planning-issue.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(redact.text(body), encoding="utf-8")
        existing = self.planning_issue(target.prd.ident)
        if existing:
            command = ["gh", "issue", "edit", str(existing["number"]), "--repo", self.repo, "--body-file", str(path)]
            self.runner.run(command, mutation=True)
            note = self.runner.log_dir / "planning-comment.md"
            if not self.runner.dry_run:
                note.write_text(f"New questions are in the issue description.\n\n{RUNNER_MARKER}\n", encoding="utf-8")
            comment = ["gh", "issue", "comment", str(existing["number"]), "--repo", self.repo]
            self.runner.run([*comment, "--body-file", str(note)], mutation=True)
            return str(existing["url"])
        create_label = ["gh", "label", "create", PLANNING_LABEL, "--repo", self.repo, "--color", "D93F0B"]
        self.runner.run([*create_label, "--description", "ELIMS planning needs a decision"], mutation=True, check=False)
        title = f"ELIMS planning: {target.prd.ident} needs your decision"
        create = ["gh", "issue", "create", "--repo", self.repo, "--title", title, "--label", PLANNING_LABEL]
        return self.runner.run([*create, "--body-file", str(path)], mutation=True).strip()

    def close_planning_issue(self, prd_id: str, text: str) -> None:
        existing = self.planning_issue(prd_id)
        if existing:
            comment = f"{text}\n\n{RUNNER_MARKER}"
            command = ["gh", "issue", "close", str(existing["number"]), "--repo", self.repo, "--comment", comment]
            self.runner.run(command, mutation=True, check=False)

    # ------------------------------------------------------------------ pull request

    def merge(self, branch: str, title: str, body: str) -> str:
        """Open the plan pull request, wait for CI on its head, and merge it."""
        if self.runner.dry_run or not self.runner.publish:
            self.runner.log.append(f"planned: pull request '{title}' from {branch}, wait for CI, squash-merge")
            return "planned"
        listed = self.runner.run(
            ["gh", "pr", "list", "--repo", self.repo, "--head", branch, "--state", "open", "--json", "number,url"]
        )
        pulls = json.loads(listed or "[]")
        if pulls:
            url = str(pulls[0]["url"])
        else:
            create = ["gh", "pr", "create", "--repo", self.repo, "--base", self.args.base.removeprefix("origin/")]
            url = self.runner.run([*create, "--head", branch, "--title", title, "--body", body], mutation=True).strip()
        head = self.git("rev-parse", "HEAD").strip()
        conclusion = wait_for_ci(self.runner, self.repo, head, self.args.ci_attempts, self.args.ci_interval)
        if conclusion != "success":
            return f"ci-{conclusion}: {url}"
        self.runner.run(["gh", "pr", "merge", "--squash", "--match-head-commit", head, url], mutation=True, check=False)
        if self.runner.last_returncode == 0:
            return f"merged: {url}"
        return f"merge-refused: {url} {self.runner.last_stderr.strip()[:200]}"

    # ------------------------------------------------------------------ stages

    def plan(self, target: Any) -> str:
        prd_id = target.prd.ident
        branch = branch_for(target)
        self.checkout(branch)
        target = self.refresh(prd_id) or target
        issue = self.planning_issue(prd_id)
        answers = self.answers(int(issue["number"])) if issue else ""

        if target.stage == "shape":
            verdict = self.session(SHAPE, shape_prompt(target, self.repo, answers))
            self.commit_and_push(branch, f"docs(repository): plan {prd_id} (planning runner)")
            if verdict == "planning-needs-decision":
                report = (self.runner.log_dir / f"{SHAPE.key}-report.md").read_text(encoding="utf-8")
                url = self.ask(target, report)
                return f"{prd_id}: waiting for your decision ({url})"
            if verdict != SHAPE.success:
                return f"{prd_id}: shape {verdict}"
            if self.runner.dry_run:
                self.runner.log.append("planned: approve-plan <reviewed plan>, then the publication session")
                target = dataclasses.replace(target, stage="dry-run")
            refreshed = target if self.runner.dry_run else self.refresh(prd_id)
            if refreshed is None or refreshed.stage not in {"approve", "dry-run"}:
                stage = refreshed.stage if refreshed else "missing"
                return f"{prd_id}: shape returned {verdict} but the plan is at stage {stage}"
            target = refreshed

        if target.stage == "approve":
            if target.plan is None:
                raise RuntimeError(f"{prd_id}: no issue plan to approve")
            today = dt.date.today().isoformat()
            change = self.flow.plan_policy_approval(target.plan.path, self.root, today)
            if self.runner.dry_run:
                self.runner.log.append(f"planned: approve-plan {target.plan.ident} ({change.fields['approval_basis']})")
            else:
                self.runner.log += self.flow.apply_approval([change], self.root)
            self.commit_and_push(branch, f"docs(repository): approve {target.plan.ident} by policy")
            target = self.refresh(prd_id) or target
            if self.runner.dry_run:
                target = dataclasses.replace(target, stage="publish")

        if target.stage == "publish":
            verdict = self.session(PUBLISH, publish_prompt(target, self.repo), grant=True)
            self.commit_and_push(branch, f"docs(repository): record the GitHub issues of {prd_id}")
            if verdict == "planning-needs-decision":
                report = (self.runner.log_dir / f"{PUBLISH.key}-report.md").read_text(encoding="utf-8")
                return f"{prd_id}: waiting for your decision ({self.ask(target, report)})"
            if verdict != PUBLISH.success:
                return f"{prd_id}: publish {verdict}"
            if not self.runner.dry_run and self.refresh(prd_id) is not None:
                return f"{prd_id}: the publisher returned {verdict} but the plan is not recorded as published"

        plan_id = target.plan.ident if target.plan else prd_id
        body = (
            f"The planning runner reviewed, planned, and published {prd_id} ({plan_id}).\n\n"
            "The plan approval is the policy approval recorded in its front matter (`approval_basis`). "
            "When this pull request merges, the label-wave workflow labels the first leaf."
        )
        result = self.merge(branch, f"docs(repository): plan and publish {plan_id}", body)
        if result.startswith(("merged", "planned")):
            self.close_planning_issue(prd_id, f"Planning finished: {result}.")
            return f"{prd_id}: published ({result})"
        return f"{prd_id}: published, pull request not merged ({result})"


def is_answer(comment: dict[str, Any]) -> bool:
    return RUNNER_MARKER not in str(comment.get("body")) and comment.get("author_association") in {
        "OWNER",
        "MEMBER",
        "COLLABORATOR",
    }


def issue_comments(runner: Runner, repo: str, number: int) -> list[dict[str, Any]]:
    output = runner.run(["gh", "api", f"repos/{repo}/issues/{number}/comments?per_page=100"])
    data = json.loads(output or "[]")
    return data if isinstance(data, list) else []


def dispatch_answered(runner: Runner, repo: str) -> list[str]:
    """Start the planning workflow for each planning issue whose last comment is a maintainer's answer."""
    listing = ["gh", "issue", "list", "--repo", repo, "--label", PLANNING_LABEL, "--state", "open"]
    issues = json.loads(runner.run([*listing, "--json", "number,body", "--limit", "50"]) or "[]")
    started = []
    for issue in issues:
        found = TARGET_MARKER.search(str(issue.get("body")))
        comments = issue_comments(runner, repo, int(issue["number"]))
        if found and comments and is_answer(comments[-1]):
            dispatch = ["gh", "workflow", "run", "elims-planning.yml", "--repo", repo, "-f", f"prd={found.group(1)}"]
            runner.run(dispatch, mutation=True)
            started.append(f"#{issue['number']} {found.group(1)}")
    return started


def wait_for_ci(runner: Runner, repo: str, sha: str, attempts: int, interval: int) -> str:
    """Wait for the CI workflow on ``sha``; return its conclusion or ``timed-out``."""
    for _ in range(attempts):
        query = ["gh", "api", "--method", "GET", f"repos/{repo}/actions/workflows/ci.yml/runs"]
        query += ["-f", "event=pull_request", "-f", f"head_sha={sha}", "-f", "per_page=10"]
        query += ["--jq", '.workflow_runs[0] | if .status == "completed" then .conclusion else "" end']
        output = runner.run(query, check=False).strip()
        if output:
            return output
        time.sleep(interval)
    return "timed-out"


@redact.safe_cli
def main(argv: list[str] | None = None) -> int:
    parser = redact.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--prd", help="plan only this PRD identifier")
    parser.add_argument(
        "--dispatch-answered", action="store_true", help="restart planning for answered planning issues, then stop"
    )
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--publish", action="store_true", help="push, publish, open and merge the plan PR")
    parser.add_argument("--dry-run", action="store_true", help="print every step without running Claude or git")
    parser.add_argument("--max-turns", type=int, default=300)
    parser.add_argument("--permission-mode", default=os.environ.get("ELIMS_AFK_PERMISSION_MODE", "auto"))
    parser.add_argument(
        "--model",
        default=os.environ.get("ELIMS_AFK_MODEL_PLANNING") or os.environ.get("ELIMS_AFK_MODEL") or None,
        help="model of the planning sessions (default: ELIMS_AFK_MODEL_PLANNING, else ELIMS_AFK_MODEL)",
    )
    parser.add_argument("--log-dir", type=Path, default=Path("artifacts/afk-planning"))
    parser.add_argument("--ci-attempts", type=int, default=70)
    parser.add_argument("--ci-interval", type=int, default=30)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    flow = load_flow()
    _, _, repo = flow.project_config(root)
    runner = Runner(root=root, publish=args.publish, dry_run=args.dry_run, log_dir=(root / args.log_dir).resolve())
    planner = Planner(runner, args, repo, flow)

    if args.dispatch_answered:
        runner.publish = not args.dry_run
        started = dispatch_answered(runner, repo)
        print(json.dumps(redact.data({"started": started, "log": runner.log}), indent=2))
        return 0

    prd_id = args.prd
    if not args.dry_run:
        runner.run(["git", "fetch", "--quiet", "origin", args.base.removeprefix("origin/")])

    targets = [t for t in flow.planning_targets(root) if prd_id in (None, t.prd.ident)]
    outcomes = []
    for target in targets:
        runner.log_dir = root / args.log_dir / target.prd.ident
        try:
            outcomes.append(planner.plan(target))
        except redact.RedactionError:
            raise
        except (RuntimeError, flow.FlowError) as error:
            outcomes.append(f"{target.prd.ident}: error: {error}")
        if not args.dry_run:
            runner.run(["git", "checkout", "--quiet", "--detach", args.base], check=False)
    if not targets:
        outcomes.append("no approved package is waiting for planning")
    else:
        runner.finish_uploads()
    summary = redact.data({"outcomes": outcomes, "log": runner.log})
    print(json.dumps(summary, indent=2))
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with Path(step_summary).open("a", encoding="utf-8") as handle:
            handle.write("### ELIMS planning\n\n" + "\n".join(f"- {line}" for line in summary["outcomes"]) + "\n")
    markers = (": error", " blocked", "session-", ": shape ", "not merged", "not recorded")
    failed = [o for o in outcomes if any(marker in o for marker in markers)]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
